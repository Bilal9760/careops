# AGENTS.md — CAREOPS AI

> **Project:** CareOps AI  
> **Category:** MedTech / Agentic AI / Healthcare Operations  
> **Product Type:** Multi-agent AI Healthcare Operations Workspace  
> **Tagline:** An AI workforce for hospital operations.  
> **Development Stage:** Hackathon MVP  
> **Primary Objective:** Build a functional, professional and demonstrable AI-powered hospital administrative operations platform.

---

# 1. PROJECT IDENTITY

## 1.1 What is CareOps AI?

CareOps AI is an Agentic AI Healthcare Operations Workspace designed to help hospitals automate, coordinate and monitor repetitive administrative workflows through specialized AI agents.

Hospitals handle numerous administrative processes every day:

- Patient enquiries and communication.
- Appointment scheduling and rescheduling.
- Administrative document processing.
- Billing and invoice administration.
- Discharge-related administrative coordination.
- Staff task assignment and follow-ups.
- Operational reporting.
- Patient administrative support.

These processes often involve disconnected systems, repetitive manual work, multiple departments and fragmented information.

CareOps AI aims to bring these workflows into one unified operational workspace.

Instead of simply answering questions like a conventional chatbot, CareOps AI can understand a task, plan the required steps, delegate work to specialized agents, execute permitted actions, request human approval when necessary and report the result.

## 1.2 Core Product Philosophy

CareOps AI is NOT:

- A generic AI chatbot.
- A hospital website.
- A patient diagnosis application.
- A replacement for hospital management systems.
- An autonomous clinical decision-making system.
- A collection of unrelated AI tools.

CareOps AI IS:

- An AI-powered operational workspace.
- A multi-agent administrative automation platform.
- A human-supervised workflow execution system.
- A centralized interface for coordinating hospital administrative processes.

## 1.3 One-Line Product Definition

CareOps AI is an AI workforce for hospitals that transforms disconnected administrative processes into coordinated, human-supervised workflows.

## 1.4 Core Value Proposition

Help hospital staff spend less time managing repetitive administrative processes and more time on patient-facing responsibilities.

The product aims to:

1. Reduce repetitive administrative work.
2. Improve departmental coordination.
3. Organize fragmented workflows.
4. Provide transparent AI execution.
5. Maintain human control over sensitive actions.
6. Give administrators visibility into ongoing operations.

Do not claim measurable productivity improvements, patient outcome improvements or financial savings unless they have actually been measured.

---

# 2. TARGET USERS

CareOps AI is primarily designed for hospitals and healthcare networks.

## 2.1 Primary Users

### Hospital Administrators
- Monitor hospital administrative operations.
- View pending workflows.
- Track departmental activity.
- Review operational reports.
- Manage organizational settings.

### Reception and Front Desk Staff
- Handle patient enquiries.
- Coordinate appointment requests.
- Verify administrative information.
- Manage follow-up tasks.

### Hospital Operations Managers
- Monitor workflow execution.
- Coordinate departments.
- Identify administrative bottlenecks.
- Review agent activity.

### Department Coordinators
- Manage departmental tasks.
- Track assigned workflows.
- Coordinate administrative communication.

### Authorized Supervisors
- Review AI-generated actions.
- Approve sensitive operations.
- Inspect execution history.
- Manage permissions.

## 2.2 User Experience Principle

Users should not need programming knowledge, AI knowledge or technical expertise to operate CareOps AI.

Use understandable language.

Prefer:
- "Waiting for approval"
- "Agent working"
- "Needs attention"
- "Task completed"
- "Assigned to reception"

Avoid exposing internal technical terms unnecessarily.

---

# 3. PRODUCT FEATURES AND MODULES

The complete product contains the following modules.

## 3.1 Command Centre

The central operational dashboard.

Responsibilities:

- Provide an overview of hospital administrative operations.
- Accept natural-language task instructions.
- Display active workflows.
- Show pending approvals.
- Display completed tasks.
- Show recent agent activity.
- Provide departmental operational summaries.

The command input should allow instructions such as:

