from datetime import datetime, timedelta, timezone

import pytest
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import select

from app.core.errors import ConflictError
from app.models.approvals import Approval
from app.models.governance import AuditLog
from app.models.operations import Appointment, PatientEnquiry, StaffTask
from app.modules.appointments.service import find_available_slots
from app.modules.documents.service import (
    GeminiDocumentExtractionOutput,
    upload_and_process_document,
)
from app.modules.enquiries.service import GeminiEnquiryScreeningOutput
from app.modules.workflows.service import (
    WorkflowRunRequest,
    get_workflow_run_detail,
    resume_workflow_after_approval,
    start_workflow_run,
)
from app.schemas.approvals import ApprovalDecisionRequest
from tests.conftest import FakeStorageBackend
from tests.test_document_processing import _make_pdf_bytes


class MockOrchestratorLLM:
    def __init__(self) -> None:
        self.is_configured = True

    def generate_structured(self, *, response_schema, **_kwargs):
        name = response_schema.__name__
        if name == "OrchestratorPlanSchema":
            return response_schema(
                target_department="Cardiology",
                visit_type="Echocardiogram Follow-Up",
                task_team="Reception",
                task_title="Follow up on Cardiology intake & confirm registration",
            )
        if name == "GeminiEnquiryScreeningOutput":
            return GeminiEnquiryScreeningOutput(
                category="appointment_scheduling",
                contains_clinical_content=False,
                ambiguity_flag=False,
                risk_flags=[],
                confidence=0.95,
                administrative_draft_reply="Your Cardiology appointment is matched; confirmation will follow staff review.",
            )
        return GeminiDocumentExtractionOutput(
            patient_name="Marcus Chen",
            date_of_birth="1984-04-12",
            department="Cardiology",
            referral_reason="Outpatient echocardiogram",
            insurance_id="POL-88210",
        )


def test_signature_workflow_pause_restart_recovery_and_complete(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]
    patient_id = phase2_db["patient_a2_id"]
    storage = FakeStorageBackend()
    llm = MockOrchestratorLLM()
    checkpointer = MemorySaver()

    doc = upload_and_process_document(
        db,
        ctx=ctx_a1,
        file_name="marcus_referral.pdf",
        mime_type="application/pdf",
        content=_make_pdf_bytes("Patient: Marcus Chen. DOB: 1984-04-12. Cardiology Echo Referral."),
        document_type="GP Referral",
        department="Cardiology",
        patient_id=patient_id,
        storage_client=storage,
        llm_client=llm,  # type: ignore[arg-type]
    )
    db.flush()

    target_day = (datetime.now(timezone.utc) + timedelta(days=2)).date()
    wf_run, steps, approvals = start_workflow_run(
        db,
        ctx=ctx_a1,
        payload=WorkflowRunRequest(
            instruction=(
                "Process this patient's appointment enquiry, extract their registration details, "
                "find an available appointment slot, prepare a confirmation and assign a follow-up task to reception."
            ),
            patient_id=patient_id,
            patient_name="Marcus Chen",
            document_id=doc.id,
            preferred_date=target_day,
        ),
        idempotency_key="sig-wf-1",
        checkpointer=checkpointer,
        llm_client=llm,  # type: ignore[arg-type]
        storage_client=storage,
    )
    db.commit()

    # Paused at human approval gate
    assert wf_run.status == "Waiting for Approval"
    assert len(steps) == 5
    assert len(approvals) == 1
    approval = approvals[0]
    assert approval.status == "Pending"

    # Before approval: provisional hold exists, zero tasks created, enquiry not yet Sent
    appts = list(db.scalars(select(Appointment).where(Appointment.organization_id == ctx_a1.organization_id)).all())
    assert len(appts) == 1
    assert appts[0].status == "Provisional AI Match"
    assert db.scalar(select(StaffTask).where(StaffTask.workflow_run_id == wf_run.id)) is None

    # Idempotent replay does NOT duplicate workflow, approval, or hold
    wf_replay, _, apr_replay = start_workflow_run(
        db,
        ctx=ctx_a1,
        payload=WorkflowRunRequest(
            instruction=(
                "Process this patient's appointment enquiry, extract their registration details, "
                "find an available appointment slot, prepare a confirmation and assign a follow-up task to reception."
            ),
            patient_id=patient_id,
            patient_name="Marcus Chen",
            document_id=doc.id,
            preferred_date=target_day,
        ),
        idempotency_key="sig-wf-1",
        checkpointer=checkpointer,
        llm_client=llm,  # type: ignore[arg-type]
        storage_client=storage,
    )
    assert wf_replay.id == wf_run.id
    assert len(apr_replay) == 1

    # Hash mismatch tampering rejected; workflow stays Waiting for Approval
    with pytest.raises(ConflictError, match="hash mismatch"):
        resume_workflow_after_approval(
            db,
            ctx=ctx_a2,
            approval_id=approval.id,
            payload=ApprovalDecisionRequest(
                decision="Approved",
                expected_action_hash="f" * 64,
            ),
            checkpointer=checkpointer,
        )
    db.rollback()

    # Resume with fresh graph compilation backed by same checkpointer (simulated restart)
    decided_apr, decision_row, resumed_run = resume_workflow_after_approval(
        db,
        ctx=ctx_a2,
        approval_id=approval.id,
        payload=ApprovalDecisionRequest(
            decision="Approved",
            expected_action_hash=approval.action_hash,
            notes="Verified slot and registration.",
        ),
        idempotency_key="sig-approve-1",
        checkpointer=checkpointer,
        llm_client=llm,  # type: ignore[arg-type]
        storage_client=storage,
    )
    db.commit()

    assert decided_apr.status == "Approved"
    assert decision_row.reviewer_id == ctx_a2.user_id
    assert resumed_run is not None
    assert resumed_run.status == "Completed"
    assert resumed_run.completed_at is not None

    # Verify downstream side effects executed exactly once
    confirmed_appts = list(db.scalars(select(Appointment).where(Appointment.organization_id == ctx_a1.organization_id)).all())
    assert len(confirmed_appts) == 1
    assert confirmed_appts[0].status == "Confirmed"

    created_tasks = list(db.scalars(select(StaffTask).where(StaffTask.workflow_run_id == wf_run.id)).all())
    assert len(created_tasks) == 1
    assert created_tasks[0].team == "Reception"

    enq = db.scalar(select(PatientEnquiry).where(PatientEnquiry.organization_id == ctx_a1.organization_id))
    assert enq is not None and enq.status == "Sent"

    audit_actions = [
        a.action
        for a in db.scalars(select(AuditLog).where(AuditLog.workflow_run_id == wf_run.id)).all()
    ]
    assert "Workflow Run Initiated" in audit_actions
    assert "Approval Approved" in audit_actions
    assert "Workflow Completed" in audit_actions


