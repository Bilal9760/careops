from langgraph.types import interrupt

from app.agents.orchestrator.state import CareOpsGraphState


def approval_gate_node(state: CareOpsGraphState) -> CareOpsGraphState:
    """Pure pause boundary: zero DB side effects so LangGraph node re-execution on resume is safe."""
    if state.get("human_decision") is not None:
        return {}

    decision_payload = interrupt(
        {
            "workflow_run_id": state["workflow_run_id"],
            "status": "Waiting for Approval",
            "approvals": state.get("approval_records", []),
        }
    )
    return {"human_decision": decision_payload}
