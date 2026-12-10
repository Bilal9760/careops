from contextlib import contextmanager
from typing import Iterator

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.agents.nodes.appointment import appointment_node
from app.agents.nodes.approval_gate import approval_gate_node
from app.agents.nodes.communication import patient_communication_node
from app.agents.nodes.documentation import documentation_node
from app.agents.nodes.execute_approved import execute_approved_node
from app.agents.nodes.prepare_approvals import prepare_approvals_node
from app.agents.nodes.staff_workflow import staff_workflow_node
from app.agents.orchestrator.state import CareOpsGraphState
from app.core.config import get_settings
from app.core.errors import ExternalServiceUnavailableError

REQUIRED_CHECKPOINT_MIGRATION_VERSION = 9


def _route_after_prepare(state: CareOpsGraphState) -> str:
    if state.get("status") == "Failed" or state.get("error"):
        return "end"
    return "approval_gate"


def build_careops_graph(checkpointer: BaseCheckpointSaver | None = None):
    """Build and compile the CareOps central LangGraph state machine."""
    builder = StateGraph(CareOpsGraphState)

    builder.add_node("communication", patient_communication_node)
    builder.add_node("documentation", documentation_node)
    builder.add_node("appointment", appointment_node)
    builder.add_node("staff_workflow", staff_workflow_node)
    builder.add_node("prepare_approvals", prepare_approvals_node)
    builder.add_node("approval_gate", approval_gate_node)
    builder.add_node("execute_approved", execute_approved_node)

    builder.add_edge(START, "communication")
    builder.add_edge("communication", "documentation")
    builder.add_edge("documentation", "appointment")
    builder.add_edge("appointment", "staff_workflow")
    builder.add_edge("staff_workflow", "prepare_approvals")
    builder.add_conditional_edges(
        "prepare_approvals",
        _route_after_prepare,
        {"approval_gate": "approval_gate", "end": END},
    )
    builder.add_edge("approval_gate", "execute_approved")
    builder.add_edge("execute_approved", END)

    return builder.compile(checkpointer=checkpointer)


def _normalize_pg_conninfo(sqlalchemy_url: str) -> str:
    return sqlalchemy_url.replace("postgresql+psycopg://", "postgresql://", 1)


@contextmanager
def runtime_checkpointer() -> Iterator[BaseCheckpointSaver]:
    """Yield a runtime-role PostgresSaver; fail closed when checkpoint tables are unavailable.

    Checkpoint schema creation belongs to the privileged Alembic migration path. The web
    process must use only the least-privileged runtime DATABASE_URL and must never run
    PostgresSaver.setup(), which can create or alter database objects.
    """
    settings = get_settings()
    if settings.APP_ENV.strip().lower() == "test" or "CHANGE_ME" in settings.DATABASE_URL:
        yield MemorySaver()
        return

    conninfo = _normalize_pg_conninfo(settings.DATABASE_URL)
    pool: ConnectionPool | None = None
    try:
        pool = ConnectionPool(
            conninfo=conninfo,
            min_size=1,
            max_size=2,
            timeout=15.0,
            kwargs={"autocommit": True, "row_factory": dict_row},
        )
        pool.wait()
        # Readiness check only: migrations must have provisioned the checkpoint schema.
        with pool.connection() as connection:
            row = connection.execute(
                "SELECT max(v) AS version FROM checkpoint_migrations"
            ).fetchone()
            if not row or row["version"] is None or int(row["version"]) < REQUIRED_CHECKPOINT_MIGRATION_VERSION:
                raise RuntimeError("checkpoint schema migration version is incomplete")
    except Exception as exc:
        if pool is not None:
            pool.close()
        if settings.APP_ENV.strip().lower() == "production":
            raise ExternalServiceUnavailableError(
                "PostgreSQL workflow checkpointer is unavailable or not migrated in production."
            ) from exc
        # In unconfigured local environments without Postgres, fall back explicitly to in-memory saver
        # rather than crashing startup; live checkpoint durability remains unverified without Postgres.
        yield MemorySaver()
        return

    assert pool is not None
    try:
        yield PostgresSaver(pool)
    finally:
        pool.close()


def get_checkpointer_override() -> BaseCheckpointSaver | None:
    """Dependency hook allowing tests to inject a shared MemorySaver across run/resume requests."""
    return None