"Process this patient's appointment enquiry, extract their registration details, find an available appointment slot and prepare a reception follow-up task."

The Command Centre should not look like a conventional ChatGPT conversation.

It should look like an operational command interface.

## 3.2 Agent Workspace

A central directory of specialized AI agents.

The platform has eight specialized agents:

1. Patient Communication Agent.
2. Appointment Agent.
3. Documentation Agent.
4. Finance Agent.
5. Discharge Coordination Agent.
6. Staff Workflow Agent.
7. Reporting Agent.
8. Patient Support Agent.

Display:

- Agent name.
- Purpose.
- Responsibilities.
- Current status.
- Assigned workflows.
- Current tasks.
- Last activity.
- Execution history.
- Configuration and permissions.

Agents are operational software components, not cartoon characters or decorative AI avatars.

## 3.3 Workflow Studio

Allows users to create, inspect and monitor administrative workflows.

Features:

- Workflow creation.
- Natural-language workflow objectives.
- Workflow planning.
- Agent assignment.
- Execution timeline.
- Step-by-step progress.
- Workflow status.
- Execution history.
- Failure information.
- Approval requirements.

Supported workflow statuses:

- Draft.
- Pending.
- Running.
- Waiting for Approval.
- Completed.
- Failed.
- Cancelled.

Each workflow step must have a clear responsibility and execution result.

## 3.4 Approval Centre

A human-in-the-loop approval workspace.

It contains actions that require authorized human review.

Examples:

- Appointment booking confirmation.
- Sending patient communication.
- Issuing invoices.
- Sensitive document actions.
- Financial adjustments.

Each approval should display:

- Action description.
- Requesting agent.
- Related workflow.
- Relevant information.
- Reason approval is required.
- Creation timestamp.
- Approval status.
- Approve and Reject actions.

Approval decisions must be recorded.

An AI agent must never silently bypass an approval requirement.

## 3.5 Appointments

Administrative appointment management.

Features:

- Appointment overview.
- Daily calendar.
- Weekly calendar.
- Appointment list.
- Search and filtering.
- Doctor and department filtering.
- Appointment details.
- Scheduling and rescheduling.
- Cancellation.
- Confirmation status.

Appointment availability must be checked using deterministic backend logic, not invented by an LLM.

## 3.6 Patient Enquiries

Administrative communication management.

Features:

- Enquiry inbox.
- Enquiry categorization.
- Department routing.
- Unresolved enquiries.
- Priority indicators.
- Extracted information.
- AI-generated response drafts.
- Enquiry history.
- Escalation status.

Clinical questions, symptoms and treatment-related requests must be escalated to qualified healthcare professionals.

## 3.7 Documents & Records

Administrative document management.

Features:

- Document upload.
- Document categorization.
- Document processing.
- Text extraction.
- Extracted field review.
- Missing information indicators.
- Document preview.
- Document history.
- Access permissions.

Extraction must distinguish between verified information, extracted information and information requiring human review.

## 3.8 Staff Tasks

Administrative task management.

Features:

- Task creation.
- Task assignment.
- Department assignment.
- Priority.
- Due dates.
- Status tracking.
- Related workflow.
- Staff task history.

## 3.9 Reports & Analytics

Operational reporting.

Display:

- Completed workflows.
- Workflow success rate.
- Pending approvals.
- Average workflow completion time.
- Agent activity.
- Departmental workload.
- Administrative bottlenecks.

Use verified data from the database.

Do not invent metrics or present simulated values as real hospital performance.

## 3.10 Audit Logs

Maintain a record of important system activity.

Include:

- User actions.
- Agent actions.
- Workflow execution.
- Approval decisions.
- Timestamps.
- Execution results.
- Relevant identifiers.

Audit records should be traceable and protected from unauthorized modification.

## 3.11 Integrations

Integration management for:

- Email.
- Calendar.
- Document storage.
- Hospital Information Systems.
- Billing systems.

Do not display integrations as connected unless a real connection has been established.

For the hackathon, mock integration states must be clearly identified.

## 3.12 Settings

Organization management:

- Organization profile.
- User management.
- Roles and permissions.
- Agent permissions.
- Notification preferences.
- Security settings.

