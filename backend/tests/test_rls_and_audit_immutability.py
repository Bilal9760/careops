"""PostgreSQL integration tests for RLS isolation, connection-pool reuse, rollback safety,
append-only audit_logs, and appointment GiST exclusion constraints.

Requires TEST_MIGRATION_DATABASE_URL (and optionally TEST_DATABASE_URL for careops_app).
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool

from app.core.database import set_rls_tenant_context


@pytest.fixture()
def pg_engines(pg_urls):
    if pg_urls is None:
        pytest.skip("Set TEST_MIGRATION_DATABASE_URL to run PostgreSQL RLS & exclusion tests.")
    admin_url, app_url = pg_urls
    admin_engine = create_engine(admin_url, pool_pre_ping=True)
    # Single-connection pool forces connection reuse across transactions!
    app_engine = create_engine(
        app_url,
        poolclass=QueuePool,
        pool_size=1,
        max_overflow=0,
        pool_pre_ping=True,
    )
    yield admin_engine, app_engine
    admin_engine.dispose()
    app_engine.dispose()


def test_rls_connection_reuse_and_rollback_isolation(pg_engines):
    admin_engine, app_engine = pg_engines
    org_a = uuid4()
    org_b = uuid4()
    user_a = uuid4()
    user_b = uuid4()
    patient_a = uuid4()
    patient_b = uuid4()

    with admin_engine.begin() as conn:
        conn.execute(
            text("INSERT INTO organizations (id, name, campus_code) VALUES (:id, :name, :code)"),
            [
                {"id": org_a, "name": "Org A", "code": f"ORGA-{str(org_a)[:8]}"},
                {"id": org_b, "name": "Org B", "code": f"ORGB-{str(org_b)[:8]}"},
            ],
        )
        conn.execute(
            text("INSERT INTO profiles (id, email, full_name, initials) VALUES (:id, :email, :name, :init)"),
            [
                {"id": user_a, "email": f"{user_a}@orga.test", "name": "User A", "init": "UA"},
                {"id": user_b, "email": f"{user_b}@orgb.test", "name": "User B", "init": "UB"},
            ],
        )
        conn.execute(
            text(
                "INSERT INTO patients (id, organization_id, mrn, full_name) "
                "VALUES (:id, :org_id, :mrn, :name)"
            ),
            [
                {"id": patient_a, "org_id": org_a, "mrn": f"A-{str(patient_a)[:6]}", "name": "Patient A"},
                {"id": patient_b, "org_id": org_b, "mrn": f"B-{str(patient_b)[:6]}", "name": "Patient B"},
            ],
        )

    AppSession = sessionmaker(bind=app_engine, autocommit=False, autoflush=False)

    # Transaction 1: Bind Org A, read Patient A, then ROLLBACK on pooled connection
    with AppSession() as s1:
        set_rls_tenant_context(s1, org_a, user_a)
        rows = s1.execute(text("SELECT id FROM patients")).scalars().all()
        assert rows == [patient_a]
        s1.rollback()

    # Transaction 2 on the SAME reused single pooled connection WITHOUT binding tenant context:
    # Must see ZERO rows (no leaked GUC from rolled-back Transaction 1).
    with AppSession() as s2:
        leaked = s2.execute(text("SELECT current_setting('app.current_org_id', true)")).scalar()
        assert not leaked
        assert s2.execute(text("SELECT id FROM patients")).scalars().all() == []

    # Transaction 3: Bind Org B -> sees ONLY Patient B; cannot UPDATE/DELETE Patient A
    with AppSession() as s3:
        set_rls_tenant_context(s3, org_b, user_b)
        assert s3.execute(text("SELECT id FROM patients")).scalars().all() == [patient_b]
        res = s3.execute(
            text("UPDATE patients SET full_name = 'Tampered' WHERE id = :pid"),
            {"pid": patient_a},
        )
        assert res.rowcount == 0
        del_res = s3.execute(text("DELETE FROM patients WHERE id = :pid"), {"pid": patient_a})
        assert del_res.rowcount == 0
        s3.commit()


def test_audit_logs_append_only_enforced(pg_engines):
    admin_engine, app_engine = pg_engines
    org_id = uuid4()
    user_id = uuid4()
    audit_id = uuid4()

    with admin_engine.begin() as conn:
        conn.execute(
            text("INSERT INTO organizations (id, name, campus_code) VALUES (:id, :name, :code)"),
            {"id": org_id, "name": "Audit Org", "code": f"AUD-{str(org_id)[:8]}"},
        )

    AppSession = sessionmaker(bind=app_engine, autocommit=False, autoflush=False)
    with AppSession() as s:
        set_rls_tenant_context(s, org_id, user_id)
        s.execute(
            text(
                "INSERT INTO audit_logs "
                "(id, organization_id, actor_id, actor_type, actor_label, action, target_type, target_id, department, policy_check, details) "
                "VALUES (:id, :org_id, :actor_id, 'staff_member', 'Test Staff', 'Test Action', 'test', '1', 'Ops', 'Passed', 'Append only check')"
            ),
            {"id": audit_id, "org_id": org_id, "actor_id": user_id},
        )
        s.commit()

    with AppSession() as s:
        set_rls_tenant_context(s, org_id, user_id)
        with pytest.raises((ProgrammingError, Exception)):
            s.execute(
                text("UPDATE audit_logs SET details = 'Modified' WHERE id = :id"),
                {"id": audit_id},
            )
            s.commit()
        s.rollback()

    with AppSession() as s:
        set_rls_tenant_context(s, org_id, user_id)
        with pytest.raises((ProgrammingError, Exception)):
            s.execute(text("DELETE FROM audit_logs WHERE id = :id"), {"id": audit_id})
            s.commit()
        s.rollback()


def test_appointment_exclusion_constraint_and_cancelled_slot_reuse(pg_engines):
    admin_engine, app_engine = pg_engines
    org_id = uuid4()
    user_id = uuid4()
    clinician_id = uuid4()
    patient_1 = uuid4()
    patient_2 = uuid4()
    start_at = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)
    end_at = start_at + timedelta(minutes=30)

    with admin_engine.begin() as conn:
        conn.execute(
            text("INSERT INTO organizations (id, name, campus_code) VALUES (:id, :name, :code)"),
            {"id": org_id, "name": "Appt Org", "code": f"APT-{str(org_id)[:8]}"},
        )
        conn.execute(
            text(
                "INSERT INTO clinicians (id, organization_id, full_name, department, specialty) "
                "VALUES (:id, :org_id, 'Dr. Priya Nair', 'Cardiology', 'Cardiology')"
            ),
            {"id": clinician_id, "org_id": org_id},
        )
        conn.execute(
            text(
                "INSERT INTO patients (id, organization_id, mrn, full_name) "
                "VALUES (:id, :org_id, :mrn, :name)"
            ),
            [
                {"id": patient_1, "org_id": org_id, "mrn": f"P1-{str(patient_1)[:6]}", "name": "Pat 1"},
                {"id": patient_2, "org_id": org_id, "mrn": f"P2-{str(patient_2)[:6]}", "name": "Pat 2"},
            ],
        )

    AppSession = sessionmaker(bind=app_engine, autocommit=False, autoflush=False)
    with AppSession() as s:
        set_rls_tenant_context(s, org_id, user_id)
        # Confirmed appointment occupies 10:00-10:30 UTC
        s.execute(
            text(
                "INSERT INTO appointments (id, organization_id, patient_id, clinician_id, department, start_at, end_at, visit_type, status) "
                "VALUES (:id, :org_id, :pid, :cid, 'Cardiology', :start_at, :end_at, 'Consult', 'Confirmed')"
            ),
            {"id": uuid4(), "org_id": org_id, "pid": patient_1, "cid": clinician_id, "start_at": start_at, "end_at": end_at},
        )
        s.commit()

    # Overlapping Provisional AI Match must fail with IntegrityError (excl_appointments_no_overlap)
    with AppSession() as s:
        set_rls_tenant_context(s, org_id, user_id)
        with pytest.raises(IntegrityError):
            s.execute(
                text(
                    "INSERT INTO appointments (id, organization_id, patient_id, clinician_id, department, start_at, end_at, visit_type, status) "
                    "VALUES (:id, :org_id, :pid, :cid, 'Cardiology', :start_at, :end_at, 'Consult', 'Provisional AI Match')"
                ),
                {
                    "id": uuid4(),
                    "org_id": org_id,
                    "pid": patient_2,
                    "cid": clinician_id,
                    "start_at": start_at + timedelta(minutes=15),
                    "end_at": end_at + timedelta(minutes=15),
                },
            )
            s.commit()
        s.rollback()

    # Cancelled and Expired appointments on a different slot must NOT block a new Confirmed booking
    slot2_start = start_at + timedelta(hours=1)
    slot2_end = slot2_start + timedelta(minutes=30)
    with AppSession() as s:
        set_rls_tenant_context(s, org_id, user_id)
        s.execute(
            text(
                "INSERT INTO appointments (id, organization_id, patient_id, clinician_id, department, start_at, end_at, visit_type, status) "
                "VALUES (:id1, :org_id, :pid1, :cid, 'Cardiology', :s2, :e2, 'Consult', 'Cancelled'), "
                "(:id2, :org_id, :pid2, :cid, 'Cardiology', :s2, :e2, 'Consult', 'Expired'), "
                "(:id3, :org_id, :pid1, :cid, 'Cardiology', :s2, :e2, 'Consult', 'Confirmed')"
            ),
            {
                "id1": uuid4(),
                "id2": uuid4(),
                "id3": uuid4(),
                "org_id": org_id,
                "pid1": patient_1,
                "pid2": patient_2,
                "cid": clinician_id,
                "s2": slot2_start,
                "e2": slot2_end,
            },
        )
        s.commit()
