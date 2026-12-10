from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver

from app.agents.orchestrator.graph import get_checkpointer_override
from app.core.database import get_db
from app.core.llm import get_gemini_client
from app.core.security import SupabaseJWTVerifier, get_jwt_verifier
from app.core.storage import get_storage_backend
from app.db.seed import NORTHSTAR_ORG_ID, STAFF_IDS, seed_northstar
from app.main import app
from app.models.identity import Organization, OrganizationMember, Profile
from tests.conftest import FakeStorageBackend, StaticJWKClient, generate_rsa_keypair, mint_jwt
from tests.test_document_processing import _make_pdf_bytes
from tests.test_langgraph_orchestrator import MockOrchestratorLLM


@pytest.fixture()
def api_client(phase2_db, test_settings):
    """HTTPX TestClient wired to seeded database, RS256 JWT verifier, shared MemorySaver, and mocked Gemini/Storage."""
    db = phase2_db["db"]
    # Seed full Northstar dataset (8 agents, simulated integrations, clinicians, etc.)
    seed_northstar(db)

    # Also ensure Org B has an admin user for cross-org HTTP tests
    org_b_id = UUID("99999999-9999-9999-9999-999999999999")
    staff_b1_id = UUID("22222222-2222-2222-2222-222222222299")
    if db.get(Organization, org_b_id) is None:
        db.add(Organization(id=org_b_id, name="Harborview", campus_code="HVG", is_active=True, settings={}))
    if db.get(Profile, staff_b1_id) is None:
        db.add(Profile(id=staff_b1_id, email="b.admin@harborview.org", full_name="Bianca Lee", initials="BL", is_active=True))
    db.commit()

    private_key, public_key = generate_rsa_keypair()
    verifier = SupabaseJWTVerifier(test_settings, jwk_client=StaticJWKClient(public_key))
    shared_saver = MemorySaver()
    storage = FakeStorageBackend()
    llm = MockOrchestratorLLM()

    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_jwt_verifier] = lambda: verifier
    app.dependency_overrides[get_checkpointer_override] = lambda: shared_saver
    app.dependency_overrides[get_storage_backend] = lambda: storage
    app.dependency_overrides[get_gemini_client] = lambda: llm

    try:
        yield {
            "client": TestClient(app),
            "private_key": private_key,
            "org_a_id": NORTHSTAR_ORG_ID,
            "org_b_id": org_b_id,
            "mercer_id": STAFF_IDS["mercer"],
            "okafor_id": STAFF_IDS["okafor"],
            "org_b_admin_id": staff_b1_id,
        }
    finally:
        app.dependency_overrides.clear()