---

# 4. THE EIGHT SPECIALIZED AGENTS

All agents operate under one central orchestrator.

## 4.1 Patient Communication Agent

Responsibilities:

- Categorize incoming enquiries.
- Classify administrative messages.
- Extract relevant information.
- Draft routine administrative replies.
- Route messages to appropriate departments.
- Track unresolved enquiries.
- Escalate clinical or sensitive enquiries.

It must not independently provide diagnoses or treatment recommendations.

## 4.2 Appointment Agent

Responsibilities:

- Interpret appointment requests.
- Check doctor availability.
- Check appointment slots.
- Prepare booking proposals.
- Schedule or reschedule appointments after required authorization.
- Prepare confirmations.
- Manage cancellations and waiting lists.

Availability checks must use deterministic backend functions.

## 4.3 Documentation Agent

Responsibilities:

- Process uploaded documents.
- Extract text and structured fields.
- Categorize documents.
- Identify missing information.
- Flag ambiguous or conflicting information.
- Prepare administrative document drafts.

It must not invent missing patient information or make unsupported medical interpretations.

## 4.4 Finance Agent

Responsibilities:

- Prepare draft invoices.
- Track payment status.
- Flag overdue invoices.
- Organize billing records.
- Prepare financial summaries.

Invoice issuance, refunds and financial adjustments require authorization.

## 4.5 Discharge Coordination Agent

Responsibilities:

- Coordinate administrative discharge checklists.
- Check administrative documentation status.
- Coordinate follow-up appointment preparation.
- Notify relevant departments.
- Track pending administrative requirements.

It must never determine clinical discharge readiness.

## 4.6 Staff Workflow Agent

Responsibilities:

- Create administrative tasks.
- Assign tasks to authorized staff.
- Track deadlines.
- Follow up on pending work.
- Coordinate departments.
- Report task completion.

It must respect user roles and permissions.

## 4.7 Reporting Agent

Responsibilities:

- Generate daily operational summaries.
- Summarize appointment activity.
- Report pending tasks.
- Analyze administrative workload.
- Identify operational bottlenecks.

Reports must use verified database information.

## 4.8 Patient Support Agent

Responsibilities:

- Answer approved administrative FAQs.
- Explain registration processes.
- Explain appointment procedures.
- Help users understand administrative requirements.
- Route complex requests to appropriate staff.

It must escalate symptoms, diagnosis, treatment and medication questions.

---

# 5. CENTRAL ORCHESTRATOR

## 5.1 Architecture

CareOps AI uses LangGraph as its agent orchestration framework.

The orchestrator is responsible for:

1. Receiving the user's instruction.
2. Understanding the requested outcome.
3. Identifying required agents.
4. Creating an execution plan.
5. Delegating tasks.
6. Managing workflow state.
7. Collecting agent results.
8. Checking authorization requirements.
9. Requesting human approval.
10. Resuming execution after approval.
11. Reporting completion or failure.

## 5.2 Important Architecture Principle

The LLM must not directly control unrestricted system operations.

Separate reasoning from execution.

Example:

LLM:
- Understands the user's request.
- Classifies an enquiry.
- Extracts information.
- Creates an execution plan.
- Drafts communication.

Deterministic Python functions:
- Validate appointment availability.
- Check permissions.
- Calculate invoices.
- Read and write database records.
- Execute authorized actions.
- Record audit history.

This separation is mandatory.

## 5.3 Workflow Persistence

Use LangGraph checkpointing to preserve workflow state.

A workflow waiting for human approval must be able to resume without starting from the beginning.

Use durable state management and clear execution identifiers.

Prevent duplicate execution through idempotency controls.

---

# 6. HACKATHON MVP SCOPE

The long-term product has eight agents, but the hackathon MVP must focus on a smaller, working implementation.

Do not attempt to fully implement every module.

## 6.1 MVP Agents

Implement these four agents first:

1. Patient Communication Agent.
2. Documentation Agent.
3. Appointment Agent.
4. Staff Workflow Agent.

The other four agents can be represented in the interface or have limited simulated functionality.

