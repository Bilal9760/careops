from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, set_rls_tenant_context
from app.core.llm import GeminiClient
from app.core.security import RequestContext
from app.core.storage import DocumentStorageBackend, SupabaseStorageClient
from app.models.agents import AgentDefinition, AgentExecution
from app.models.workflows import WorkflowStep
from app.agents.orchestrator.state import CareOpsGraphState


def build_request_context_from_state(
    state: CareOpsGraphState,
    *,
    actor_type: str = "staff_member",
) -> RequestContext:
    return RequestContext(
        user_id=UUID(state["initiated_by"]),
        organization_id=UUID(state["organization_id"]),
        organization_name=state.get("organization_name", "Northstar Medical Centre"),
        role=state.get("initiated_by_role", "admin"),
        permissions=frozenset(state.get("initiated_by_permissions", [])),
        email=state.get("initiated_by_email", ""),
        full_name=state.get("initiated_by_name", "Staff Coordinator"),
        department=state.get("initiated_by_department", "Operations"),
        actor_type=actor_type,
    )


@contextmanager
def node_db_session(
    state: CareOpsGraphState,
    config: RunnableConfig | None,
) -> Iterator[Session]:
    """Yield a tenant-bound SQLAlchemy session from config or a fresh SessionLocal on resume."""
    configurable = (config or {}).get("configurable", {})
    injected_db = configurable.get("db")
    org_id = UUID(state["organization_id"])
    user_id = UUID(state["initiated_by"])

    if injected_db is not None:
        set_rls_tenant_context(injected_db, org_id, user_id)
        yield injected_db
        return

    db = SessionLocal()
    try:
        set_rls_tenant_context(db, org_id, user_id)
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_node_clients(config: RunnableConfig | None) -> tuple[GeminiClient, DocumentStorageBackend]:
    configurable = (config or {}).get("configurable", {})
    llm_client = configurable.get("llm_client") or GeminiClient()
    storage_client = configurable.get("storage_client") or SupabaseStorageClient()
    return llm_client, storage_client


def get_existing_step(
    db: Session,
    *,
    workflow_run_id: UUID,
    step_key: str,
) -> WorkflowStep | None:
    return db.scalar(
        select(WorkflowStep).where(
            WorkflowStep.workflow_run_id == workflow_run_id,
            WorkflowStep.step_key == step_key,
        )
    )


def record_step_idempotent(
    db: Session,
    *,
    organization_id: UUID,
    workflow_run_id: UUID,
    step_key: str,
    step_order: int,
    title: str,
    agent_code: str,
    agent_name: str,
    status: str,
    summary: str,
    output_payload: dict[str, Any],
    requires_approval: bool = False,
) -> WorkflowStep:
    """Create or update a WorkflowStep and AgentExecution idempotently."""
    now_utc = datetime.now(timezone.utc)
    existing = get_existing_step(db, workflow_run_id=workflow_run_id, step_key=step_key)
    if existing is not None:
        existing.status = status
        existing.summary = summary
        existing.output_payload = output_payload
        existing.requires_approval = requires_approval
        existing.executed_at = now_utc
        db.flush()
        return existing

    step = WorkflowStep(
        organization_id=organization_id,
        workflow_run_id=workflow_run_id,
        step_key=step_key,
        step_order=step_order,
        title=title,
        agent_code=agent_code,
        agent_name=agent_name,
        status=status,
        summary=summary,
        output_payload=output_payload,
        requires_approval=requires_approval,
        executed_at=now_utc,
    )
    db.add(step)

    agent = db.scalar(
        select(AgentDefinition).where(
            AgentDefinition.organization_id == organization_id,
            AgentDefinition.code == agent_code,
        )
    )
    if agent is not None:
        agent.last_action = summary[:500]
        agent.last_activity_at = now_utc
        db.add(
            AgentExecution(
                organization_id=organization_id,
                workflow_run_id=workflow_run_id,
                agent_id=agent.id,
                step_key=step_key,
                status=status,
                input_summary=title,
                output_summary=summary,
                started_at=now_utc,
                completed_at=now_utc,
            )
        )
    db.flush()
    return step
