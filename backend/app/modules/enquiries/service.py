import re
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenPolicyError, NotFoundError
from app.core.idempotency import check_idempotency, store_idempotency
from app.core.llm import GeminiClient
from app.core.security import RequestContext
from app.models.identity import Organization
from app.models.operations import Patient, PatientEnquiry
from app.modules.approvals.service import revalidate_approved_action
from app.modules.audit.service import record_audit_event
from app.schemas.enquiries import (
    EnquiryCreate,
    EnquiryEscalateRequest,
    EnquiryReplyRequest,
    EnquiryUpdate,
)

# Layer 1 deterministic clinical/medication/ambiguous safety patterns across English,
# informal phrasing, common misspellings, and common multilingual terms.
CLINICAL_DETERMINISTIC_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "symptom_or_acute_complaint",
        re.compile(
            r"\b("
            r"chest\s*(pain|tight|tite|pressure|ache)|tight\s*chest|tite\s*chest|"
            r"short(ness)?\s*of\s*breath|cant\s*breath|can't\s*breathe|hard\s*to\s*breathe|sob|"
            r"dizz(y|iness)|dizy|vertigo|faint(ed|ing)?|black(ed)?\s*out|"
            r"bleed(ing|in)?|blood\b|hemorrhage|palpitat(ion|ions|ing)|palpatations|"
            r"fever|feaver|chills|nause(a|ous)|nauseus|vomit(ing)?|swoll?en|swelling|"
            r"rash|numb(ness)?|tingl(e|ing)|hurts|pain(ful)?|ache|aching|"
            r"feelin\w*\s*(weird|off|sick|bad|ill)|feeling\s*(weird|off|sick|unwell)"
            r")\b",
            re.IGNORECASE,
        ),
    ),
    (
        "medication_or_dosage_question",
        re.compile(
            r"\b("
            r"meds|medication|medicine|prescription|rx|pill|pills|tablet|tablets|dose|dosage|"
            r"side\s*effect(s)?|warfarin|eliquis|apixaban|insulin|metformin|aspirin|"
            r"ibuprofen|antibiotic(s)?|statin|prednisone|blood\s*thinner|"
            r"\d+\s*(mg|mcg|ml|iu)\b|double\s*dose|missed\s*(a\s*)?dose"
            r")\b",
            re.IGNORECASE,
        ),
    ),
    (
        "indirect_clinical_or_diagnostic_query",
        re.compile(
            r"\b("
            r"should\s+i\s+(still\s+)?(take|stop|skip|drive|come|go\s+to\s+er)|"
            r"can\s+i\s+(stop|pause|skip|take|mix)|"
            r"is\s+(this|it)\s+(normal|safe|serious|dangerous)|"
            r"what\s+do\s+(my|the)\s+(lab|blood|test|ecg|ekg|mri|ct|echo|scan)\s+results\s+mean|"
            r"could\s+this\s+be|do\s+i\s+(have|need)|diagnos(e|is)|treatment"
            r")\b",
            re.IGNORECASE,
        ),
    ),
    (
        "multilingual_clinical_terms",
        re.compile(
            r"\b("
            r"dolor|pecho|fiebre|mareo|mareos|sangre|sangrado|medicamento|pastilla|dosis|receta|respirar|sintoma|síntoma|"
            r"douleur|fièvre|fievre|vertige|saignement|médicament|medicament|ordonnance|"
            r"schmerz|schmerzen|fieber|schwindel|medikament|atemnot|blutung|"
            r"bukhar|dard|dawai|saans"
            r")\b",
            re.IGNORECASE,
        ),
    ),
)

PURE_ADMIN_ALLOWLIST_PATTERN = re.compile(
    r"\b("
    r"appointment|schedule|reschedule|booking|slot|time|cancel|confirm|"
    r"parking|hours|address|location|directions|check-?in|registration|"
    r"referral|insurance|invoice|receipt|billing|records|form|documents"
    r")\b",
    re.IGNORECASE,
)


class GeminiEnquiryScreeningOutput(BaseModel):
    category: Literal[
        "appointment_scheduling",
        "administrative_routine",
        "billing_or_records",
        "clinical_question",
        "ambiguous_needs_clinician",
    ]
    contains_clinical_content: bool
    ambiguity_flag: bool
    risk_flags: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    escalation_reason: str | None = None
    administrative_draft_reply: str | None = None