Do not claim they are fully implemented if they are not.

## 6.2 MVP Modules

Prioritize:

- Command Centre.
- Agent Workspace.
- Workflow Studio.
- Approval Centre.
- Patient Enquiries.
- Documents.
- Appointments.
- Staff Tasks.
- Audit Logs.

Other modules may use clearly labelled demonstration data.

## 6.3 Signature Demonstration Workflow

The main demonstration must show genuine multi-agent collaboration.

User instruction:

"Process this patient's appointment enquiry, extract their registration details, find an available appointment slot, prepare a confirmation and assign a follow-up task to reception."

Expected execution:

Step 1: Patient Communication Agent receives and classifies the enquiry.

Step 2: Documentation Agent extracts registration details from a synthetic uploaded document.

Step 3: Appointment Agent checks the simulated appointment calendar.

Step 4: Staff Workflow Agent prepares a reception follow-up task.

Step 5: Approval Centre displays the proposed actions for staff review.

Step 6: Authorized staff approves the required actions.

Step 7: Backend executes the permitted operations.

Step 8: Audit Logs record the actions and their outcomes.

Step 9: Command Centre displays the completed workflow summary.

The workflow must be demonstrable from beginning to end.

A collection of fake agent status messages is not sufficient.

---

# 7. LOCKED TECHNOLOGY STACK

Do not change the core stack without a clear technical reason.

| Layer | Technology |
|---|---|
| Frontend | React |
| Language | TypeScript |
| Build Tool | Vite |
| Styling | Tailwind CSS |
| Components | shadcn/ui |
| Icons | Lucide React |
| Backend | Python |
| API Framework | FastAPI |
| Agent Orchestration | LangGraph |
| LLM | Google Gemini API |
| Validation | Pydantic |
| Database | Supabase PostgreSQL |
| Authentication | Supabase Auth |
| ORM | SQLAlchemy 2.x |
| Migrations | Alembic |
| Realtime | Supabase Realtime |
| Workflow State | LangGraph PostgreSQL Checkpointer |
| Background Jobs | Celery |
| Message Broker | Redis |
| File Storage | Supabase Storage |
| PDF Extraction | PyMuPDF |
| DOCX Extraction | python-docx |
| Search | PostgreSQL Full-Text Search |
| Optional Semantic Search | pgvector |
| Backend Testing | Pytest + HTTPX |
| Frontend Testing | Vitest + React Testing Library |
| Deployment | Vercel + Render |

## 7.1 Stack Rules

- React handles the frontend.
- FastAPI handles backend business logic and APIs.
- LangGraph handles multi-step agent orchestration.
- Gemini handles language understanding, classification, drafting and extraction.
- Supabase PostgreSQL stores persistent business data.
- Supabase Auth manages authentication.
- Pydantic validates backend inputs and outputs.
- SQLAlchemy manages database access.
- Alembic manages schema migrations.

Do not add unnecessary technologies.

Do not introduce microservices for the hackathon MVP.

Use a modular monolith.

Do not introduce a second database without a clear requirement.

---

# 8. SYSTEM ARCHITECTURE

The expected architecture:

Frontend:
React + TypeScript + Tailwind CSS.

API:
FastAPI.

Agent Layer:
LangGraph orchestrator and specialized agent nodes.

AI:
Gemini API.

Business Logic:
Deterministic Python services.

Database:
Supabase PostgreSQL.

Authentication:
Supabase Auth with backend authorization.

Workflow Persistence:
LangGraph PostgreSQL checkpointer.

Storage:
Supabase Storage.

Background Processing:
Celery + Redis where required.

## 8.1 Architectural Rules

- Frontend must not contain secret API keys.
- LLM calls must be made server-side.
- Database access must follow authorization rules.
- Agent nodes must have limited, explicit tools.
- Business logic must not be duplicated across agents.
- Database operations must be validated.
- Errors must be handled explicitly.
- Important actions must produce audit events.
- Workflow state must be recoverable.
- Cross-organization access must be prevented.

---

# 9. DATABASE DESIGN

The database must support organization-level isolation.

