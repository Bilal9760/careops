"""Idempotent synthetic seed data for Northstar Medical Centre (development & demo)."""

from datetime import datetime, time, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import build_engine
from app.models import (
    AgentDefinition,
    Appointment,
    AuditLog,
    Clinician,
    ClinicianSchedule,
    IntegrationConnector,
    Organization,
    OrganizationMember,
    Patient,
    PatientEnquiry,
    Profile,
    StaffTask,
)

NORTHSTAR_ORG_ID = UUID("11111111-1111-1111-1111-111111111111")
STAFF_IDS = {
    "mercer": UUID("22222222-2222-2222-2222-222222222201"),
    "okafor": UUID("22222222-2222-2222-2222-222222222202"),
    "lin": UUID("22222222-2222-2222-2222-222222222203"),
    "alvarez": UUID("22222222-2222-2222-2222-222222222204"),
}


def seed_northstar(db: Session) -> None:
    """Populate Northstar Medical Centre with synthetic MVP records if missing."""
    org = db.scalar(select(Organization).where(Organization.id == NORTHSTAR_ORG_ID))
    if org is None:
        org = Organization(
            id=NORTHSTAR_ORG_ID,
            name="Northstar Medical Centre",
            campus_code="NMC-MAIN",
            is_active=True,
            settings={
                "require_approval_bookings": True,
                "require_approval_outbound_replies": True,
                "require_approval_billing_over_limit": True,
                "billing_approval_threshold": 500,
                "require_approval_discharge_packets": True,
                "audit_retention_days": 365,
            },
        )
        db.add(org)
        db.flush()

    staff_rows = [
        (
            STAFF_IDS["mercer"],
            "h.mercer@northstarmed.org",
            "Dr. Hannah Mercer",
            "HM",
            "admin",
            "Executive Administration",
        ),
        (
            STAFF_IDS["okafor"],
            "d.okafor@northstarmed.org",
            "David Okafor",
            "DO",
            "reception_coordinator",
            "Reception & Admissions",
        ),
        (
            STAFF_IDS["lin"],
            "c.lin@northstarmed.org",
            "Claire Lin",
            "CL",
            "operations_manager",
            "Cardiology Outpatient",
        ),
        (
            STAFF_IDS["alvarez"],
            "m.alvarez@northstarmed.org",
            "Martin Alvarez",
            "MA",
            "billing_supervisor",
            "Outpatient Billing",
        ),
    ]
    for uid, email, full_name, initials, role, dept in staff_rows:
        if db.scalar(select(Profile).where(Profile.id == uid)) is None:
            db.add(Profile(id=uid, email=email, full_name=full_name, initials=initials, is_active=True))
            db.flush()
        existing_member = db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == NORTHSTAR_ORG_ID,
                OrganizationMember.user_id == uid,
            )
        )
        if existing_member is None:
            db.add(
                OrganizationMember(
                    organization_id=NORTHSTAR_ORG_ID,
                    user_id=uid,
                    role=role,
                    department=dept,
                    is_active=True,
                )
            )

    agents_spec = [
        (
            "patient_communication",
            "Patient Communication Agent",
            "Patient Enquiry Triage & Reply Drafting",
            "Front Desk & Patient Portal",
            True,
            False,
            "Blocks outbound replies on clinical/symptom/medication questions; routes immediately to clinician triage.",
            ["Administrative triage", "Conservative clinical escalation", "Pre-visit instruction drafting"],
        ),
        (
            "documentation",
            "Documentation Agent",
            "Referral & Intake Packet Extraction",
            "Medical Records & Admissions",
            True,
            False,
            "Separates extracted proposals from verified fields; flags scanned, encrypted, or missing data for review.",
            ["PDF/DOCX text extraction", "Structured registration parsing", "Missing-field flagging"],
        ),
        (
            "appointment",
            "Appointment Agent",
            "Slot Matching & Clinician Calendar Sync",
            "Cardiology, Radiology, General Surgery",
            True,
            False,
            "Deterministic availability checks only; provisional holds require human confirmation before booking.",
            ["Deterministic slot lookup", "Expiring provisional hold", "Double-booking guard"],
        ),
        (
            "staff_workflow",
            "Staff Workflow Agent",
            "Role-Routed Follow-Up Assignment",
            "Reception, Cardiology, Billing, Ward B",
            True,
            False,
            "Assigns tasks strictly to valid organizational teams and roles with full audit logging.",
            ["Reception task preparation", "Department routing", "Workflow follow-up"],
        ),
        (
            "finance",
            "Finance Agent",
            "Draft Invoice & Billing Reconciliation",
            "Outpatient Billing & Claims",
            False,
            True,
            "Preview only in MVP. Invoice issuance and adjustments require supervisor approval.",
            ["Invoice draft preview"],
        ),
        (
            "discharge",
            "Discharge Coordination Agent",
            "Administrative Discharge Checklists",
            "Inpatient Wards A & B",
            False,
            True,
            "Preview only in MVP. Never determines clinical discharge readiness.",
            ["Discharge checklist preview"],
        ),
        (
            "reporting",
            "Reporting Agent",
            "Operational KPIs & Turnaround Analytics",
            "Hospital Executive Operations",
            False,
            True,
            "Preview only in MVP. Aggregates verified database timestamps only.",
            ["Operational summary preview"],
        ),
        (
            "patient_support",
            "Patient Support Agent",
            "Approved Administrative FAQ Assistance",
            "Cross-Hospital Patient Support",
            False,
            True,
            "Preview only in MVP. Escalates all clinical, symptom, and medication queries.",
            ["Administrative FAQ preview"],
        ),
    ]
    for code, name, role, scope, mvp_impl, preview, guardrail, caps in agents_spec:
        existing_agent = db.scalar(
            select(AgentDefinition).where(
                AgentDefinition.organization_id == NORTHSTAR_ORG_ID,
                AgentDefinition.code == code,
            )
        )
        if existing_agent is None:
            db.add(
                AgentDefinition(
                    organization_id=NORTHSTAR_ORG_ID,
                    code=code,
                    name=name,
                    role=role,
                    department_scope=scope,
                    status="Active" if mvp_impl else "Paused",
                    mvp_implemented=mvp_impl,
                    preview_only=preview,
                    guardrail_rule=guardrail,
                    capabilities=caps,
                    last_action="Seeded MVP definition" if mvp_impl else "Preview only — deferred beyond MVP",
                )
            )

    clinicians_spec = [
        (UUID("33333333-3333-3333-3333-333333333301"), "Dr. Priya Nair", "Cardiology", "Non-Invasive Cardiology"),
        (UUID("33333333-3333-3333-3333-333333333302"), "Dr. Samuel Boateng", "Radiology", "Diagnostic Imaging"),
        (UUID("33333333-3333-3333-3333-333333333303"), "Dr. Elena Rostova", "General Surgery", "Outpatient Surgical Clinic"),
    ]
    for cid, full_name, dept, specialty in clinicians_spec:
        if db.scalar(select(Clinician).where(Clinician.id == cid)) is None:
            db.add(
                Clinician(
                    id=cid,
                    organization_id=NORTHSTAR_ORG_ID,
                    full_name=full_name,
                    department=dept,
                    specialty=specialty,
                    is_active=True,
                )
            )
            db.flush()
            for dow in range(0, 5):
                db.add(
                    ClinicianSchedule(
                        organization_id=NORTHSTAR_ORG_ID,
                        clinician_id=cid,
                        day_of_week=dow,
                        start_time=time(9, 0),
                        end_time=time(17, 0),
                        slot_minutes=30,
                        is_active=True,
                    )
                )

    patients_spec = [
        (UUID("44444444-4444-4444-4444-444444444401"), "SYN-10482", "Eleanor Vance (Synthetic)"),
        (UUID("44444444-4444-4444-4444-444444444402"), "SYN-10499", "Marcus Chen (Synthetic)"),
    ]
    for pid, mrn, pname in patients_spec:
        if db.scalar(select(Patient).where(Patient.id == pid)) is None:
            db.add(
                Patient(
                    id=pid,
                    organization_id=NORTHSTAR_ORG_ID,
                    mrn=mrn,
                    full_name=pname,
                    is_synthetic=True,
                )
            )

    db.flush()

    existing_appt = db.scalar(
        select(Appointment).where(Appointment.organization_id == NORTHSTAR_ORG_ID)
    )
    if existing_appt is None:
        base_day = datetime.now(timezone.utc).replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)
        db.add(
            Appointment(
                organization_id=NORTHSTAR_ORG_ID,
                patient_id=UUID("44444444-4444-4444-4444-444444444401"),
                clinician_id=UUID("33333333-3333-3333-3333-333333333301"),
                department="Cardiology",
                start_at=base_day,
                end_at=base_day + timedelta(minutes=30),
                visit_type="Echocardiogram Follow-Up",
                status="Confirmed",
                matched_by_agent=False,
                notes="Synthetic seeded confirmed appointment.",
            )
        )

    if db.scalar(select(PatientEnquiry).where(PatientEnquiry.organization_id == NORTHSTAR_ORG_ID)) is None:
        db.add(
            PatientEnquiry(
                organization_id=NORTHSTAR_ORG_ID,
                patient_id=UUID("44444444-4444-4444-4444-444444444402"),
                patient_name="Marcus Chen (Synthetic)",
                mrn="SYN-10499",
                channel="Patient Portal",
                subject="Outpatient Cardiology scheduling & registration check",
                message="Hello, I received a GP referral for an outpatient Cardiology consultation next week. Could you help confirm an available slot and what documents I should bring?",
                is_clinical_escalation=False,
                classification="appointment_scheduling",
                status="New",
                assigned_team="Reception",
            )
        )

    if db.scalar(select(StaffTask).where(StaffTask.organization_id == NORTHSTAR_ORG_ID)) is None:
        db.add(
            StaffTask(
                organization_id=NORTHSTAR_ORG_ID,
                title="Verify synthetic GP referral packet for Cardiology intake",
                team="Reception",
                assignee_id=STAFF_IDS["okafor"],
                assignee_name="David Okafor",
                priority="Standard",
                source_agent="Staff Workflow Agent",
                status="Pending",
                notes="Seeded synthetic demonstration task.",
            )
        )

    if db.scalar(select(IntegrationConnector).where(IntegrationConnector.organization_id == NORTHSTAR_ORG_ID)) is None:
        connectors = [
            ("Hospital EHR Bridge", "Demo EHR Sandbox", "HL7 FHIR R4 (Simulated)", "EHR", "Simulated (Demo)"),
            ("Patient Notification Gateway", "Demo Messaging Sandbox", "SMTP / SMS Mock", "Messaging", "Simulated (Demo)"),
            ("Calendar Sync Connector", "Demo Clinic Calendar", "CalDAV Mock", "EHR", "Simulated (Demo)"),
            ("Outpatient Billing Ledger", "Demo Billing Sandbox", "EDI 837 Mock", "Billing", "Simulated (Demo)"),
        ]
        for name, vendor, protocol, category, status in connectors:
            db.add(
                IntegrationConnector(
                    organization_id=NORTHSTAR_ORG_ID,
                    name=name,
                    vendor=vendor,
                    protocol=protocol,
                    category=category,
                    status=status,
                    is_simulated=True,
                    records_synced_today=0,
                    endpoint_summary="Simulated demo connector — no live external hospital connection active.",
                )
            )

    if db.scalar(select(AuditLog).where(AuditLog.organization_id == NORTHSTAR_ORG_ID)) is None:
        db.add(
            AuditLog(
                organization_id=NORTHSTAR_ORG_ID,
                actor_id=None,
                actor_type="system_policy",
                actor_label="CareOps Seed Bootstrap",
                action="Organization Synthetic Workspace Seeded",
                target_type="organization",
                target_id=str(NORTHSTAR_ORG_ID),
                department="Executive Administration",
                policy_check="Passed",
                details="Initialized synthetic Northstar Medical Centre records for MVP demonstration.",
            )
        )

    db.commit()


if __name__ == "__main__":
    bootstrap_engine = build_engine(get_settings().effective_migration_url)
    try:
        with Session(bootstrap_engine) as session:
            seed_northstar(session)
    finally:
        bootstrap_engine.dispose()
    print("Seeded Northstar Medical Centre synthetic records successfully.")