def test_workflow_rejection_frees_provisional_hold_and_never_completes(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]
    patient_id = phase2_db["patient_a_id"]
    checkpointer = MemorySaver()
    target_day = (datetime.now(timezone.utc) + timedelta(days=3)).date()

    wf_run, _, approvals = start_workflow_run(
        db,
        ctx=ctx_a1,
        payload=WorkflowRunRequest(
            instruction="Schedule Cardiology appointment and assign follow-up task to reception",
            patient_id=patient_id,
            patient_name="Eleanor Vance",
            preferred_date=target_day,
        ),
        idempotency_key="rej-wf-1",
        checkpointer=checkpointer,
    )
    db.commit()

    apr = approvals[0]
    _, _, resumed = resume_workflow_after_approval(
        db,
        ctx=ctx_a2,
        approval_id=apr.id,
        payload=ApprovalDecisionRequest(
            decision="Rejected",
            expected_action_hash=apr.action_hash,
            notes="Patient requested a different week.",
        ),
        checkpointer=checkpointer,
    )
    db.commit()

    assert resumed.status == "Cancelled"
    appt = db.scalar(select(Appointment).where(Appointment.organization_id == ctx_a1.organization_id))
    assert appt.status == "Cancelled"
    assert db.scalar(select(StaffTask).where(StaffTask.workflow_run_id == wf_run.id)) is None

    # All 16 slots remain open after rejection
    open_slots = find_available_slots(db, ctx=ctx_a1, department="Cardiology", target_date=target_day)
    assert len(open_slots) == 16


def test_workflow_never_marks_completed_when_confirmation_fails(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]
    patient_id = phase2_db["patient_a_id"]
    checkpointer = MemorySaver()
    target_day = (datetime.now(timezone.utc) + timedelta(days=4)).date()

    wf_run, _, approvals = start_workflow_run(
        db,
        ctx=ctx_a1,
        payload=WorkflowRunRequest(
            instruction="Schedule Cardiology appointment and assign follow-up task to reception",
            patient_id=patient_id,
            patient_name="Eleanor Vance",
            preferred_date=target_day,
        ),
        idempotency_key="fail-wf-1",
        checkpointer=checkpointer,
    )
    db.commit()

    # Expire the provisional hold before staff approves
    appt = db.scalar(select(Appointment).where(Appointment.organization_id == ctx_a1.organization_id))
    appt.provisional_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db.flush()

    apr = approvals[0]
    _, _, resumed = resume_workflow_after_approval(
        db,
        ctx=ctx_a2,
        approval_id=apr.id,
        payload=ApprovalDecisionRequest(
            decision="Approved",
            expected_action_hash=apr.action_hash,
        ),
        checkpointer=checkpointer,
    )
    db.commit()

    assert resumed.status == "Failed"
    assert resumed.completed_at is None
    assert "expired" in (resumed.error_message or "").lower()
    # Task must NOT have been created when appointment confirmation failed
    assert db.scalar(select(StaffTask).where(StaffTask.workflow_run_id == wf_run.id)) is None