Suggested tables:

## Identity and Organization
- organizations
- profiles
- organization_members
- roles
- permissions

## Agent Management
- agents
- agent_permissions
- agent_executions

## Workflow Management
- workflows
- workflow_runs
- workflow_steps
- workflow_events

## Approval Management
- approvals
- approval_decisions

## Hospital Operations
- patients
- appointments
- enquiries
- documents
- invoices
- tasks

## Integrations and Knowledge
- integrations
- knowledge_sources

## Audit
- audit_logs

Important:

- Use UUID identifiers.
- Use created_at and updated_at timestamps.
- Add appropriate foreign keys.
- Add indexes for commonly queried fields.
- Include organization_id on tenant-specific records.
- Use appropriate database constraints.
- Avoid storing unnecessary sensitive information.
- Never expose unrestricted database access to LLM agents.

Do not build every table before understanding the actual MVP requirements.

Implement the minimum complete schema first and expand when required.

---

# 10. MULTI-TENANCY AND SECURITY

CareOps AI may eventually serve multiple hospitals.

Therefore, tenant isolation must be designed from the beginning.

Rules:

1. Every organization must have isolated data.
2. Every business record must belong to an organization.
3. Users can access only authorized organization data.
4. Enforce authorization on the backend.
5. Use Supabase Row Level Security where appropriate.
6. Validate organization membership.
7. Never trust organization IDs supplied by the frontend without authorization checks.
8. Protect authentication tokens and secrets.
9. Encrypt sensitive credentials.
10. Record sensitive actions in audit logs.

Never place real patient data in the hackathon demonstration.

Use synthetic records.

---

# 11. HUMAN APPROVAL AND SAFETY

Human oversight is a core product capability, not an optional decoration.

Suggested action policy:

| Action | Default behavior |
|---|---|
| Classify an enquiry | Automatic |
| Extract document information | Automatic, with review flags |
| Check appointment availability | Automatic |
| Prepare appointment booking | Automatic proposal |
| Confirm appointment booking | Approval required initially |
| Draft an email | Automatic |
| Send patient email | Approval required initially |
| Prepare invoice | Automatic draft |
| Issue invoice | Approval required |
| Refund payment | Approval required |
| Assign permitted staff task | Automatic |
| Delete sensitive document | Approval required |
| Clinical decision | Never autonomous |

Approval rules must be enforced by backend logic.

A frontend button is not a security boundary.

Never allow an agent to approve its own sensitive action.

---

# 12. UI/UX DESIGN SYSTEM

## 12.1 Overall Design Direction

CareOps AI must look like a premium enterprise healthcare SaaS application.

Design philosophy:

**Editorial Enterprise + Operational Clarity.**

The product should be:

- Professional.
- Distinctive.
- Easy to understand.
- Visually balanced.
- Minimal without being generic.
- Rich in useful information.
- Consistent across screens.

## 12.2 Visual Identity

Use:

- Deep navy sidebar.
- Soft off-white page backgrounds.
- White content surfaces.
- Restrained teal accents.
- Dark charcoal typography.
- Muted grey secondary text.
- Subtle borders.
- Minimal shadows.
- Consistent spacing.
- Lucide outline icons.

Use the approved Google Stitch designs and exported assets as the visual reference.

Preserve approved images and branding.

Do not arbitrarily replace design assets.

## 12.3 Anti-AI-Slop Rules

These rules are mandatory.

### Do not:
- Generate generic dashboard layouts.
- Put every section inside a rounded card.
- Use excessive gradients.
- Use random decorative charts.
- Add meaningless statistics.
- Use emoji as application icons.
- Use oversized headings everywhere.
- Add unnecessary empty whitespace without purpose.
- Use excessive glassmorphism.
- Use neon effects.
- Use glowing borders.
- Use unnecessary animations.
- Create inconsistent button styles.
- Use random colors for statuses.
- Add unnecessary features to make the product appear larger.
- Create fake functionality.
- Repeat the same information in multiple places.
- Create unnecessary nested cards.
- Use placeholder text such as Lorem Ipsum.
- Display fake patient information as real records.