ENQUIRY_SCREENING_SYSTEM_PROMPT = """You are the Patient Communication Triage Classifier for a hospital administrative operations system.
Strict safety policy:
1. You must NEVER provide medical advice, diagnosis, prognosis, test interpretation, or medication/dosage guidance.
2. Classify the patient's message conservatively. If it mentions ANY symptom, physical discomfort, medication, dosage, side effect, test result interpretation, post-procedure concern, or ambiguous clinical safety question (in any language or informal/misspelled phrasing), set contains_clinical_content=true and category="clinical_question".
3. If intent is ambiguous or could reasonably involve patient safety, set ambiguity_flag=true and category="ambiguous_needs_clinician".
4. Only set administrative_draft_reply when contains_clinical_content=false AND ambiguity_flag=false AND category is purely administrative. Keep drafts strictly administrative (scheduling, registration paperwork, hours, parking)."""


def run_deterministic_clinical_screen(subject: str, message: str) -> tuple[bool, list[str]]:
    combined = f"{subject}\n{message}"
    reasons: list[str] = []
    for label, pattern in CLINICAL_DETERMINISTIC_PATTERNS:
        if pattern.search(combined):
            reasons.append(label)
    return bool(reasons), reasons


def screen_enquiry_safety(
    *,
    subject: str,
    message: str,
    llm_client: GeminiClient | None = None,
) -> dict[str, object]:
    """Two-layer fail-closed clinical safety screening.

    Layer 1: Deterministic multilingual/informal/indirect screening.
    Layer 2: Structured Gemini classification when configured.
    Any clinical hit, ambiguity, low confidence (<0.85), or classifier uncertainty
    escalates conservatively and suppresses autonomous reply drafting.
    """
    det_hit, det_reasons = run_deterministic_clinical_screen(subject, message)
    if det_hit:
        return {
            "is_clinical_escalation": True,
            "classification": "clinical_question",
            "confidence": 1.0,
            "escalation_reason": f"Deterministic clinical safety screen triggered ({', '.join(det_reasons)}).",
            "ai_draft_reply": None,
        }

    client = llm_client or GeminiClient()
    if client.is_configured:
        try:
            user_prompt = (
                "<patient_enquiry_untrusted_text>\n"
                f"Subject: {subject}\n"
                f"Message: {message}\n"
                "</patient_enquiry_untrusted_text>"
            )
            parsed = client.generate_structured(
                system_instruction=ENQUIRY_SCREENING_SYSTEM_PROMPT,
                user_content=user_prompt,
                response_schema=GeminiEnquiryScreeningOutput,
            )
            must_escalate = (
                parsed.contains_clinical_content
                or parsed.ambiguity_flag
                or parsed.category in ("clinical_question", "ambiguous_needs_clinician")
                or parsed.confidence < 0.85
            )
            if must_escalate:
                reason = parsed.escalation_reason or (
                    f"Conservative AI safety escalation (category={parsed.category}, confidence={parsed.confidence:.2f})."
                )
                return {
                    "is_clinical_escalation": True,
                    "classification": parsed.category,
                    "confidence": parsed.confidence,
                    "escalation_reason": reason,
                    "ai_draft_reply": None,
                }
            return {
                "is_clinical_escalation": False,
                "classification": parsed.category,
                "confidence": parsed.confidence,
                "escalation_reason": None,
                "ai_draft_reply": parsed.administrative_draft_reply,
            }
        except Exception as exc:
            # Fail-closed when classifier fails or errors out.
            return {
                "is_clinical_escalation": True,
                "classification": "ambiguous_needs_clinician",
                "confidence": 0.0,
                "escalation_reason": f"Fail-closed escalation: clinical classifier error ({type(exc).__name__}).",
                "ai_draft_reply": None,
            }

    # Gemini is not configured: fail closed unless the message clearly matches purely administrative topics.
    combined = f"{subject} {message}"
    if PURE_ADMIN_ALLOWLIST_PATTERN.search(combined) and len(combined.strip()) <= 600:
        return {
            "is_clinical_escalation": False,
            "classification": "administrative_routine",
            "confidence": None,
            "escalation_reason": None,
            "ai_draft_reply": (
                "Thank you for contacting Northstar Medical Centre. An administrative coordinator "
                "will review your request and follow up with confirmation details shortly."
            ),
        }

    return {
        "is_clinical_escalation": True,
        "classification": "ambiguous_needs_clinician",
        "confidence": None,
        "escalation_reason": "Fail-closed escalation: ambiguous message requires clinician triage while AI classifier is unconfigured.",
        "ai_draft_reply": None,
    }


