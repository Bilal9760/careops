from typing import Literal

from pydantic import BaseModel, Field

from app.core.llm import GeminiClient

ORCHESTRATOR_PLANNER_PROMPT = """You are the Central Administrative Workflow Planner for CareOps AI at a hospital.
Rules:
1. You coordinate ONLY non-clinical administrative operations across four agents:
   - patient_communication (triage enquiry, clinical guardrail check, draft admin reply)
   - documentation (extract registration fields from uploaded document, flag missing/unverified info)
   - appointment (check deterministic clinician schedule availability, place provisional hold)
   - staff_workflow (prepare follow-up task for reception or department staff)
2. Never promise clinical diagnosis, clinical discharge, or direct database SQL execution.
3. Choose the target department conservatively from: Cardiology, Radiology, General Surgery, Outpatient Billing, Ward B, Reception."""


class OrchestratorPlanSchema(BaseModel):
    target_department: Literal[
        "Cardiology",
        "Radiology",
        "General Surgery",
        "Outpatient Billing",
        "Ward B",
        "Reception",
    ]
    requires_communication: bool = True
    requires_documentation: bool = True
    requires_appointment: bool = True
    requires_staff_task: bool = True
    visit_type: str = Field(default="Outpatient Consultation", max_length=120)
    task_team: Literal[
        "Reception",
        "Cardiology",
        "Radiology",
        "General Surgery",
        "Billing",
        "Ward B",
        "Executive Administration",
    ] = "Reception"
    task_title: str = Field(
        default="Follow up on patient appointment confirmation and intake verification",
        max_length=240,
    )
    rationale: str = Field(
        default="Coordinate administrative intake, slot matching, confirmation draft, and reception follow-up.",
        max_length=500,
    )


def _deterministic_plan(instruction: str) -> dict[str, object]:
    lower = instruction.lower()
    if "radiology" in lower or "mri" in lower or "ultrasound" in lower or "scan" in lower:
        dept = "Radiology"
    elif "surgery" in lower or "surgical" in lower:
        dept = "General Surgery"
    elif "billing" in lower or "invoice" in lower:
        dept = "Outpatient Billing"
    elif "ward" in lower or "discharge" in lower:
        dept = "Ward B"
    else:
        dept = "Cardiology"

    task_team = "Reception" if "reception" in lower else (
        "Billing" if dept == "Outpatient Billing" else ("Ward B" if dept == "Ward B" else "Reception")
    )
    return {
        "target_department": dept,
        "requires_communication": True,
        "requires_documentation": True,
        "requires_appointment": "appointment" in lower or "slot" in lower or "schedule" in lower or "follow-up" in lower,
        "requires_staff_task": True,
        "visit_type": "Echocardiogram Follow-Up" if "echo" in lower else "Outpatient Consultation",
        "task_team": task_team,
        "task_title": f"Reception follow-up for {dept} intake & appointment confirmation",
        "rationale": "Deterministic orchestrator plan (Gemini planner unconfigured or fallback).",
        "planner_source": "deterministic",
    }


def build_execution_plan(
    instruction: str,
    llm_client: GeminiClient | None = None,
) -> dict[str, object]:
    client = llm_client or GeminiClient()
    if not client.is_configured:
        return _deterministic_plan(instruction)

    try:
        parsed = client.generate_structured(
            system_instruction=ORCHESTRATOR_PLANNER_PROMPT,
            user_content=f"Operational instruction:\n{instruction[:2000]}",
            response_schema=OrchestratorPlanSchema,
        )
        data = parsed.model_dump()
        data["planner_source"] = "gemini"
        return data
    except Exception:
        return _deterministic_plan(instruction)