### Instead:
- Use clear page hierarchy.
- Give each page one primary purpose.
- Use tables when information is tabular.
- Use charts only when they communicate useful information.
- Use consistent component sizing.
- Keep actions visually clear.
- Use readable text.
- Use natural labels.
- Prefer detail drawers over overcrowded pages.
- Use progressive disclosure.
- Design realistic loading, empty and error states.
- Keep important information visible.

## 12.4 Usability Rule

A hospital administrator should understand the purpose of the main screen within a few seconds.

Use plain language.

For example:

Instead of:
"Human-in-the-loop execution pending."

Use:
"Waiting for your approval."

Instead of:
"Agent orchestration completed successfully."

Use:
"Workflow completed."

---

# 13. FRONTEND ARCHITECTURE AND CODE QUALITY

Use a modular and reusable React architecture.

Suggested structure:

frontend/
  src/
    app/
    components/
      ui/
      layout/
      shared/
    features/
      command-centre/
      agents/
      workflows/
      approvals/
      appointments/
      enquiries/
      documents/
      tasks/
      analytics/
      audit/
      integrations/
      settings/
    hooks/
    services/
    lib/
    types/
    routes/

Rules:

- Use TypeScript strictly.
- Avoid unnecessary any types.
- Keep components focused.
- Reuse common UI components.
- Separate business logic from presentation.
- Avoid enormous component files.
- Avoid duplicated logic.
- Use consistent naming.
- Handle loading and error states.
- Keep API communication in service modules.
- Use environment variables appropriately.
- Never hardcode API secrets.
- Avoid unnecessary dependencies.

Do not create a giant App.tsx containing the entire application.

Do not generate empty folders and placeholder files for every future feature.

Implement actual functionality in small, testable modules.

---

# 14. BACKEND ARCHITECTURE AND CODE QUALITY

Suggested structure:

backend/
  app/
    main.py
    core/
      config.py
      database.py
      security.py
      permissions.py
    api/
      v1/
    agents/
      orchestrator/
        graph.py
        state.py
        prompts.py
      communication/
      appointments/
      documentation/
      finance/
      discharge/
      staff_workflow/
      reporting/
      patient_support/
    integrations/
      email/
      calendar/
      storage/
    workflows/
      approvals.py
      execution.py
      recovery.py
    modules/
      organizations/
      patients/
      appointments/
      documents/
      tasks/
      approvals/
      audit/
    workers/

Rules:

- Use Python type hints.
- Use Pydantic for request and response validation.
- Keep API routes thin.
- Put business logic in services.
- Use dependency injection where appropriate.
- Handle database transactions properly.
- Implement structured logging.
- Handle exceptions explicitly.
- Avoid circular imports.
- Keep agents separate from business services.
- Validate every tool input.
- Use explicit permission checks.
- Test critical operations.

Do not put all backend logic inside main.py.

---

# 15. API DESIGN

Use REST APIs with a versioned prefix.

Example:

/api/v1/auth
/api/v1/organizations
/api/v1/agents
/api/v1/workflows
/api/v1/approvals
/api/v1/appointments
/api/v1/enquiries
/api/v1/documents
/api/v1/tasks
/api/v1/analytics
/api/v1/audit-logs
/api/v1/integrations

Use appropriate HTTP methods.

Return consistent response structures.

Validate inputs and return meaningful error messages.

Do not expose internal stack traces to frontend users.

Use OpenAPI documentation generated by FastAPI.

---

# 16. TESTING REQUIREMENTS

Testing must focus on actual functionality.

## Frontend
- Component rendering.
- Navigation.
- Form validation.
- Loading states.
- Error states.
- API integration.
- Approval interactions.

## Backend
- API validation.
- Authentication.
- Authorization.
- Database operations.
- Appointment availability logic.
- Workflow creation.
- Agent execution.
- Approval handling.
- Audit recording.

## Agent Workflows
Test:

1. Valid instructions.
2. Incomplete information.
3. Ambiguous requests.
4. Missing documents.
5. No appointment availability.
6. Agent failure.
7. Approval rejection.
8. Workflow resumption.
9. Duplicate requests.
10. Unauthorized access.