def test_full_rest_api_signature_workflow_and_governance(api_client):
    client: TestClient = api_client["client"]
    pk = api_client["private_key"]

    mercer_token = mint_jwt(pk, sub=str(api_client["mercer_id"]))
    okafor_token = mint_jwt(pk, sub=str(api_client["okafor_id"]))
    org_b_token = mint_jwt(pk, sub=str(api_client["org_b_admin_id"]))

    h_mercer = {"Authorization": f"Bearer {mercer_token}"}
    h_okafor = {"Authorization": f"Bearer {okafor_token}"}
    h_org_b = {"Authorization": f"Bearer {org_b_token}"}

    # 1. Health & Auth
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert client.get("/api/v1/auth/me").status_code == 401
    me = client.get("/api/v1/auth/me", headers=h_mercer)
    assert me.status_code == 200
    assert me.json()["organization_id"] == str(api_client["org_a_id"])

    # 2. Agents (4 MVP implemented, 4 preview-only cannot be activated)
    agents_resp = client.get("/api/v1/agents", headers=h_mercer)
    assert agents_resp.status_code == 200
    agents = agents_resp.json()
    assert len(agents) == 8
    preview_agent = next(a for a in agents if a["preview_only"])
    assert (
        client.patch(
            f"/api/v1/agents/{preview_agent['id']}/status",
            json={"status": "Active"},
            headers=h_mercer,
        ).status_code
        == 403
    )

    # 3. Integrations & Settings
    ints = client.get("/api/v1/integrations", headers=h_mercer).json()
    assert len(ints) == 4
    assert all(i["is_simulated"] is True for i in ints)
    assert client.get("/api/v1/settings", headers=h_mercer).status_code == 200
    assert (
        client.patch(
            "/api/v1/settings",
            json={"audit_retention_days": 730},
            headers=h_mercer,
        ).status_code
        == 200
    )

    # 4. Upload synthetic GP referral PDF
    pdf_bytes = _make_pdf_bytes("Patient: Marcus Chen. DOB: 1984-04-12. Cardiology echo referral.")
    up_resp = client.post(
        "/api/v1/documents/upload",
        files={"file": ("referral.pdf", pdf_bytes, "application/pdf")},
        data={"document_type": "GP Referral", "department": "Cardiology"},
        headers=h_mercer,
    )
    assert up_resp.status_code == 201
    doc_data = up_resp.json()
    assert doc_data["status"] == "Extracted"
    assert doc_data["verified_fields"] == {}

    # 5. Start Signature Workflow via REST API
    target_day = (datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat()
    run_resp = client.post(
        "/api/v1/workflows/run",
        json={
            "instruction": (
                "Process this patient's appointment enquiry, extract their registration details, "
                "find an available appointment slot, prepare a confirmation and assign a follow-up task to reception."
            ),
            "document_id": doc_data["id"],
            "patient_name": "Marcus Chen",
            "preferred_date": target_day,
        },
        headers={**h_mercer, "Idempotency-Key": "api-wf-run-1"},
    )
    assert run_resp.status_code == 201
    run_body = run_resp.json()
    wf_id = run_body["workflow"]["id"]
    assert run_body["workflow"]["status"] == "Waiting for Approval"
    assert len(run_body["approvals"]) == 1
    approval = run_body["approvals"][0]

    # Cross-org user cannot inspect Org A workflow or approval
    assert client.get(f"/api/v1/workflows/{wf_id}", headers=h_org_b).status_code == 404
    assert client.get(f"/api/v1/approvals/{approval['id']}", headers=h_org_b).status_code == 404

    # 6. Approve via Approval Centre endpoint -> resumes LangGraph checkpoint to Completed
    dec_resp = client.post(
        f"/api/v1/approvals/{approval['id']}/decision",
        json={
            "decision": "Approved",
            "expected_action_hash": approval["action_hash"],
            "notes": "Approved via API test",
        },
        headers={**h_okafor, "Idempotency-Key": "api-approve-1"},
    )
    assert dec_resp.status_code == 200
    assert dec_resp.json()["workflow_status"] == "Completed"

    # 7. Verify Tasks, Appointments, Analytics, Audit Logs, and Enquiries via REST API
    tasks = client.get("/api/v1/tasks", headers=h_mercer).json()
    wf_tasks = [t for t in tasks if t["workflow_run_id"] == wf_id]
    assert len(wf_tasks) == 1
    assert (
        client.patch(
            f"/api/v1/tasks/{wf_tasks[0]['id']}/status",
            json={"status": "In Progress", "expected_status": "Pending"},
            headers={**h_okafor, "Idempotency-Key": "task-upd-1"},
        ).status_code
        == 200
    )

    appts = client.get("/api/v1/appointments", headers=h_mercer).json()
    assert any(a["status"] == "Confirmed" for a in appts)

    avail = client.get(
        f"/api/v1/appointments/availability?department=Cardiology&target_date={target_day}",
        headers=h_mercer,
    )
    assert avail.status_code == 200

    analytics = client.get("/api/v1/analytics/summary", headers=h_mercer).json()
    assert analytics["completed_workflows"] == 1
    assert analytics["pending_approvals"] == 0

    audits = client.get("/api/v1/audit-logs", headers=h_mercer).json()
    assert any(a["action"] == "Workflow Completed" for a in audits)

    # 8. Clinical enquiry created via REST API escalates and blocks reply with 409
    clin_enq = client.post(
        "/api/v1/enquiries",
        json={
            "patient_name": "Test Patient",
            "subject": "Urgent question",
            "message": "I have chest tightness and dizziness since this morning",
        },
        headers=h_mercer,
    )
    assert clin_enq.status_code == 201
    assert clin_enq.json()["is_clinical_escalation"] is True
    assert (
        client.post(
            f"/api/v1/enquiries/{clin_enq.json()['id']}/reply",
            json={"final_reply": "Take ibuprofen"},
            headers=h_okafor,
        ).status_code
        == 409
    )

    # 9. Verify document explicitly by staff
    ver_resp = client.patch(
        f"/api/v1/documents/{doc_data['id']}/verify",
        json={
            "verified_fields": {
                "patient_name": "Marcus Chen",
                "date_of_birth": "1984-04-12",
                "department": "Cardiology",
                "referral_reason": "Outpatient echocardiogram",
                "insurance_id": "POL-88210",
            }
        },
        headers=h_okafor,
    )
    assert ver_resp.status_code == 200
    assert ver_resp.json()["status"] == "Verified"


def test_api_approval_enforcement_idempotency_and_pagination(api_client):
    client: TestClient = api_client["client"]
    pk = api_client["private_key"]
    h_mercer = {"Authorization": f"Bearer {mint_jwt(pk, sub=str(api_client['mercer_id']))}"}

    target_day = (datetime.now(timezone.utc) + timedelta(days=2)).date()
    start_utc = datetime(target_day.year, target_day.month, target_day.day, 10, 0, tzinfo=timezone.utc)
    end_utc = start_utc + timedelta(minutes=30)

    # Direct confirmed appointment without approval_id blocked with 403
    direct_resp = client.post(
        "/api/v1/appointments",
        json={
            "patient_id": "44444444-4444-4444-4444-444444444401",
            "clinician_id": "33333333-3333-3333-3333-333333333301",
            "department": "Cardiology",
            "start_at": start_utc.isoformat(),
            "end_at": end_utc.isoformat(),
            "visit_type": "Consult",
        },
        headers=h_mercer,
    )
    assert direct_resp.status_code == 403

    # Idempotency-Key reuse with different payload on /tasks returns 409
    r1 = client.post(
        "/api/v1/tasks",
        json={"title": "Verify referral", "team": "Reception", "priority": "Standard"},
        headers={**h_mercer, "Idempotency-Key": "api-task-idem"},
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/api/v1/tasks",
        json={"title": "Different title", "team": "Reception", "priority": "High"},
        headers={**h_mercer, "Idempotency-Key": "api-task-idem"},
    )
    assert r2.status_code == 409

    # Pagination works cleanly
    paged = client.get("/api/v1/audit-logs?limit=2&offset=0", headers=h_mercer)
    assert paged.status_code == 200
    assert len(paged.json()) <= 2