def test_workflow_rolls_back_earlier_approval_side_effects_when_later_operation_fails(
    phase2_db, monkeypatch
):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]
    patient_id = phase2_db["patient_a_id"]
    checkpointer = MemorySaver()
    target_day = (datetime.now(timezone.utc) + timedelta(days=5)).date()

    wf_run, _, approvals = start_workflow_run(
        db,
        ctx=ctx_a1,
        payload=WorkflowRunRequest(
            instruction="Schedule Cardiology appointment and assign follow-up task to reception",
            patient_id=patient_id,
            patient_name="Eleanor Vance",
            preferred_date=target_day,
        ),
        idempotency_key="atomic-wf-1",
        checkpointer=checkpointer,
    )
    db.commit()

    def _fail_task(*_args, **_kwargs):
        raise ConflictError("simulated downstream task failure")

    import app.agents.nodes.execute_approved as execute_module

    monkeypatch.setattr(execute_module, "create_task", _fail_task)
    _, _, resumed = resume_workflow_after_approval(
        db,
        ctx=ctx_a2,
        approval_id=approvals[0].id,
        payload=ApprovalDecisionRequest(
            decision="Approved", expected_action_hash=approvals[0].action_hash
        ),
        checkpointer=checkpointer,
    )
    db.commit()

    assert resumed.status == "Failed"
    assert "simulated downstream task failure" in (resumed.error_message or "")
    appt = db.scalar(select(Appointment).where(Appointment.organization_id == ctx_a1.organization_id))
    assert appt is not None and appt.status == "Provisional AI Match"
    assert db.scalar(select(StaffTask).where(StaffTask.workflow_run_id == wf_run.id)) is None


def test_runtime_checkpointer_fails_closed_in_production(monkeypatch):
    from app.agents.orchestrator import graph as graph_mod
    from app.core.config import get_settings
    from app.core.errors import ExternalServiceUnavailableError

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://careops_app:pw@localhost:5432/careops")
    monkeypatch.setenv("MIGRATION_DATABASE_URL", "postgresql+psycopg://postgres:pw@localhost:5432/careops")
    get_settings.cache_clear()

    def _broken_pool(*args, **kwargs):
        raise RuntimeError("simulated pool outage")

    monkeypatch.setattr(graph_mod, "ConnectionPool", _broken_pool)
    try:
        with pytest.raises(ExternalServiceUnavailableError, match="production"):
            with graph_mod.runtime_checkpointer():
                pass
    finally:
        get_settings.cache_clear()


def test_runtime_checkpointer_uses_runtime_url_and_never_runs_schema_setup(monkeypatch):
    from app.agents.orchestrator import graph as graph_mod
    from app.core.config import get_settings

    monkeypatch.setenv("APP_ENV", "production")
    runtime_url = "postgresql+psycopg://careops_app:runtime@runtime-host:5432/careops"
    migration_url = "postgresql+psycopg://postgres:privileged@migration-host:5432/careops"
    monkeypatch.setenv("DATABASE_URL", runtime_url)
    monkeypatch.setenv("MIGRATION_DATABASE_URL", migration_url)
    get_settings.cache_clear()

    captured: dict[str, object] = {}

    class FakeConnection:
        def execute(self, sql: str):
            captured["readiness_sql"] = sql
            return self

        def fetchone(self):
            return {"version": 9}

    class FakePool:
        def __init__(self, *, conninfo: str, **_kwargs):
            captured["conninfo"] = conninfo

        def wait(self):
            return None

        def connection(self):
            class ConnectionContext:
                def __enter__(self_inner):
                    return FakeConnection()

                def __exit__(self_inner, *_args):
                    return False

            return ConnectionContext()

        def close(self):
            captured["closed"] = True

    class FakeSaver:
        def __init__(self, _pool):
            captured["saver_created"] = True

        def setup(self):
            raise AssertionError("runtime must not run privileged PostgresSaver.setup()")

    monkeypatch.setattr(graph_mod, "ConnectionPool", FakePool)
    monkeypatch.setattr(graph_mod, "PostgresSaver", FakeSaver)
    try:
        with graph_mod.runtime_checkpointer() as saver:
            assert isinstance(saver, FakeSaver)
        assert captured["conninfo"].startswith("postgresql://careops_app:runtime@runtime-host")
        assert "privileged" not in str(captured["conninfo"])
        assert "max(v)" in str(captured["readiness_sql"])
        assert captured["closed"] is True
    finally:
        get_settings.cache_clear()