def create_enquiry(
    db: Session,
    *,
    ctx: RequestContext,
    payload: EnquiryCreate,
    idempotency_key: str | None = None,
    llm_client: GeminiClient | None = None,
) -> PatientEnquiry:
    if "enquiries:create" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: enquiries:create")

    endpoint = "POST /api/v1/enquiries"
    cached, req_hash = check_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
    )
    if cached is not None:
        return get_enquiry(db, ctx=ctx, enquiry_id=UUID(cached.body["enquiry_id"]))

    if payload.patient_id is not None:
        patient = db.scalar(
            select(Patient).where(
                Patient.organization_id == ctx.organization_id,
                Patient.id == payload.patient_id,
            )
        )
        if patient is None:
            raise NotFoundError("Patient record not found in organization.")

    screening = screen_enquiry_safety(
        subject=payload.subject,
        message=payload.message,
        llm_client=llm_client,
    )
    is_esc = bool(screening["is_clinical_escalation"])
    status_val = "Escalated to Clinician" if is_esc else (
        "Draft Ready" if screening["ai_draft_reply"] else "New"
    )
    assigned_team = "Clinical Triage" if is_esc else payload.assigned_team

    enquiry = PatientEnquiry(
        organization_id=ctx.organization_id,
        patient_id=payload.patient_id,
        patient_name=payload.patient_name,
        mrn=payload.mrn,
        channel=payload.channel,
        subject=payload.subject,
        message=payload.message,
        received_at=datetime.now(timezone.utc),
        is_clinical_escalation=is_esc,
        escalation_reason=screening["escalation_reason"],  # type: ignore[arg-type]
        classification=str(screening["classification"]),
        confidence=screening["confidence"],  # type: ignore[arg-type]
        status=status_val,
        assigned_team=assigned_team,
        ai_draft_reply=None if is_esc else screening["ai_draft_reply"],  # type: ignore[arg-type]
    )
    db.add(enquiry)
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Patient Enquiry Screened & Recorded",
        target_type="enquiry",
        target_id=str(enquiry.id),
        department=enquiry.assigned_team,
        policy_check="Escalated" if is_esc else "Passed",
        details=enquiry.escalation_reason or f"Classified as {enquiry.classification}.",
        after_state={
            "status": enquiry.status,
            "is_clinical_escalation": enquiry.is_clinical_escalation,
            "classification": enquiry.classification,
        },
    )
    store_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_sha256=req_hash,
        status_code=201,
        response_body={"enquiry_id": str(enquiry.id)},
    )
    return enquiry


def list_enquiries(db: Session, *, ctx: RequestContext) -> list[PatientEnquiry]:
    if "enquiries:read" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: enquiries:read")
    stmt = (
        select(PatientEnquiry)
        .where(PatientEnquiry.organization_id == ctx.organization_id)
        .order_by(PatientEnquiry.received_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_enquiry(db: Session, *, ctx: RequestContext, enquiry_id: UUID) -> PatientEnquiry:
    if "enquiries:read" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: enquiries:read")
    row = db.scalar(
        select(PatientEnquiry).where(
            PatientEnquiry.organization_id == ctx.organization_id,
            PatientEnquiry.id == enquiry_id,
        )
    )
    if row is None:
        raise NotFoundError("Patient enquiry not found in organization.")
    return row


def update_enquiry(
    db: Session,
    *,
    ctx: RequestContext,
    enquiry_id: UUID,
    payload: EnquiryUpdate,
) -> PatientEnquiry:
    if "enquiries:reply" not in ctx.permissions and "enquiries:escalate" not in ctx.permissions:
        raise ForbiddenPolicyError("Insufficient permissions to update enquiry.")

    enquiry = db.scalar(
        select(PatientEnquiry)
        .where(
            PatientEnquiry.organization_id == ctx.organization_id,
            PatientEnquiry.id == enquiry_id,
        )
        .with_for_update()
    )
    if enquiry is None:
        raise NotFoundError("Patient enquiry not found in organization.")

    if enquiry.is_clinical_escalation and payload.ai_draft_reply is not None:
        raise ConflictError(
            "Cannot attach an administrative draft reply to a clinically escalated enquiry."
        )

    before_state = {"assigned_team": enquiry.assigned_team, "status": enquiry.status}
    if payload.assigned_team is not None:
        enquiry.assigned_team = payload.assigned_team
    if payload.ai_draft_reply is not None:
        enquiry.ai_draft_reply = payload.ai_draft_reply
        if enquiry.status == "New":
            enquiry.status = "Draft Ready"
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Patient Enquiry Updated",
        target_type="enquiry",
        target_id=str(enquiry.id),
        department=enquiry.assigned_team,
        policy_check="Passed",
        details="Updated enquiry routing or administrative draft.",
        before_state=before_state,
        after_state={"assigned_team": enquiry.assigned_team, "status": enquiry.status},
    )
    return enquiry


def escalate_enquiry(
    db: Session,
    *,
    ctx: RequestContext,
    enquiry_id: UUID,
    payload: EnquiryEscalateRequest,
) -> PatientEnquiry:
    if "enquiries:escalate" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: enquiries:escalate")

    enquiry = db.scalar(
        select(PatientEnquiry)
        .where(
            PatientEnquiry.organization_id == ctx.organization_id,
            PatientEnquiry.id == enquiry_id,
        )
        .with_for_update()
    )
    if enquiry is None:
        raise NotFoundError("Patient enquiry not found in organization.")

    before_state = {"status": enquiry.status, "is_clinical_escalation": enquiry.is_clinical_escalation}
    enquiry.is_clinical_escalation = True
    enquiry.escalation_reason = payload.reason
    enquiry.status = "Escalated to Clinician"
    enquiry.assigned_team = "Clinical Triage"
    enquiry.ai_draft_reply = None
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Patient Enquiry Escalated to Clinician",
        target_type="enquiry",
        target_id=str(enquiry.id),
        department="Clinical Triage",
        policy_check="Escalated",
        details=payload.reason,
        before_state=before_state,
        after_state={"status": enquiry.status, "is_clinical_escalation": True},
    )
    return enquiry