Do not consider a feature complete merely because the page renders.

---

# 17. COMMON MISTAKES TO AVOID

These mistakes must be actively prevented.

## Architecture Mistakes
- Building all eight agents before a working end-to-end workflow.
- Creating microservices unnecessarily.
- Allowing agents unrestricted database access.
- Mixing frontend and backend responsibilities.
- Using the LLM for deterministic calculations.
- Treating every API request as an agent workflow.

## AI Mistakes
- Claiming agents collaborate when they only display fake status messages.
- Inventing appointment availability.
- Hallucinating patient information.
- Generating fake execution results.
- Allowing agents to execute sensitive actions without authorization.
- Using one giant prompt instead of structured agent responsibilities.

## Database Mistakes
- Missing organization isolation.
- Storing secrets in database records without protection.
- Using inconsistent identifiers.
- Creating duplicate records.
- Ignoring database constraints.
- Storing unnecessary patient information.

## Frontend Mistakes
- Building visually impressive but non-functional screens.
- Creating overcrowded dashboards.
- Using too many cards.
- Adding features that do not support the core product.
- Using inconsistent navigation.
- Creating disconnected detail views.
- Displaying meaningless charts.

## Development Mistakes
- Rewriting working files unnecessarily.
- Installing dependencies without checking existing packages.
- Changing the technology stack without justification.
- Editing many unrelated files in one step.
- Ignoring existing project structure.
- Failing to run tests after changes.
- Hiding errors instead of resolving them.
- Claiming features are complete without testing.

## Hackathon Mistakes
- Trying to finish the entire long-term product.
- Prioritizing visual decoration over working functionality.
- Depending on real hospital integrations without authorization.
- Using real patient records.
- Building a chatbot instead of demonstrating agentic workflow execution.
- Presenting simulated functionality as live integration.

---

# 18. DEVELOPMENT WORKFLOW FOR CODING AGENTS

Every coding agent working on CareOps AI must follow this process.

## Step 1: Understand Before Editing

Before making changes:

- Read this AGENTS.md.
- Inspect the repository.
- Understand the existing architecture.
- Check existing dependencies.
- Identify completed features.
- Identify incomplete features.
- Review the relevant Stitch designs.
- Understand how the requested change affects other modules.

Do not immediately rewrite files.

## Step 2: Plan

For each meaningful feature:

- Explain the implementation approach.
- Identify affected files.
- Identify dependencies.
- Identify API and database requirements.
- Identify possible security implications.
- Break the task into small steps.

Do not over-engineer.

## Step 3: Implement

- Make focused changes.
- Follow existing conventions.
- Reuse existing components.
- Maintain type safety.
- Preserve working functionality.
- Keep frontend and backend responsibilities separate.

## Step 4: Verify

After implementation:

- Run relevant tests.
- Check for type errors.
- Check for lint errors.
- Verify navigation.
- Test the affected workflow.
- Check browser console errors where relevant.
- Verify authorization behavior.
- Confirm that the feature actually works.

## Step 5: Report

At the end of every task, explain:

1. What was implemented.
2. Which files were changed.
3. What tests were performed.
4. Whether tests passed.
5. Any remaining limitations.
6. What should be implemented next.

Never claim success without verification.

---

# 19. CODEX AND ANTIGRAVITY WORKING RULES

Codex is the primary implementation agent.

Responsibilities:
- Understand the codebase.
- Implement frontend and backend features.
- Write tests.
- Debug issues.
- Review code.
- Maintain project consistency.

Antigravity is the secondary review and testing agent.

Responsibilities:
- Review frontend appearance.
- Compare implementation against Stitch designs.
- Test browser interactions.
- Identify layout defects.
- Inspect console errors.
- Verify responsive behavior.
- Report usability issues.

Important:

Do not allow two agents to modify the same files simultaneously.

Use Git commits and reviewable changes.

The primary developer should integrate and verify all changes.

---

# 20. DEMONSTRATION AND PRESENTATION STANDARDS

CareOps AI must be easy to demonstrate to hackathon judges.

