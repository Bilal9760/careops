from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import require_permission
from app.core.security import RequestContext
from app.models.approvals import Approval
from app.models.operations import Appointment, DocumentRecord, PatientEnquiry, StaffTask
from app.models.workflows import WorkflowRun

router = APIRouter(prefix="/analytics", tags=["analytics"])


class AnalyticsSummaryOut(BaseModel):
    total_workflows: int
    completed_workflows: int
    waiting_for_approval_workflows: int
    failed_workflows: int
    pending_approvals: int
    confirmed_appointments: int
    provisional_appointments: int
    open_tasks: int
    escalated_enquiries: int
    documents_needing_review: int


@router.get("/summary", response_model=AnalyticsSummaryOut)
def get_analytics_summary(
    ctx: RequestContext = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> AnalyticsSummaryOut:
    """Compute operational analytics strictly from verified database counts."""
    org_id = ctx.organization_id

    total_wf = db.scalar(
        select(func.count(WorkflowRun.id)).where(WorkflowRun.organization_id == org_id)
    ) or 0
    completed_wf = db.scalar(
        select(func.count(WorkflowRun.id)).where(
            WorkflowRun.organization_id == org_id, WorkflowRun.status == "Completed"
        )
    ) or 0
    waiting_wf = db.scalar(
        select(func.count(WorkflowRun.id)).where(
            WorkflowRun.organization_id == org_id,
            WorkflowRun.status == "Waiting for Approval",
        )
    ) or 0
    failed_wf = db.scalar(
        select(func.count(WorkflowRun.id)).where(
            WorkflowRun.organization_id == org_id, WorkflowRun.status == "Failed"
        )
    ) or 0
    pending_approvals = db.scalar(
        select(func.count(Approval.id)).where(
            Approval.organization_id == org_id, Approval.status == "Pending"
        )
    ) or 0
    confirmed_appts = db.scalar(
        select(func.count(Appointment.id)).where(
            Appointment.organization_id == org_id, Appointment.status == "Confirmed"
        )
    ) or 0
    provisional_appts = db.scalar(
        select(func.count(Appointment.id)).where(
            Appointment.organization_id == org_id,
            Appointment.status == "Provisional AI Match",
        )
    ) or 0
    open_tasks = db.scalar(
        select(func.count(StaffTask.id)).where(
            StaffTask.organization_id == org_id,
            StaffTask.status.in_(["Pending", "In Progress"]),
        )
    ) or 0
    escalated_enquiries = db.scalar(
        select(func.count(PatientEnquiry.id)).where(
            PatientEnquiry.organization_id == org_id,
            PatientEnquiry.is_clinical_escalation.is_(True),
        )
    ) or 0
    docs_review = db.scalar(
        select(func.count(DocumentRecord.id)).where(
            DocumentRecord.organization_id == org_id,
            DocumentRecord.status == "Needs Review",
        )
    ) or 0

    return AnalyticsSummaryOut(
        total_workflows=int(total_wf),
        completed_workflows=int(completed_wf),
        waiting_for_approval_workflows=int(waiting_wf),
        failed_workflows=int(failed_wf),
        pending_approvals=int(pending_approvals),
        confirmed_appointments=int(confirmed_appts),
        provisional_appointments=int(provisional_appts),
        open_tasks=int(open_tasks),
        escalated_enquiries=int(escalated_enquiries),
        documents_needing_review=int(docs_review),
    )