def send_enquiry_reply(
    db: Session,
    *,
    ctx: RequestContext,
    enquiry_id: UUID,
    payload: EnquiryReplyRequest,
    idempotency_key: str | None = None,
    expected_approval_action_type: str = "send_patient_reply",
) -> PatientEnquiry:
    """Record an authorized simulated administrative reply after enforcing clinical & approval checks."""
    if "enquiries:reply" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: enquiries:reply")

    if ctx.actor_type != "staff_member":
        raise ForbiddenPolicyError("Agents cannot autonomously send outbound patient replies.")

    endpoint = f"POST /api/v1/enquiries/{enquiry_id}/reply"
    cached, req_hash = check_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
    )
    if cached is not None:
        return get_enquiry(db, ctx=ctx, enquiry_id=enquiry_id)

    enquiry = db.scalar(
        select(PatientEnquiry)
        .where(
            PatientEnquiry.organization_id == ctx.organization_id,
            PatientEnquiry.id == enquiry_id,
        )
        .with_for_update()
    )
    if enquiry is None:
        raise NotFoundError("Patient enquiry not found in organization.")

    if enquiry.is_clinical_escalation or enquiry.status == "Escalated to Clinician":
        record_audit_event(
            db,
            organization_id=ctx.organization_id,
            actor_id=ctx.user_id,
            actor_type=ctx.actor_type,
            actor_label=ctx.full_name,
            action="Blocked Reply to Clinical Enquiry",
            target_type="enquiry",
            target_id=str(enquiry.id),
            department=enquiry.assigned_team,
            policy_check="Escalated",
            details="Blocked outbound reply attempt on clinically escalated or ambiguous enquiry.",
        )
        raise ConflictError(
            "Clinical or ambiguous enquiries cannot receive automated or direct administrative replies."
        )

    org = db.scalar(select(Organization).where(Organization.id == ctx.organization_id))
    require_approval = bool((org.settings or {}).get("require_approval_outbound_replies", True)) if org else True
    if require_approval:
        if payload.approval_id is None:
            raise ForbiddenPolicyError(
                "Organization policy requires an Approved approval_id before dispatching a patient reply."
            )
        approved_action = revalidate_approved_action(
            db,
            organization_id=ctx.organization_id,
            approval_id=payload.approval_id,
            expected_action_type=expected_approval_action_type,
            expected_linked_record_id=None if expected_approval_action_type != "send_patient_reply" else enquiry.id,
        )
        # Approval must cover the exact outbound text, not only the target
        # enquiry. This prevents a caller from substituting unreviewed content
        # after a staff member approved a draft.
        approved_reply = (approved_action.draft_payload or {}).get("draft_reply")
        if approved_reply != payload.final_reply:
            raise ConflictError(
                "Reply content does not match the exact approved patient communication draft."
            )

    if enquiry.status == "Sent":
        return enquiry

    before_state = {"status": enquiry.status}
    enquiry.ai_draft_reply = payload.final_reply
    enquiry.status = "Sent"
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Simulated Patient Reply Recorded",
        target_type="enquiry",
        target_id=str(enquiry.id),
        department=enquiry.assigned_team,
        policy_check="Passed",
        details="Simulated administrative reply recorded (no live external email/SMS connector active).",
        before_state=before_state,
        after_state={"status": enquiry.status},
    )
    store_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_sha256=req_hash,
        status_code=200,
        response_body={"enquiry_id": str(enquiry.id), "status": enquiry.status},
    )
    return enquiry