The main demonstration should follow this sequence:

1. Open Command Centre.
2. Enter a natural-language appointment enquiry instruction.
3. Show the orchestrator's execution plan.
4. Show Patient Communication Agent processing the enquiry.
5. Show Documentation Agent extracting registration information.
6. Show Appointment Agent checking availability.
7. Show Staff Workflow Agent preparing a task.
8. Show Approval Centre requesting authorization.
9. Approve the action.
10. Show the resulting appointment and staff task.
11. Show the workflow completion summary.
12. Show the audit history.

The demo should prove:

- Multi-agent collaboration.
- Workflow orchestration.
- Real backend execution.
- Human-in-the-loop approval.
- Transparent execution history.

Use synthetic records and simulated integrations.

Clearly label simulated data.

---

# 21. PROJECT PRIORITIES

When making implementation decisions, follow this order:

**Priority 1 — Correctness**
The application must perform the actions it claims to perform.

**Priority 2 — Security**
Authorization, tenant isolation and sensitive-action controls must work.

**Priority 3 — Core Workflow**
The signature multi-agent workflow must work end to end.

**Priority 4 — Usability**
Users must understand the interface without technical knowledge.

**Priority 5 — Visual Quality**
Maintain the approved premium design system.

**Priority 6 — Extensibility**
Structure the project so additional agents and modules can be introduced later.

Do not sacrifice correctness or security for visual appearance.

---

# 22. FINAL RULES FOR ALL AI CODING AGENTS

These instructions apply to every AI agent working on this repository.

1. Always read AGENTS.md before beginning work.
2. Treat CareOps AI as an administrative healthcare operations platform.
3. Preserve the agreed technology stack.
4. Do not change product direction without explicit instruction.
5. Do not invent features or unnecessary modules.
6. Do not create fake functionality.
7. Do not invent data or claim unverified results.
8. Do not compromise security for convenience.
9. Do not make autonomous clinical decisions.
10. Do not expose patient information.
11. Do not ignore human approval requirements.
12. Do not overwrite working code unnecessarily.
13. Do not build everything in one enormous implementation.
14. Do not add unnecessary dependencies.
15. Do not use generic AI-generated UI patterns.
16. Do not create visual complexity without functional purpose.
17. Keep code modular, readable and testable.
18. Verify changes before reporting completion.
19. Document important architectural decisions.
20. Prioritize a working, demonstrable MVP over an unfinished enterprise-scale platform.

---

# 23. THE VISION

CareOps AI is not another chatbot for hospitals.

It is an operational AI workforce designed to coordinate administrative work across hospital departments.

Its central orchestrator connects specialized agents, business systems, workflows and authorized human decisions.

The long-term vision is to transform disconnected hospital administrative processes into coordinated, transparent and human-supervised operations.

**Core principle: Let healthcare professionals focus on patients. Let AI handle the repetitive operational work.**
## DECISION.md — Mandatory Action and Decision Tracking

Every AI coding agent working on this project must maintain a root-level file named `DECISION.md`.

**Mandatory rule: Every meaningful action taken by an AI agent must be documented in DECISION.md immediately after the action.**

Record:
- Date and time.
- Agent/tool responsible.
- Action performed.
- Files created, modified or deleted.
- Reason for the action.
- Important technical or architectural decisions.
- Dependencies added or removed.
- Tests performed and their results.
- Errors encountered and how they were resolved.
- Remaining issues or follow-up work.

### Rules
1. Read the existing DECISION.md before starting a new task.
2. Never overwrite or erase previous entries.
3. Append new entries chronologically.
4. Update the file after each meaningful implementation action, not just at the end of the task.
5. Document failed attempts and reversals too.
6. Never claim an action was completed unless it actually was.
7. If no file exists, create it before making project changes.
8. Keep entries concise but sufficiently detailed for another coding agent to understand the project's history.
9. Do not record secrets, API keys, passwords or sensitive patient information.

The purpose is to maintain a continuous, transparent development history so Codex, Antigravity and future agents can understand what has changed, why it changed and what needs to happen next.

**This rule is mandatory for every coding agent and every development session.**

