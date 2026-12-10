# DECISION.md — CareOps AI Development & Architectural Log

> Chronological ledger of meaningful actions, architectural decisions, file changes, test results, and remaining work. Never overwrite or erase existing entries; append new entries chronologically. Do not record secrets, API keys, passwords, or real patient data.

---

## [2026-12-10 01:12 IST] Baseline Inspection & Phase 0 Governance Setup

- **Agent:** Antigravity
- **Action Performed:** Inspected existing repository structure and initiated Phase 0 governance and environment configuration templates.
- **Files Inspected:**
  - `AGENTS.md`
  - `package.json`, `tsconfig.json`, `vite.config.ts`, `index.html`
  - `src/App.tsx`, `src/types/careops.ts`, `src/context/CareOpsContext.tsx`, `src/data/initialData.ts`
  - `src/pages/CommandCentrePage.tsx`, `StaffSignInPage.tsx`, `ApprovalCentrePage.tsx`, `WorkflowStudioPage.tsx`, `DocumentsPage.tsx`, `AppointmentsPage.tsx`, `PatientEnquiriesPage.tsx`, `IntegrationsPage.tsx`
- **Files Created / Modified:**
  - `[NEW] DECISION.md`
  - `[MODIFY] .env.example`
  - `[NEW] backend/.env.example`
- **Reason & Decisions:**
  - Existing React 19 + TypeScript + Vite + Tailwind CSS v4 frontend resides at the repository root (`src/`) using `localStorage` mocks (`CareOpsContext.tsx`) and static SSO passcode (`StaffSignInPage.tsx`). Decision: preserve the root `src/` directory and existing visual design while building the Python modular monolith under `backend/`.
  - Removed `GEMINI_API_KEY` from the root frontend `.env.example` so Gemini API keys remain strictly server-side in `backend/.env`.
  - Documented separation between runtime least-privilege DB credentials (`DATABASE_URL` for `careops_app`, `NOBYPASSRLS`) and migration credentials (`MIGRATION_DATABASE_URL`).
- **Tests Performed:** None yet (Phase 0 configuration only).
- **Remaining Work:** Execute Phase 1 (backend scaffold, Supabase JWT/JWKS auth + RBAC, SQLAlchemy 2.x models, Alembic initial schema + RLS + `appointments` `btree_gist` exclusion constraint + append-only `audit_logs`, synthetic seed script, and Phase 1 tests).

---

## [2026-12-10 01:28 IST] Phase 1 — Backend Core, Supabase Auth/RBAC, Schema, RLS Migration & Tests

- **Agent:** Antigravity
- **Action Performed:** Scaffolded FastAPI backend modular monolith, implemented Supabase JWKS/JWT authentication and RBAC, created SQLAlchemy 2.x models and Alembic initial schema migration (`001_initial_schema_rls`), implemented synthetic Northstar Medical Centre seed script, and added Phase 1 unit & PostgreSQL RLS/constraint tests.
- **Files Created / Modified:**
  - `[NEW] backend/.gitignore`, `backend/pyproject.toml`, `backend/requirements.txt`, `backend/alembic.ini`, `backend/alembic/env.py`
  - `[NEW] backend/alembic/versions/001_initial_schema_rls.py`
  - `[NEW] backend/app/__init__.py`, `backend/app/main.py`
  - `[NEW] backend/app/core/__init__.py`, `config.py`, `database.py`, `permissions.py`, `security.py`
  - `[NEW] backend/app/models/__init__.py`, `base.py`, `identity.py`, `agents.py`, `workflows.py`, `approvals.py`, `operations.py`, `governance.py`
  - `[NEW] backend/app/db/__init__.py`, `seed.py`
  - `[NEW] backend/tests/__init__.py`, `conftest.py`, `test_auth_and_tenancy.py`, `test_models_and_migrations.py`, `test_rls_and_audit_immutability.py`
- **Reason & Decisions:**
  - **Transaction-scoped RLS (`database.py`)**: Bound `app.current_org_id` and `app.current_user_id` via PostgreSQL `set_config(..., is_local=true)` (`SET LOCAL` semantics) so tenant context is strictly transaction-scoped and automatically cleared upon commit/rollback before connection reuse. `get_db()` guarantees rollback on exceptions or uncommitted transactions before closing.
  - **Least-privilege DB role & non-recursive RLS (`001_initial_schema_rls.py`)**: Created `careops_app` (`NOBYPASSRLS`) and enabled `FORCE ROW LEVEL SECURITY` with explicit `SELECT`, `INSERT`, `UPDATE`, and `DELETE` policies across tenant and identity tables. Designed `organization_members` and `profiles` policies to avoid circular RLS recursion.
  - **Appointment concurrency (`001_initial_schema_rls.py`)**: Enabled `btree_gist` and added `excl_appointments_no_overlap` (`EXCLUDE USING gist`) over `(organization_id, clinician_id, tstzrange(start_at, end_at, '[)'))` restricted to `status IN ('Provisional AI Match', 'Confirmed', 'Checked In')` so cancelled and expired provisional holds never block availability.
  - **Append-only audit logs (`001_initial_schema_rls.py`)**: Revoked `UPDATE, DELETE, TRUNCATE` on `audit_logs` from `careops_app`, denied `UPDATE`/`DELETE` via RLS policies, and added trigger `trg_prevent_audit_log_mutation`.
  - **Supabase JWT verification (`security.py`)**: Implemented `PyJWKClient` verification against `${SUPABASE_URL}/auth/v1/.well-known/jwks.json` (`ES256`/`RS256`) plus optional explicit `HS256` fallback; rejected `alg=none`, invalid `iss`/`aud`, expired tokens, missing memberships, and unauthorized `X-Organization-Id` overrides.
- **Dependencies Added:** Installed into `backend/.venv`: `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `sqlalchemy`, `alembic`, `psycopg[binary,pool]`, `PyJWT`, `cryptography`, `pytest`, `httpx`.
- **Errors Encountered & Resolved:**
  - Initial `pip install` warned `pyjwt 2.15.1 does not provide the extra 'cryptography'`; resolved by adding `cryptography>=43.0.0` explicitly to `backend/pyproject.toml` and `backend/requirements.txt`.
  - Alembic emitted a deprecation warning for `version_path_separator = os` in `alembic.ini`; updated to `path_separator = os`.
  - Local PostgreSQL is not running on port 5432 and Docker daemon socket access is restricted inside the sandbox.
- **Tests Performed & Results (`backend\.venv\Scripts\python.exe -m pytest backend\tests -v`):**
  - `5 passed` (`test_jwt_verifier_rejects_invalid_tokens`, `test_auth_me_enforces_org_membership_and_rbac`, `test_hs256_jwt_fallback_and_multi_org_header`, `test_all_tenant_models_have_organization_id_and_utc_timestamps`, `test_alembic_migration_contains_rls_exclusion_and_audit_immutability`).
  - `3 skipped` (`test_rls_and_audit_immutability.py` tests skipped because `TEST_MIGRATION_DATABASE_URL` is not configured / PostgreSQL is not running in this environment).
- **Remaining Work:** User review of Phase 1 completion report, running Alembic migrations + live PostgreSQL RLS/exclusion tests against Supabase/local PostgreSQL, and approval before proceeding to Phase 2.

---

## [2026-12-10 02:02 IST] Phase 2 — Deterministic Services, Untrusted Document Pipeline & Service Tests

- **Agent:** Antigravity
- **Action Performed:** Checked environment for live PostgreSQL/Supabase (none configured; Phase 1 live DB verification remains unverified), implemented Phase 2 core helpers, Pydantic v2 schemas, deterministic hospital services (Appointments, Patient Enquiries, Documents, Staff Tasks, Approvals, Audit), additive Alembic migration `002_add_approval_proposer`, and comprehensive mocked/in-memory unit tests.
- **Files Created / Modified:**
  - `[MODIFY] backend/pyproject.toml`, `backend/requirements.txt` (added `google-genai`, `pymupdf`, `python-docx`, `python-multipart`)
  - `[MODIFY] backend/app/core/config.py`, `backend/app/main.py`
  - `[NEW] backend/app/core/errors.py`, `idempotency.py`, `llm.py`, `storage.py`
  - `[MODIFY] backend/app/models/approvals.py` (added nullable `proposed_by_user_id` FK)
  - `[NEW] backend/alembic/versions/002_add_approval_proposer.py`
  - `[NEW] backend/app/schemas/__init__.py`, `appointments.py`, `enquiries.py`, `documents.py`, `tasks.py`, `approvals.py`
  - `[NEW] backend/app/modules/__init__.py` and `__init__.py` + `service.py` under `audit/`, `approvals/`, `appointments/`, `enquiries/`, `documents/`, `tasks/`, plus `backend/app/modules/documents/extractor.py`
  - `[MODIFY] backend/tests/conftest.py`, `backend/tests/test_models_and_migrations.py`
  - `[NEW] backend/tests/test_appointments_service.py`, `test_clinical_safety.py`, `test_document_processing.py`, `test_tasks_and_approvals.py`
- **Reason & Decisions:**
  - **Appointment concurrency & UTC/local handling (`appointments/service.py`)**: All timestamps stored in UTC with local timezone display formatting via `zoneinfo.ZoneInfo`; 15-minute `Provisional AI Match` expiry; `SELECT ... FOR UPDATE` clinician/appointment locking; stale hold auto-expiration; final availability recheck before confirmation; graceful `IntegrityError` handling; policy check blocking direct bookings when `require_approval_bookings` is enabled unless backed by a revalidated `Approved` proposal.
  - **Two-layer fail-closed clinical safety (`enquiries/service.py`)**: Layer 1 deterministic checks cover English, informal, misspelled, multilingual (Spanish/French/German/transliterated), medication/dosage, and indirect clinical queries; Layer 2 uses structured Gemini screening when configured. Any hit, ambiguity, confidence `< 0.85`, or classifier error escalates conservatively and blocks outbound replies (`ConflictError`).
  - **Untrusted document pipeline (`documents/extractor.py`, `service.py`)**: Enforces 10 MB limit, extension/MIME allowlist, and binary magic-byte checks (`%PDF-`, ZIP containing `word/document.xml`); uploads originals immutably to private Supabase Storage; extracts text via `pymupdf` and `python-docx`; flags encrypted, corrupted, scanned (`< 30` chars), and empty files as `Needs Review` without calling Gemini; wraps extracted text in `<untrusted_document_text>` fences; keeps `extracted_fields`, `review_required_fields`, and `verified_fields` strictly separated; requires human `verify_document` to mark fields verified.
  - **Explicit task transitions & approval integrity (`tasks/service.py`, `approvals/service.py`)**: Enforced `Pending -> In Progress -> Completed/Cancelled` transition validation; canonical SHA-256 `action_hash` verification; anti-self-approval (`proposed_by_user_id != ctx.user_id` and `actor_type == "staff_member"`); `revalidate_approved_action` payload recheck; and `IdempotencyRecord` checks across state-changing operations.
- **Dependencies Added:** Installed into `backend/.venv`: `google-genai`, `pymupdf`, `python-docx`, `python-multipart` (and transitive packages).
- **Errors Encountered & Resolved:**
  - Initial `test_appointments_service.py` run failed (`TypeError: to_appointment_out() got an unexpected keyword argument 'timezone_name'`); fixed parameter name in `appointments/service.py`.
  - Replaced deprecated `fitz` import with `pymupdf` and `HTTP_422_UNPROCESSABLE_ENTITY` with `HTTP_422_UNPROCESSABLE_CONTENT` to eliminate deprecation warnings.
- **Tests Performed & Results (`backend\.venv\Scripts\python.exe -m pytest backend\tests -v`):**
  - `24 passed` (running against in-memory SQLite + mocked `FakeStorageBackend` / mocked Gemini / RSA key fixtures for unit & service behavior).
  - `3 skipped` (`test_rls_and_audit_immutability.py` skipped because no live PostgreSQL/Supabase instance is configured in this environment).
- **Remaining Work:** User review of Phase 2 report; configure live PostgreSQL/Supabase (`backend/.env` + `TEST_MIGRATION_DATABASE_URL`) to verify live migrations, RLS, `btree_gist` exclusion, and `audit_logs` immutability; await explicit approval before Phase 3 (LangGraph orchestrator & 4 MVP agents).

---

## [2026-12-10 02:15 IST] Phase 3 — LangGraph Orchestrator, 4 MVP Agents & Approval Resume

- **Agent:** Antigravity
- **Action Performed:** Implemented the central LangGraph orchestrator (`StateGraph` + `PostgresSaver` / `MemorySaver` fallback), all four MVP specialized agents (Patient Communication, Documentation, Appointment, Staff Workflow), `prepare_approvals`, pure-pause `approval_gate`, and `execute_approved` resume execution, testing each agent and the full orchestrator step-by-step.
- **Files Created / Modified:**
  - `[MODIFY] backend/pyproject.toml`, `backend/requirements.txt` (added `langgraph`, `langgraph-checkpoint-postgres`)
  - `[MODIFY] backend/app/core/database.py` (added PostgreSQL dialect check around `set_config` so SQLite unit tests run cleanly while PostgreSQL always enforces `SET LOCAL` RLS)
  - `[MODIFY] backend/app/modules/enquiries/service.py` (added `expected_approval_action_type` parameter to `send_enquiry_reply` while keeping `"send_patient_reply"` strict default for direct endpoints)
  - `[NEW] backend/app/agents/__init__.py`, `backend/app/agents/orchestrator/__init__.py`, `state.py`, `prompts.py`, `graph.py`
  - `[NEW] backend/app/agents/nodes/__init__.py`, `common.py`, `communication.py`, `documentation.py`, `appointment.py`, `staff_workflow.py`, `prepare_approvals.py`, `approval_gate.py`, `execute_approved.py`
  - `[NEW] backend/app/modules/workflows/__init__.py`, `service.py`
  - `[NEW] backend/tests/test_agent_communication.py`, `test_agent_documentation.py`, `test_agent_appointment.py`, `test_agent_staff_workflow.py`, `test_langgraph_orchestrator.py`
- **Reason & Decisions:**
  - Separated `prepare_approvals` (idempotent `Approval` persistence) from `approval_gate` (pure `interrupt(...)` boundary with zero DB writes) so LangGraph node re-execution during `Command(resume=...)` cannot duplicate approval proposals.
  - Enforced step-level idempotency (`WorkflowStep` unique `(workflow_run_id, step_key)` + `wf:{run_id}:*` idempotency keys for provisional holds, confirmations, tasks, and reply dispatch).
  - Guaranteed failed execution (such as expired/conflicted provisional slot on resume) transitions `WorkflowRun.status` to `Failed` and never `Completed`.
- **Dependencies Added:** Installed into `backend/.venv`: `langgraph`, `langgraph-checkpoint-postgres`.
- **Tests Performed & Results:**
  - `test_agent_communication.py`: `2 passed` (admin, clinical, ambiguous, Gemini failure fail-closed).
  - `test_agent_documentation.py`: `1 passed` (valid PDF/DOCX, missing doc, scanned PDF, prompt-injection never auto-verified).
  - `test_agent_appointment.py`: `2 passed` (available slot, no availability, conflicting booking, expired hold, duplicate prevention).
  - `test_agent_staff_workflow.py`: `1 passed` (valid task, invalid cross-org assignee, unauthorized role, duplicate prevention).
  - `test_langgraph_orchestrator.py`: `3 passed` (full signature workflow pause/restart-resume/completion, rejection freeing provisional hold, expired hold failing without marking Completed).
  - Note: Orchestrator tests used `MemorySaver` + in-memory SQLite + mocked Gemini/Storage; live `PostgresSaver` durability remains unverified without a live PostgreSQL instance.
- **Remaining Work:** Phase 4 FastAPI REST API v1 routers and HTTPX integration tests.

---

## [2026-12-10 02:26 IST] Phase 4 — FastAPI REST API v1 Routers & End-to-End HTTPX Verification

- **Agent:** Antigravity
- **Action Performed:** Implemented and mounted all `/api/v1` REST routers, added safe unhandled exception handler and dependency hooks (`get_storage_backend`, `get_gemini_client`, `get_checkpointer_override`), and executed full end-to-end HTTPX + backend test suite.
- **Files Created / Modified:**
  - `[NEW] backend/app/api/__init__.py`, `backend/app/api/v1/__init__.py`, `router.py`, `agents.py`, `workflows.py`, `approvals.py`, `appointments.py`, `enquiries.py`, `documents.py`, `tasks.py`, `analytics.py`, `audit_logs.py`, `integrations.py`, `settings.py`
  - `[MODIFY] backend/app/main.py` (mounted `v1_router`, added unhandled 500 handler, added readiness flags to `/api/v1/health`)
  - `[MODIFY] backend/app/core/llm.py`, `storage.py`, `database.py`, `backend/app/agents/orchestrator/graph.py`
  - `[MODIFY] backend/tests/conftest.py` (`check_same_thread=False`, `StaticPool` for FastAPI TestClient threadpool)
  - `[NEW] backend/tests/test_api_v1_endpoints.py`
- **Reason & Decisions:**
  - Kept all REST route handlers thin, delegating all business logic, approval checks, idempotency, and audit logging to Phase 2/3 domain services and the LangGraph orchestrator.
  - Added FastAPI dependency injection hooks for storage, Gemini client, and checkpointer so production uses Supabase Storage / Gemini / `PostgresSaver` while HTTPX tests run deterministically with `FakeStorageBackend`, `MockOrchestratorLLM`, and `MemorySaver`.
  - Fixed `_is_postgres` in `database.py` to treat test stub `FakeSession` (without `get_bind`) as accepting `set_config` calls while skipping `set_config` on SQLite engines.
- **Errors Encountered & Resolved:**
  - Initial `test_api_v1_endpoints.py` hit `sqlite3.ProgrammingError` across AnyIO worker threads; resolved by configuring `check_same_thread=False` and `StaticPool` on the in-memory SQLite fixture in `tests/conftest.py`.
  - Full-suite run caught `AttributeError: 'FakeSession' object has no attribute 'get_bind'`; fixed in `database.py` and re-ran full suite cleanly.
- **Tests Performed & Results (`backend\.venv\Scripts\python.exe -m pytest backend\tests -v`):**
  - `35 passed` (including `test_api_v1_endpoints.py`: 2 passed covering full REST signature workflow run/approve/resume, agent preview-only protection, simulated integrations, settings, document upload & verification, clinical 409 reply block, explicit task status updates, direct booking 403 approval enforcement, idempotency 409 mismatch, and pagination).
  - `3 skipped` (`test_rls_and_audit_immutability.py` skipped because no live PostgreSQL/Supabase instance is configured).
- **Remaining Work:** User review of Phase 3 & 4 report, live PostgreSQL/Supabase/Gemini verification once credentials are supplied, and explicit user approval before Phase 5 (connecting existing root `src/` React frontend).

---

## [2026-12-10 02:35 IST] Phase 5 — Frontend Integration with FastAPI v1 & Supabase Auth

- **Agent:** Antigravity
- **Action Performed:** Preserved existing root `src/` design and navigation, removed `localStorage` mocks and hardcoded SSO passcode, implemented Supabase Auth + centralized JWT-authenticated API client, connected all 12 workspace modules to FastAPI `/api/v1`, added Vitest + React Testing Library tests across every module, and verified `tsc --noEmit`, `vitest run`, `vite build`, and backend `pytest`.
- **Files Created / Modified / Deleted:**
  - `[MODIFY] package.json`, `tsconfig.json` (added `@supabase/supabase-js`, `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `jsdom`, aligned `esbuild`, removed unused `@google/genai`, added `"test": "vitest run"`)
  - `[NEW] vitest.config.ts`, `src/lib/supabase.ts`, `src/services/api.ts`
  - `[MODIFY] src/types/careops.ts`, `src/context/CareOpsContext.tsx`, `src/components/WorkspaceLayout.tsx`
  - `[MODIFY] src/pages/LandingPage.tsx`, `StaffSignInPage.tsx`, `CommandCentrePage.tsx`, `WorkflowStudioPage.tsx`, `ApprovalCentrePage.tsx`, `DocumentsPage.tsx`, `AppointmentsPage.tsx`, `PatientEnquiriesPage.tsx`, `StaffTasksPage.tsx`, `AgentWorkspacePage.tsx`, `AuditLogsPage.tsx`, `ReportsAnalyticsPage.tsx`, `IntegrationsPage.tsx`, `SettingsPage.tsx`
  - `[DELETE] src/data/initialData.ts`
  - `[NEW] src/__tests__/setup.ts`, `authAndApiClient.test.ts`, `staffSignIn.test.tsx`, `commandWorkflowAndApproval.test.tsx`, `clinicalModulesAndGovernance.test.tsx`
- **Reason & Decisions:**
  - Removed all `localStorage` mock state and hardcoded passcodes (`NMC-2026-SSO`); authentication now uses Supabase Auth email/password sessions with `onAuthStateChange`, automatic token refresh, and 401 session-expiry handling.
  - Replaced task completion toggles with explicit status dropdown transitions (`Pending`, `In Progress`, `Completed`, `Cancelled`).
  - Separated unverified extracted document proposals from staff-verified fields in `DocumentsPage`, and labeled simulated connectors honestly as `Simulated (Demo)` alongside real backend readiness flags (`geminiConfigured`, `supabaseStorageConfigured`) in `IntegrationsPage`.
- **Dependencies Added / Removed:**
  - Added `@supabase/supabase-js`, `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `jsdom`; removed `@google/genai` from frontend `package.json`; aligned `esbuild` to `^0.28.0`.
- **Errors Encountered & Resolved:**
  - `npm install` hit `EPERM` on global `AppData\Local\npm-cache`; resolved by passing `--cache` inside the conversation scratch directory.
  - `esbuild` peer dependency conflict with `vite@8.4.2`; resolved by updating `esbuild` to `^0.28.0`.
  - `tsc --noEmit` flagged unused `src/data/initialData.ts` and `vitest.config.ts` Vite 6/8 plugin type mismatch; removed `initialData.ts` and excluded `vitest.config.ts` from `tsconfig.json`.
  - Vitest caught a real bug in `DocumentsPage.tsx` where `extractVal(verifiedFields, key) ?? extractVal(extractedFields, key)` failed to fall back on `""` empty string; fixed using `||`.
- **Tests Performed & Results:**
  - `npm run lint` (`tsc --noEmit`): passed (`0` errors).
  - `npm test` (`vitest run`): `4` test files passed, `15 passed` (`authAndApiClient`, `staffSignIn`, `commandWorkflowAndApproval`, `clinicalModulesAndGovernance` — using mocked `CareOpsContext` / `fetch`).
  - `npm run build` (`vite build`): passed (`dist/` built in `2.01s`).
  - `backend\.venv\Scripts\python.exe -m pytest backend\tests -v`: `35 passed, 3 skipped` (`4.38s`; 3 live PostgreSQL tests skipped because no PostgreSQL/Supabase DB is configured).
- **Remaining Work:** Configure `.env.local` and `backend/.env` with real Supabase & Gemini credentials to run live Alembic migrations, seed synthetic data, execute the 3 skipped PostgreSQL RLS/exclusion tests, and verify the live browser-based end-to-end signature workflow.

---

## [2026-12-10 01:55 IST] Markdown Ignore Rule

- **Agent:** Copilot AI using Copilot SDK in VS Code
- **Action Performed:** Added a repository-wide Markdown ignore pattern to `.gitignore`.
- **Files Created / Modified / Deleted:**
  - `[MODIFY] .gitignore`
  - `[MODIFY] DECISION.md`
- **Reason & Decisions:**
  - Added `*.md` to ignore Markdown files that are not intended for version control.
  - Added explicit exceptions for `DECISION.md`, `AGENTS.md`, and the existing lowercase `agents.md` so mandatory project governance documentation remains trackable.
- **Dependencies Added / Removed:** None.
- **Tests Performed & Results:**
  - Inspected `.gitignore` and confirmed the new Markdown rules were applied.
- **Errors Encountered & Resolved:** None.
- **Remaining Work:** None for this requested `.gitignore` change.

---

## [2026-12-10 02:05 IST] Environment Audit & Template Synchronization

- **Agent:** Antigravity
- **Action Performed:** Audited all frontend and backend environment variable references against `.env.example`, `backend/.env.example`, `backend/app/core/config.py`, `.gitignore`, and `backend/.gitignore`.
- **Files Modified:**
  - `[MODIFY] backend/.env.example` (added `ORGANIZATION_TIMEZONE`, `PROVISIONAL_HOLD_MINUTES`, `MAX_DOCUMENT_BYTES`, `SUPABASE_JWKS_CACHE_TTL_SECONDS`, `APP_NAME`, and commented `TEST_MIGRATION_DATABASE_URL` / `TEST_DATABASE_URL` to match `config.py` and `tests/conftest.py`).
- **Findings:**
  - Frontend `.env.example` contains only public `VITE_*` variables (`VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`) and no server secrets exist in `src/`.
  - `.gitignore` (`.env*`, `!.env.example`) and `backend/.gitignore` (`.env`) ignore `.env.local` and `backend/.env`.

---

## [2026-12-10 02:27 IST] Supabase New Key Format (`sb_publishable_`, `sb_secret_`, `SUPABASE_JWKS_URL`) Mapping

- **Agent:** Antigravity
- **Action Performed:** Updated backend settings, Storage client headers, frontend Supabase client, and `.env.example` templates to support Supabase's new `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, and `SUPABASE_JWKS_URL` format while preserving asymmetric JWKS verification and backward-compatible fallbacks.
- **Files Modified:**
  - `[MODIFY] backend/app/core/config.py`, `backend/app/core/storage.py`
  - `[MODIFY] src/lib/supabase.ts`, `src/pages/StaffSignInPage.tsx`, `src/pages/IntegrationsPage.tsx`
  - `[MODIFY] .env.example`, `backend/.env.example`
  - `[MODIFY] backend/tests/test_auth_and_tenancy.py`
- **Reason & Decisions:**
  - Mapped `VITE_SUPABASE_PUBLISHABLE_KEY` (with `VITE_SUPABASE_ANON_KEY` fallback) on the frontend; kept `SUPABASE_SECRET_KEY` strictly server-side in `backend/.env`.
  - Added `SUPABASE_JWKS_URL` support in `Settings.supabase_jwks_url` (deriving from `SUPABASE_URL` when omitted) for `ES256`/`RS256` JWKS verification via `PyJWKClient`.
  - Updated `SupabaseStorageClient` headers so `sb_secret_` keys authenticate via `apikey` without sending a non-JWT `Authorization: Bearer` header.

---

## [2026-12-10 02:53 IST] Phase 6 — Live Configuration Audit (Read-Only)

- **Agent:** Antigravity
- **Action Performed:** Audited `.env.example`, `backend/.env.example`, `backend/.env`, root `.env.local` (missing), `.gitignore`, `backend/.gitignore`, frontend/build secret hygiene, and performed read-only live checks against Supabase Auth/JWKS, Supabase Storage, PostgreSQL config, and Google Gemini API (zero database mutations performed).
- **Files Created / Modified:** None in repo source (temporary read-only check scripts kept strictly in conversation scratch directory).
- **Audit Results:**
  - **Passed:**
    - `.gitignore` and `backend/.gitignore` properly ignore `.env.local` and `backend/.env`.
    - Zero secret values exist in `src/` or `dist/`.
    - `SUPABASE_JWKS_URL` returned `200 OK` and `PyJWKClient` loaded `ES256` key (`kid=0750b301-557a-4653-a68e-7f5574f05bea`).
    - Supabase Auth `/auth/v1/settings` returned `200 OK` (`email` auth enabled).
    - `SUPABASE_SECRET_KEY` authenticated against Supabase Storage `/storage/v1/bucket` (`200 OK`).
    - `GEMINI_API_KEY` authenticated and succeeded (`OK`) on a minimal call to `gemini-3.5-flash-lite`.
  - **Failed / Missing Configuration:**
    - Root `.env.local` does not exist (`VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY` are missing at root; `VITE_API_BASE_URL` and `SUPABASE_PUBLISHABLE_KEY` were placed in `backend/.env` instead).
    - `DATABASE_URL` and `MIGRATION_DATABASE_URL` are missing from `backend/.env`, so PostgreSQL connectivity and role/RLS checks could not run.
    - `SUPABASE_STORAGE_BUCKET` (`careops-documents`) does not exist yet in the Supabase project (`GET /storage/v1/bucket/careops-documents` returned `400`; `bucket` list returned `[]`).
    - `GEMINI_MODEL="gemini-2.5-flash"` in `backend/.env` returned `404 NOT_FOUND` ("This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite").
    - `CORS_ORIGINS` is not explicitly set in `backend/.env` (relying on default `http://localhost:3000`).
- **Remaining Work:** User to create `.env.local`, add `DATABASE_URL` / `MIGRATION_DATABASE_URL` / `CORS_ORIGINS` / `SUPABASE_STORAGE_BUCKET` and switch `GEMINI_MODEL="gemini-3.5-flash-lite"` in `backend/.env`, create the private `careops-documents` bucket in Supabase Storage, and authorize re-running DB check + Alembic migrations.

---

## [2026-12-10 03:00 IST] Environment Remediation & Fresh Read-Only Configuration Audit

- **Agent:** Antigravity
- **Action Performed:** Moved frontend-only variables (`VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`) into root `.env.local`, removed `VITE_API_BASE_URL` and `SUPABASE_PUBLISHABLE_KEY` from `backend/.env`, switched `GEMINI_MODEL` to `gemini-3.5-flash-lite` across `backend/.env`, `backend/.env.example`, and `backend/app/core/config.py`, fixed `pydantic-settings` `NoDecode` parsing on `CORS_ORIGINS` (`List[str]`), verified Git-ignore rules, and re-ran a fresh read-only configuration audit and backend test suite (no migrations or database writes performed).
- **Files Created / Modified:**
  - `[CREATE] .env.local` (gitignored, frontend-only `VITE_*` variables)
  - `[MODIFY] backend/.env` (gitignored, removed frontend variables, set `GEMINI_MODEL="gemini-3.5-flash-lite"`, `CORS_ORIGINS="http://localhost:3000"`, `SUPABASE_STORAGE_BUCKET="careops-documents"`, `APP_ENV="development"`, `SUPABASE_JWKS_URL`)
  - `[MODIFY] backend/.env.example` (updated `GEMINI_MODEL="gemini-3.5-flash-lite"`)
  - `[MODIFY] backend/app/core/config.py` (default `GEMINI_MODEL="gemini-3.5-flash-lite"`, added `NoDecode` + JSON/comma parsing on `CORS_ORIGINS`)
- **Fresh Audit Results (`PASS` / `FAIL` / `NOT TESTED`):**
  - Root `.env.local` creation & key alignment vs `.env.example`: **PASS** (`VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`).
  - Backend secrets isolation & key alignment vs `Settings`: **PASS** (zero `VITE_*` or unknown keys in `backend/.env`; zero secret values in `src/` or `dist/`).
  - Git-ignore verification (`git check-ignore -v .env.local backend\.env`): **PASS** (`.gitignore:11` ignores `.env.local`, `backend/.gitignore:5` ignores `backend/.env`).
  - `CORS_ORIGINS` vs Vite dev port (`package.json` `--port=3000`): **PASS** (`['http://localhost:3000']`, FastAPI `app.main:app` loads cleanly).
  - Supabase JWKS (`SUPABASE_JWKS_URL` -> `ES256`, `kid=0750b301-557a-4653-a68e-7f5574f05bea`): **PASS**.
  - Supabase Auth `/auth/v1/settings` (`200 OK` with `VITE_SUPABASE_PUBLISHABLE_KEY`): **PASS**.
  - Google Gemini minimal request (`GEMINI_MODEL="gemini-3.5-flash-lite"` -> `'OK'`): **PASS**.
  - Backend pytest (`backend\.venv\Scripts\python.exe -m pytest backend\tests -v`): **PASS (mocked/local)** — 36 passed, 3 skipped (live Postgres RLS/audit/exclusion tests skipped).
  - `DATABASE_URL` & `MIGRATION_DATABASE_URL` presence and connectivity: **NOT TESTED / MISSING** from `backend/.env` (only local placeholder fallback in `Settings.DATABASE_URL` was attempted and refused connection on `localhost:5432`).
  - Supabase Storage bucket `careops-documents`: **FAIL** (`GET /storage/v1/bucket/careops-documents` returned `400` / `NoSuchBucket`; `GET /storage/v1/bucket` returned `[]`).
- **Remaining Work:** User to supply `DATABASE_URL` and `MIGRATION_DATABASE_URL` in `backend/.env`, create the private `careops-documents` bucket in Supabase Storage, and authorize database migration + PostgreSQL live tests.

---

## [2026-12-10 04:17 IST] Phase 6A — Infrastructure Verification (Read-Only)

- **Agent:** Antigravity
- **Action Performed:** Read `AGENTS.md` and `DECISION.md`, checked `.env.local` and `backend/.env` variable alignment without exposing secrets, queried Supabase Storage bucket metadata, attempted read-only PostgreSQL connection via `MIGRATION_DATABASE_URL`, and audited `001_initial_schema_rls.py` and `002_add_approval_proposer.py` SQL and `careops_app` role security (zero migrations, seed scripts, or DB modifications executed).
- **Files Inspected:**
  - `AGENTS.md`, `DECISION.md`
  - `backend/alembic/versions/001_initial_schema_rls.py`, `backend/alembic/versions/002_add_approval_proposer.py`, `backend/alembic/env.py`
  - `backend/app/core/database.py`, `backend/app/modules/documents/extractor.py`, `backend/app/agents/orchestrator/graph.py`
- **Files Created / Modified in Repository:** None (except `DECISION.md`).
- **Verification Results (`PASS` / `FAIL`):**
  - `GEMINI_MODEL=gemini-3.5-flash-lite` (`backend/.env` & `Settings`): **PASS**.
  - `SUPABASE_STORAGE_BUCKET=careops-documents` in `backend/.env`: **PASS** (value matches in `.env` and `Settings`).
  - Root `.env.local` frontend variables (`VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`): **PASS**.
  - Supabase Storage bucket `careops-documents` existence & settings match: **FAIL** (`GET /storage/v1/bucket/careops-documents` returned `400` / `NoSuchBucket`; `GET /storage/v1/bucket` returned a bucket named `'careops'` instead, with `public: False`, `file_size_limit: 10485760`, `allowed_mime_types: ['application/pdf', 'image/jpeg', 'image/png']`, `versioning_status: 'DISABLED'`). Note: backend `extractor.py` accepts `.pdf` and `.docx` (`application/vnd.openxmlformats-officedocument.wordprocessingml.document`), not JPEG/PNG.
  - PostgreSQL connectivity via `MIGRATION_DATABASE_URL`: **FAIL** (`MIGRATION_DATABASE_URL` still contains the literal `[YOUR-DATABASE-PASSWORD]` placeholder and uses `postgresql://` instead of `postgresql+psycopg://`, while `psycopg2` is not installed in `backend/.venv`).
  - Migration SQL & `careops_app` audit: **PASS (static code review)** with identified risks/prerequisites documented below (downgrade drops tables/column; `001` creates `careops_app` as `NOINHERIT NOBYPASSRLS NOREPLICATION` without `LOGIN`/password yet, revokes `UPDATE/DELETE/TRUNCATE` on `audit_logs` from `careops_app` but relies on manual `ALTER ROLE ... LOGIN PASSWORD` and Supabase `postgres` `CREATEROLE` privilege verification once connected).
- **Remaining Work:** User to fix `careops` vs `careops-documents` bucket name (+ add DOCX MIME type if uploading `.docx`), replace `[YOUR-DATABASE-PASSWORD]` and set `postgresql+psycopg://` on `MIGRATION_DATABASE_URL` (and configure `DATABASE_URL` once ready), then re-run read-only connectivity check before authorizing migrations.

---

## [2026-12-10 05:12 IST] Phase 6A Blocker Fixes & Pre-Migration Readiness Check

- **Agent:** Antigravity
- **Action Performed:** Updated `SUPABASE_STORAGE_BUCKET` to `careops` across `backend/.env`, `backend/.env.example`, and `backend/app/core/config.py`; updated `MIGRATION_DATABASE_URL` scheme in `backend/.env` from `postgresql://` to `postgresql+psycopg://`; attempted Supabase Storage API update to align `careops` MIME types with PDF/DOCX; tested TCP reachability to `db.xsqvimujztjbyifyvxnw.supabase.co:5432`; re-ran backend `pytest` suite (no migrations or database modifications executed).
- **Files Modified:**
  - `[MODIFY] backend/.env` (`SUPABASE_STORAGE_BUCKET="careops"`, `MIGRATION_DATABASE_URL` scheme -> `postgresql+psycopg://`)
  - `[MODIFY] backend/.env.example` (`SUPABASE_STORAGE_BUCKET="careops"`)
  - `[MODIFY] backend/app/core/config.py` (default `SUPABASE_STORAGE_BUCKET: str = "careops"`)
- **Verification Results:**
  - `SUPABASE_STORAGE_BUCKET="careops"` alignment: **PASS**.
  - Supabase Storage `careops` MIME type alignment via API (`PUT /storage/v1/bucket/careops`): **FAIL / BLOCKED** (`httpx.ConnectError: [Errno 11004] getaddrinfo failed` on `xsqvimujztjbyifyvxnw.supabase.co` in Python `socket.getaddrinfo` / `curl.exe` despite `Resolve-DnsName -DnsOnly` resolving `172.64.149.246`, `104.18.38.10`). Bucket existence and private status (`public: False`, `10485760` bytes, `versioning_status: DISABLED`) were confirmed earlier (`200 OK`), while `allowed_mime_types` still needs `application/vnd.openxmlformats-officedocument.wordprocessingml.document` added (via Dashboard or once DNS resolves).
  - `MIGRATION_DATABASE_URL` scheme & network reachability: **PARTIAL PASS** — scheme is now `postgresql+psycopg://` and raw TCP connect to `db.xsqvimujztjbyifyvxnw.supabase.co:5432` (`AF_INET6`: `2406:da18:167b:f901:67a4:40fd:bd00:6e10`) **PASSED** outside the sandbox (`BypassSandbox: true`).
  - PostgreSQL auth, `public` schema inspection, `btree_gist`, and `CREATEROLE` verification: **BLOCKED / NOT TESTED** — `MIGRATION_DATABASE_URL` in `backend/.env` still contains `[YOUR-DATABASE-PASSWORD]`.
  - Backend pytest (`backend\.venv\Scripts\python.exe -m pytest backend\tests -v`): **PASS (mocked/local)** — `36 passed, 3 skipped` in `6.58s`.
- **Migration Safety Verdict:** **NOT SAFE TO RUN YET** until `[YOUR-DATABASE-PASSWORD]` is replaced in `backend/.env` and live PostgreSQL connectivity, `public` schema state/privileges, `btree_gist`, and `CREATEROLE` checks pass.

---

## [2026-12-10 07:39 IST] Read-Only PostgreSQL Prerequisite Check Attempt (Blocked by Unsaved Placeholder)

- **Agent:** Antigravity
- **Action Performed:** Executed read-only verification script against `backend/.env` and Supabase Storage (`GET /storage/v1/bucket/careops`), without running any migrations or mutations.
- **Verification Results:**
  - `GET /storage/v1/bucket/careops`: **200 OK** (`public: False`, `file_size_limit: 10485760`, `versioning_status: DISABLED`), but `allowed_mime_types` is still `['application/pdf', 'image/jpeg', 'image/png']` (`updated_at: 2026-12-09T21:59:45.025Z`; `.docx` MIME type not yet present).
  - `MIGRATION_DATABASE_URL` in `backend/.env` (mtime `2026-12-10 05:12:46`): **FAIL** — password portion is still literally `[YOUR-DATABASE-PASSWORD]`.
  - PostgreSQL checks 1–5 (authentication, `public` schema/table permissions, `btree_gist`, `CREATEROLE`, DB prerequisites): **NOT TESTED / BLOCKED** until the real password is saved into `backend/.env`.
- **Remaining Work:** User to save the real database password (replacing `[YOUR-DATABASE-PASSWORD]`) in `backend/.env` and authorize re-running the 5 read-only PostgreSQL checks (and optionally `PUT` on `careops` bucket for `.docx` MIME support).

---

## [2026-12-10 07:45 IST] Read-Only PostgreSQL & Storage Bucket Verification

- **Agent:** Antigravity
- **Action Performed:** Executed read-only verification against Supabase Storage (`GET /storage/v1/bucket/careops`) and live PostgreSQL via `MIGRATION_DATABASE_URL` (no migrations, seed scripts, or DB modifications executed).
- **Verification Results (`PASS` / `FAIL` / `NOT TESTED`):**
  - Supabase Storage bucket `careops` (`GET /storage/v1/bucket/careops`): **200 OK (Partial Mismatch)** — `public: False`, `versioning_status: DISABLED`, `file_size_limit: 10485760`, but `allowed_mime_types` is still `['application/pdf', 'image/jpeg', 'image/png']` (`updated_at: 2026-12-09T21:59:45.025Z`); `application/vnd.openxmlformats-officedocument.wordprocessingml.document` is still missing for `.docx` uploads.
  - PostgreSQL TCP reachability (`db.xsqvimujztjbyifyvxnw.supabase.co:5432` over IPv6 `2406:da18:167b:f901:67a4:40fd:bd00:6e10`, `BypassSandbox: true`): **PASS**.
  - `MIGRATION_DATABASE_URL` authentication: **FAIL** (`FATAL: password authentication failed for user "postgres"`; non-secret format check detected outer `[` / `]` brackets remaining around the password in `backend/.env`).
  - `public` schema/table permissions, `btree_gist`, `CREATEROLE`, and Supabase migration compatibility: **BLOCKED / NOT TESTED** until authentication succeeds.
- **Remaining Work:** Remove the outer `[` and `]` brackets around the password in `MIGRATION_DATABASE_URL` inside `backend/.env` (and add `.docx` MIME type to bucket `careops`), then re-run read-only PostgreSQL verification before providing/running migrations.

---

## [2026-12-10 07:55 IST] Re-Test of MIGRATION_DATABASE_URL Authentication (Still Rejected)

- **Agent:** Antigravity
- **Action Performed:** Re-ran read-only PostgreSQL and Storage bucket verification after `backend/.env` update (`2026-12-10 07:46:04`).
- **Verification Results:**
  - Outer brackets were removed cleanly (`has_outer_brackets=False`, `has_whitespace=False`, `has_special_url_chars=False`, `pw_len=14`).
  - TCP reachability to `db.xsqvimujztjbyifyvxnw.supabase.co:5432` (`AF_INET6`): **PASS**.
  - PostgreSQL authentication: **FAIL** (`FATAL: password authentication failed for user "postgres"` — the 14-character password does not match the Supabase Postgres `postgres` database password).
  - Storage bucket `careops`: **200 OK** (`public: False`, `file_size_limit: 10485760`, `versioning_status: DISABLED`), `allowed_mime_types` still `['application/pdf', 'image/jpeg', 'image/png']` (`.docx` MIME not yet added).
- **Remaining Work:** User to verify/reset the Supabase PostgreSQL database password in Supabase Dashboard (Project Settings → Database) and update `MIGRATION_DATABASE_URL` in `backend/.env`.

---

## [2026-12-10 08:01 IST] Re-Test of MIGRATION_DATABASE_URL After 07:59 Update (Auth Failed)

- **Agent:** Antigravity
- **Action Performed:** Re-ran read-only PostgreSQL and Storage bucket verification against updated `backend/.env` (`2026-12-10 07:59:29`).
- **Verification Results:**
  - TCP connectivity to `db.xsqvimujztjbyifyvxnw.supabase.co:5432` (`AF_INET6`): **PASS**.
  - PostgreSQL authentication: **FAIL** (`FATAL: password authentication failed for user "postgres"`; parsed password length is `43`, zero whitespace/brackets/unencoded URL characters).
  - Storage bucket `careops`: **200 OK** (`public: False`, `file_size_limit: 10485760`, `versioning_status: DISABLED`), `allowed_mime_types` still `['application/pdf', 'image/jpeg', 'image/png']`.
- **Remaining Work:** Confirm the actual PostgreSQL `postgres` database password (not an API/secret/access key) under Supabase **Project Settings → Database**, update `MIGRATION_DATABASE_URL` in `backend/.env`, and re-run read-only verification.

---

## [2026-12-10 08:08 IST] Direct IPv6 PostgreSQL Connection Timeout (`db.xsqvimujztjbyifyvxnw.supabase.co`)

- **Agent:** Antigravity
- **Action Performed:** Re-ran read-only PostgreSQL verification twice after `backend/.env` update (`2026-12-10 08:05:46`) using `BypassSandbox: true`.
- **Verification Results:**
  - `MIGRATION_DATABASE_URL` password formatting (`pw_len=14`, zero brackets/whitespace/unencoded URL chars): **PASS**.
  - Direct IPv6 PostgreSQL connectivity (`db.xsqvimujztjbyifyvxnw.supabase.co:5432`): **FAIL** (`ConnectionTimeout: connection timeout expired` on both attempts — IPv6 path is unstable/blocked).
  - Storage bucket `careops` (`GET /storage/v1/bucket/careops`): **200 OK** (`public: False`, `file_size_limit: 10485760`, `versioning_status: DISABLED`, `allowed_mime_types: ['application/pdf', 'image/jpeg', 'image/png']`).
- **Remaining Work:** User to switch `MIGRATION_DATABASE_URL` in `backend/.env` to Supabase's IPv4 **Session Pooler** URI (from **Supabase Dashboard → Connect → Session pooler**, using `postgresql+psycopg://`) and re-run read-only verification.

---

## [2026-12-10 08:10 IST] Retry of MIGRATION_DATABASE_URL (Still Direct IPv6 & Reverted Driver)

- **Agent:** Antigravity
- **Action Performed:** Re-ran read-only PostgreSQL verification on `backend/.env` (`2026-12-10 08:08:09`).
- **Verification Results:**
  - `MIGRATION_DATABASE_URL` in `backend/.env` reverted to `postgresql://` (missing `+psycopg`) and still targets Direct IPv6 host `db.xsqvimujztjbyifyvxnw.supabase.co:5432`.
  - PostgreSQL connectivity: **FAIL** (`ConnectionTimeout: connection timeout expired` over Direct IPv6).
- **Remaining Work:** Switch `MIGRATION_DATABASE_URL` to Supabase's IPv4 **Session Pooler** URI with `postgresql+psycopg://` prefix.

---

## [2026-12-10 08:12 IST] Pre-Migration Check Notice (Unsaved `backend/.env`)

- **Agent:** Antigravity
- **Action Performed:** Checked `backend/.env` timestamp (`2026-12-10 08:08:09.217485`, unchanged) and `MIGRATION_DATABASE_URL` metadata before re-running live PostgreSQL checks.
- **Result:** No change detected on disk — `MIGRATION_DATABASE_URL` still points to Direct IPv6 `db.xsqvimujztjbyifyvxnw.supabase.co:5432` with `postgresql://` scheme.
- **Remaining Work:** User to save Session Pooler URI with `postgresql+psycopg://` into `backend/.env`.

---

## [2026-12-10 08:16 IST] Phase 6A Live PostgreSQL Verification & Supabase Compatibility Check (PASS)

- **Agent:** Antigravity
- **Action Performed:** Executed read-only (`conn.read_only = True`) PostgreSQL authentication, schema/permission, `btree_gist`, `CREATEROLE`, and Supabase compatibility checks against `aws-1-ap-southeast-1.pooler.supabase.com:5432` (outside sandbox), plus read-only Storage bucket check (`GET /storage/v1/bucket/careops`). No migrations or database writes were executed.
- **Verification Results:**
  - **1. `MIGRATION_DATABASE_URL` authentication:** **PASS** — `current_user=postgres`, `session_user=postgres`, `db=postgres`, `ssl=on`, `PostgreSQL 17.12 on aarch64-unknown-linux-gnu`.
  - **2. `public` schema & existing table permissions:** **PASS** — `public` schema has `CREATE=True`, `USAGE=True` (`owner=pg_database_owner`), `extensions` has `CREATE=True`, `USAGE=True` (`owner=postgres`), `0` existing tables in `public`, `1` function (`public.rls_auto_enable`), `0` Alembic/LangGraph tables.
  - **3. `btree_gist` availability & extension permissions:** **PASS** — `btree_gist` `1.7` is available (`installed_version=None`), `search_path` is `"\$user", public, extensions`, and `postgres` has `CREATE` privilege on `public` and `extensions`.
  - **4. `CREATEROLE` permission:** **PASS** — `postgres` has `rolcreaterole=True`, `rolcreatedb=True`, `rolbypassrls=True`, `rolcanlogin=True`, `rolinherit=True`, `rolsuper=False`. `careops_app` does not exist yet.
  - **5. Migration compatibility with Supabase:** **PASS (with prerequisites noted)** — `ensure_rls` event trigger (`public.rls_auto_enable`) only runs idempotent `ENABLE ROW LEVEL SECURITY` on `CREATE TABLE` (`SECURITY DEFINER`, safe exception handling) and `postgres` (`rolbypassrls=True`) works with `alembic_version` and LangGraph `PostgresSaver` tables. Note: `MIGRATION_DATABASE_URL` in `backend/.env` currently starts with `postgresql://` instead of `postgresql+psycopg://` (which SQLAlchemy requires since `psycopg2` is not installed), and `DATABASE_URL` is not yet configured in `backend/.env`.
  - **6. Storage bucket `careops` (`GET /storage/v1/bucket/careops`):** **200 OK (Partial MIME mismatch)** — `public: False`, `versioning_status: DISABLED`, `file_size_limit: 10485760`, `allowed_mime_types: ['application/pdf', 'image/jpeg', 'image/png']` (`.docx` MIME type `application/vnd.openxmlformats-officedocument.wordprocessingml.document` is still absent).
- **Remaining Work:** Switch `MIGRATION_DATABASE_URL` prefix from `postgresql://` to `postgresql+psycopg://` in `backend/.env`, obtain user approval to run Alembic migrations (`001_initial_schema_rls`, `002_add_approval_proposer`), set `careops_app` `LOGIN` password and configure `DATABASE_URL` in `backend/.env`, and optionally align `careops` bucket MIME types for `.docx`.

---

## [2026-12-10 08:19 IST] Phase 6B — Storage Bucket Alignment & Alembic Pre-Flight Stop

- **Agent:** Antigravity
- **Action Performed:** Corrected `MIGRATION_DATABASE_URL` scheme in `backend/.env` to `postgresql+psycopg://`, updated Supabase Storage bucket `careops` MIME types for PDF + DOCX while keeping `public: False`, and attempted `alembic current` / `alembic upgrade head` in `backend/`. Stopped immediately upon failure without modifying database state or running downgrade/reset commands.
- **Completed Changes:**
  - `[MODIFY] backend/.env`: Updated `MIGRATION_DATABASE_URL` scheme from `postgresql://` to `postgresql+psycopg://`.
  - `[REMOTE CONFIG] Supabase Storage bucket careops`: `PUT /storage/v1/bucket/careops` -> `200 OK`; verified via `GET /storage/v1/bucket/careops` -> `200 OK` (`public: False`, `versioning_status: DISABLED`, `file_size_limit: 10485760`, `allowed_mime_types: ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document']`).
- **Migration Execution Failure (Stopped Immediately):**
  - Command: `cd backend; .\.venv\Scripts\python.exe -m alembic current` (precursor to `upgrade head`).
  - Result: **FAIL** before connecting to PostgreSQL — `sqlalchemy.exc.ArgumentError: Could not parse SQLAlchemy URL from given URL string` at `backend/alembic/env.py:7` (`from app.core.database import Base`) -> `backend/app/core/database.py:36` (`engine = build_engine()`).
  - Root Cause: `backend/.env` contains `DATABASE_URL=""` (an empty string overriding `Settings.DATABASE_URL`), and `database.py` eagerly constructs the runtime SQLAlchemy `engine` at import time even when `alembic/env.py` only needs `Base` and `MIGRATION_DATABASE_URL`. Zero migration SQL was executed against Supabase PostgreSQL.
- **Remaining Work:** Remove/comment out the empty `DATABASE_URL=""` line in `backend/.env` (or separate declarative `Base` / lazy runtime engine initialization cleanly without weakening RLS least-privilege behavior), re-run `alembic upgrade head` (outside sandbox) with user confirmation, verify schema/RLS/`careops_app`, and configure `DATABASE_URL` for `careops_app`.

---

## [2026-12-10 08:29 IST] Phase 6B Completed — Option 2 DB Base Separation, Alembic Upgrade Head & Post-Migration Verification

- **Agent:** Antigravity
- **Action Performed:** Separated declarative `Base` / `NAMING_CONVENTION` from lazy runtime SQLAlchemy engine creation (with strict `DATABASE_URL` validation and zero fallback to `MIGRATION_DATABASE_URL`), added unit tests for empty-`DATABASE_URL` Alembic imports and strict runtime startup validation, executed `alembic current` and `alembic upgrade head` against Supabase PostgreSQL, verified all 20 tables / 80 RLS policies / exclusion constraint / audit trigger / `careops_app` role, and verified the `careops` bucket MIME types and private status. No downgrade, reset, or seed operations were run.
- **Files Created / Modified:**
  - `[NEW] backend/app/core/db_base.py` (defines `NAMING_CONVENTION` and `Base` with zero runtime `DATABASE_URL` or engine dependency)
  - `[MODIFY] backend/app/core/database.py` (re-exports `NAMING_CONVENTION`/`Base`; replaces eager module-level `engine` with `validate_runtime_database_url()`, lazy `get_engine()`, `get_session_factory()`, and `SessionLocal()` factory without falling back to `MIGRATION_DATABASE_URL`)
  - `[MODIFY] backend/alembic/env.py` (imports `Base` directly from `app.core.db_base`)
  - `[MODIFY] backend/app/main.py` (adds FastAPI `lifespan` calling `validate_runtime_database_url()` on normal startup when `get_db` is not overridden)
  - `[MODIFY] backend/tests/test_models_and_migrations.py` (added `test_alembic_can_import_base_when_database_url_is_empty` and `test_runtime_startup_requires_valid_database_url_and_never_falls_back`)
  - `[MODIFY] backend/tests/test_auth_and_tenancy.py` (passed `_env_file=None` to `Settings(...)` in `test_new_supabase_key_format_and_jwks_url_mapping` so developer `.env` values do not leak when running pytest inside `backend/`)
- **Tests Executed (`cd backend; .\.venv\Scripts\python.exe -m pytest tests -v`):**
  - `38 passed, 3 skipped` in `15.79s` (all mocked/local unit & API tests pass including the 2 new separation/startup validation tests; the 3 live PostgreSQL RLS/audit/exclusion tests in `test_rls_and_audit_immutability.py` remain skipped until `TEST_MIGRATION_DATABASE_URL` / `TEST_DATABASE_URL` are provided).
- **Alembic & Live Supabase PostgreSQL Results:**
  - `alembic current` (pre-migration): succeeded (`no revision`).
  - `alembic upgrade head`: succeeded (`001_initial_schema_rls`, `002_add_approval_proposer`); `alembic current` confirmed `002_add_approval_proposer (head)`.
  - Tables: `21` total in `public` (`20/20` expected CareOps tables + `alembic_version`), plus `approvals.proposed_by_user_id` (`uuid`, nullable).
  - RLS: `ENABLE` and `FORCE ROW LEVEL SECURITY` enabled on all `20/20` CareOps tables (`80` total policies, `4` per table for `SELECT`/`INSERT`/`UPDATE`/`DELETE`).
  - Constraints & Triggers: `btree_gist` `1.7` installed; `excl_appointments_no_overlap` (`EXCLUDE USING gist` over `(organization_id, clinician_id, tstzrange(start_at, end_at, '[)'))` restricted to `('Provisional AI Match', 'Confirmed', 'Checked In')`) active; `trg_prevent_audit_log_mutation` (`tgenabled='O'`) + deny `UPDATE`/`DELETE` policies active on `audit_logs`.
  - Role `careops_app`: `rolsuper=False, rolinherit=False, rolcreaterole=False, rolcreatedb=False, rolcanlogin=False, rolreplication=False, rolbypassrls=False`; `USAGE` on `public`, `S/I/U/D` on `appointments`, and append-only `S/I` on `audit_logs` (`UPDATE=False, DELETE=False, TRUNCATE=False`).
- **Supabase Storage `careops` Bucket Verification:**
  - `GET /storage/v1/bucket/careops` -> `200 OK`, `public: False`, `versioning_status: DISABLED`, `file_size_limit: 10485760`, `allowed_mime_types: ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document']`.
- **Remaining Work:** Configure `careops_app` `LOGIN` password and runtime `DATABASE_URL` in `backend/.env` (verifying Supavisor Pooler vs Direct connectivity for `careops_app`), run the 3 live PostgreSQL RLS/audit/exclusion tests (`TEST_MIGRATION_DATABASE_URL` + `TEST_DATABASE_URL`), and seed synthetic data when ready.

---

## [2026-12-10 09:12 IST] Final Live Runtime Setup, Idempotent Seeding, Live PG Tests & Full E2E Verification

- **Agent:** Antigravity
- **Action Performed:** Activated `careops_app` `LOGIN` with a generated alphanumeric password while preserving `NOINHERIT NOBYPASSRLS NOREPLICATION`, configured `DATABASE_URL` in `backend/.env` for Session Pooler (`careops_app.xsqvimujztjbyifyvxnw`), fixed CLI seeding bootstrap in `backend/app/db/seed.py`, verified idempotent Northstar synthetic seeding, provisioned synthetic Supabase Auth staff accounts (`d.okafor@northstarmed.org`, `h.mercer@northstarmed.org`), started FastAPI and React Vite, and ran all live PostgreSQL integration tests + full live end-to-end verification (no migrations rerun, no resets/downgrades, no RLS bypasses, no real patient data or external messages).
- **Files Modified:**
  - `[MODIFY] backend/.env` (gitignored, configured runtime `DATABASE_URL` using `careops_app.xsqvimujztjbyifyvxnw` and Session Pooler host; password never logged)
  - `[MODIFY] backend/app/db/seed.py` (updated `__main__` CLI bootstrapper to use `build_engine(get_settings().effective_migration_url)` instead of `SessionLocal()` so initial `Organization` seeding succeeds under `FORCE ROW LEVEL SECURITY` / `organizations_deny_insert`)
- **Database Role & Connectivity Verification:**
  - `ALTER ROLE careops_app WITH LOGIN NOINHERIT NOBYPASSRLS NOREPLICATION ...` succeeded without elevated privileges.
  - Runtime connection test verified `current_user=careops_app`, `session_user=careops_app`, `db=postgres`, `rolsuper=False`, `rolinherit=False`, `rolcreaterole=False`, `rolcreatedb=False`, `rolcanlogin=True`, `rolbypassrls=False`.
- **Full Backend Test Suite (`41 passed, 0 skipped` in `33.31s`):**
  - Executed all 41 tests after final edits with `TEST_MIGRATION_DATABASE_URL` and `TEST_DATABASE_URL` passed securely in-process from `backend/.env`.
  - All 3 live PostgreSQL integration tests passed (`test_rls_connection_reuse_and_rollback_isolation`, `test_audit_logs_append_only_enforced`, `test_appointment_exclusion_constraint_and_cancelled_slot_reuse`) alongside all 38 unit/service/agent/orchestrator/API tests.
- **Idempotent Synthetic Seeding:**
  - `cd backend; .\.venv\Scripts\python.exe -m app.db.seed` executed twice consecutively and succeeded both times without duplicates.
- **Live End-to-End Runtime Verification (`verify_live_e2e.py`, outside sandbox):**
  - **FastAPI `/api/v1/health`:** HTTP `200` (`status=ok`, `database=connected`, `gemini_configured=True`, `supabase_storage_configured=True`).
  - **React Vite dev server:** HTTP `200` on isolated verification port `3005` (`--bypass-lock`, noting existing `node` PID `22092` already occupied port `3000` on the host since `02:03:16`).
  - **Staff Auth & JWKS:** Signed in live against Supabase Auth (`d.okafor@northstarmed.org`, `h.mercer@northstarmed.org`), verified `GET /api/v1/auth/me` returns `401` unauthenticated and `200` with `ES256` JWTs.
  - **Document Upload, Storage, Gemini & Verification:** Uploaded synthetic PDF (`synthetic_marcus_chen_intake.pdf`) to private `careops` bucket (`11111111-.../documents/...`), extracted all 5 registration fields via live PyMuPDF + Gemini `gemini-3.5-flash-lite` with `verified_fields={}` until explicit staff verification (`PATCH /documents/{id}/verify` -> `Verified`).
  - **4-Agent LangGraph + PostgresSaver Workflow & Approval Resume:** Submitted signature instruction -> paused at `Waiting for Approval` (`4` MVP agent steps completed) -> Mercer approved proposal with canonical `action_hash` -> resumed live `PostgresSaver` checkpoint (`34` rows in `checkpoints`) -> transitioned workflow to `Completed`, appointment to `Confirmed`, created staff task (`Pending` -> `In Progress`), and appended full `audit_logs` entries.
  - **Agent Directory Check:** `8` total agents (`4` MVP active, `4` preview-only).
- **Remaining Operational Note:** Before demoing in the browser at `http://localhost:3000`, start Uvicorn + Vite in local terminals (clearing or stopping pre-existing `node` PID `22092` on port `3000` if port `3000` is needed) and set/reset the Supabase Auth password for `d.okafor@northstarmed.org` or `h.mercer@northstarmed.org` in Supabase Dashboard → Authentication → Users if signing in manually.

---

## [2026-12-10 09:30 IST] Production Deployment Preparation (Vercel + Render + Supabase + Gemini)

- **Agent:** Antigravity
- **Action Performed:** Audited deployment compatibility for Vercel (frontend) and Render (backend), added SPA rewrite/security header config (`vercel.json`) and Render service blueprint (`render.yaml`, `backend/.python-version`), added optional `CORS_ORIGIN_REGEX` support, hardened `runtime_checkpointer()` to fail closed in `APP_ENV=production`, added server-side exception logging without leaking stack traces, and verified production build, unit/live tests, secret hygiene, and production Uvicorn/CORS smoke tests without deploying or modifying live credentials/schemas.
- **Files Created / Modified:**
  - `[NEW] vercel.json` (Vite SPA rewrite `/(.*) -> /index.html` + `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` headers)
  - `[NEW] render.yaml` (Render Python Web Service blueprint with `rootDir: backend`, `pip install -r requirements.txt`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'`, `healthCheckPath: /api/v1/health`, `APP_ENV=production`, non-secret defaults, and `sync: false` placeholders for secrets/URLs)
  - `[NEW] backend/.python-version` (`3.13.0`)
  - `[MODIFY] backend/app/core/config.py`, `backend/app/main.py`, `backend/.env.example` (added optional `CORS_ORIGIN_REGEX` support alongside `CORS_ORIGINS`; added safe server-side `logger.exception` in `unhandled_exception_handler` while keeping generic client 500 JSON)
  - `[MODIFY] backend/app/agents/orchestrator/graph.py` (enforced fail-closed `ExternalServiceUnavailableError` when `APP_ENV=production` cannot reach `PostgresSaver`; bounded `ConnectionPool` to `min_size=1, max_size=2, timeout=15.0`)
  - `[MODIFY] backend/tests/test_langgraph_orchestrator.py`, `backend/tests/test_models_and_migrations.py` (added `test_runtime_checkpointer_fails_closed_in_production` and `test_production_cors_origins_and_optional_regex_parsing`)
- **Verification Results:**
  - Frontend `npm run lint` (`tsc --noEmit`): **PASS** (`0` errors).
  - Frontend `npm test` (`vitest run`): **PASS** (`4` test files, `15 passed`).
  - Frontend `npm run build` (`vite build`): **PASS** (`dist/index.html`, `dist/assets/index-B5oN6-7d.css`, `dist/assets/index-D9t-dDZ0.js` built in `2.19s`; zero leaked secrets in `dist/` or `src/`).
  - Backend `pip check`: **PASS** (`No broken requirements found.`).
  - Backend `pytest tests -v` (with live PostgreSQL test env vars): **PASS** (`43 passed, 0 skipped` in `37.83s`).
  - Production Uvicorn smoke test (`APP_ENV=production`, `--proxy-headers --forwarded-allow-ips=*`): **PASS** (`/api/v1/health` HTTP `200`, Vercel origin & preview regex CORS preflight accepted, untrusted origin rejected).
- **Remaining Pre-Deploy Actions for User:** Commit and push repo changes cleanly (keeping `.env.local` & `backend/.env` untracked), configure Render & Vercel environment variables, update Render `CORS_ORIGINS` and Supabase Auth Site URL / Redirect URLs once Vercel domain is issued, and set demo passwords in Supabase Auth Dashboard if needed.

---

## [2026-12-10] Production Readiness Re-Audit — Runtime Least Privilege & Tenant-Bound References

- **Inspected:** Current LangGraph runtime checkpointer, Render blueprint, document upload route, tenant-bound service foreign keys, appointment workflow patient resolution, configuration defaults, and regression suites.
- **Issues discovered:**
  - The web process used `MIGRATION_DATABASE_URL` for `PostgresSaver` and called `PostgresSaver.setup()`, exposing the privileged migration credential to runtime and allowing schema DDL from the application process.
  - The multipart upload route read the entire request body before the service-level size check, creating an avoidable memory-exhaustion path.
  - Enquiries, documents, and staff tasks accepted patient/workflow foreign keys without an organization ownership check; invalid workflow patient IDs could fall back to another patient in the tenant.
  - Local backend `.env` Gemini credentials made unit tests depend on external model availability, producing false clinical escalations and hiding deterministic workflow behavior.
  - The default runtime database URL contained a development credential and production accepted non-PostgreSQL URLs.
- **Fixes implemented:**
  - `runtime_checkpointer()` now uses only `DATABASE_URL`, performs a read-only checkpoint-schema readiness query, never runs `PostgresSaver.setup()`, closes pools deterministically, and fails closed in production.
  - Added Alembic revision `003_langgraph_checkpoint_schema` to provision checkpoint tables/indexes and grant only checkpoint DML to `careops_app`; the migration has not been executed against Supabase in this cycle.
  - Removed `MIGRATION_DATABASE_URL` from the Render web-service environment.
  - Bounded upload reads to `MAX_DOCUMENT_BYTES + 1` before extraction/storage.
  - Added tenant ownership checks for patient and workflow references and removed silent patient fallback when an explicit ID is invalid.
  - Removed the development database credential default and rejected non-PostgreSQL production URLs.
  - Made tests use the explicit unconfigured Gemini sentinel before app imports.
- **Regression tests:** Added checkpointer URL/DDL regression, migration contract assertions, production database scheme validation, and tenant-bound foreign-key tests.
- **Verification:** Focused backend tests passed (`22 passed`; tenant/document/appointment focused tests `9 passed`); TypeScript lint passed; `git diff --check` passed after removing the pre-existing trailing blank line. Full backend re-run and frontend Vitest still remain in the next verification cycle.
- **Remaining risks / operator action:** Apply Alembic revision `003_langgraph_checkpoint_schema` with explicit approval before deploying the web process with the runtime checkpointer change. Re-run live PostgreSQL RLS/checkpoint and full E2E verification after that migration; no migration or live data mutation was run here.

---

## [2026-12-10] Production Readiness Re-Audit — Appointment and Workflow Foreign-Key Integrity

- **Inspected:** Appointment direct-confirmation and provisional-hold services, workflow input references, approval proposal creation, tenant-scoped foreign keys, and all backend regression tests.
- **Issue discovered:** Direct staff appointment creation validated the clinician and approval policy but did not validate that `patient_id` belonged to the active organization. Approval proposals and workflow optional references also needed service-layer ownership checks for defense in depth.
- **Fix implemented:** Added organization ownership validation for direct appointments, approval proposal workflow references, and workflow patient/enquiry/document references; enforced appointment department/clinician consistency; invalid explicit patient IDs now fail closed without fallback.
- **Regression coverage:** Added tests for cross-tenant patient/document/enquiry/task/approval references and direct appointment patient ownership.
- **Verification:** Full backend suite passed (`42 passed, 3 skipped`); focused appointment/task suite passed (`7 passed`); TypeScript lint, Python compilation, dependency check, production build, secret scan, and `git diff --check` passed. Vitest was attempted with bundle, runner, and native config loaders but remains blocked before test execution by sandbox `spawn EPERM` in Vite’s Windows path resolution.
- **Remaining risks / operator action:** Live PostgreSQL tests remain opt-in/skipped in this sandbox; apply and verify Alembic revision `003_langgraph_checkpoint_schema` before production deployment. Frontend Vitest needs one run in a normal Windows environment or CI runner with child-process spawn permission.

---

## [2026-12-10] Production Readiness Re-Audit — Frontend Deployment Configuration

- **Inspected:** Vite environment handling and API client behavior in production builds.
- **Issue discovered:** Missing `VITE_API_BASE_URL` silently routed a deployed Vercel frontend to `http://localhost:8000`.
- **Fix implemented:** Localhost fallback is now development-only; production builds return a clear configuration error instructing operators to set `VITE_API_BASE_URL` in Vercel.
- **Verification:** TypeScript lint and production build remain green. Supabase publishable-key presence in the bundle was identified as expected public client configuration; no server credentials were found in tracked files or frontend source.
- **Remaining risk / operator action:** Configure the Vercel API base URL and Supabase publishable client variables before deployment, then run the frontend Vitest suite in CI/normal Windows execution because the current sandbox blocks Vite child-process path resolution.

---

## [2026-12-10] Production Readiness Re-Audit — Build Configuration Cleanup

- **Inspected:** Vite production configuration after the API-base URL change.
- **Fix implemented:** Replaced deprecated `__dirname` usage with `import.meta.dirname` so Vite’s native config loader no longer emits a configuration warning.
- **Verification:** `npm run lint` and `npm run build` passed; the remaining build warning is only the known >500 kB single-bundle optimization advisory.

---

## [2026-12-10] Production Readiness Re-Audit — Migration and Deployment Boundary Validation

- **Inspected:** Alembic revision chain, Render environment boundary, Vercel SPA rewrite, repository status, and final diff hygiene.
- **Verification:** Alembic `upgrade head --sql` generated static SQL successfully through revision `003` without connecting or writing; Render no longer declares `MIGRATION_DATABASE_URL`; Vercel rewrite and security headers are present; `git diff --check` passed.
- **Explicitly not run:** No live migration, downgrade, reset, seed, or production deployment was executed. The new revision is the exact remaining database prerequisite for the runtime-role checkpoint process.
## 2026-12-10 — Production configuration fail-closed and enquiry RBAC re-audit

- Inspected production startup configuration, CORS handling, API permission dependencies, and the full backend regression suite.
- Found two release-boundary issues:
  - Production lifespan validated only `DATABASE_URL`, allowing missing Supabase/Gemini/storage configuration or wildcard CORS to defer failure until runtime.
  - `POST /api/v1/enquiries` used the read permission, and the service accepted `enquiries:read` for creation, violating least privilege.
- Fixed `Settings.validate_production_runtime()` and wired it into FastAPI lifespan. Production now rejects placeholder/non-HTTPS Supabase URLs, missing server secrets, missing Gemini, missing private storage credentials, empty/wildcard/insecure CORS origins, and non-HTTPS CORS regexes.
- Added a separate `enquiries:create` permission for admin, operations manager, and reception coordinator roles; updated the API route and service guard; added permission regression coverage.
- Verification: focused auth/communication/API tests `9 passed`; full backend suite `43 passed, 3 skipped` (the skips require explicitly configured PostgreSQL integration-test URLs). Frontend lint/build remain green from the preceding cycle.
- Remaining risks/blockers unchanged: live Alembic revision `003_langgraph_checkpoint_schema` and runtime-role workflow resume have not been executed because live migrations require explicit approval; frontend Vitest still needs a normal Windows/CI runner because this sandbox blocks Node child-process spawning with `EPERM`.

## 2026-12-10 — Final local gate recheck

- Re-ran backend dependency and syntax checks: `pip check` passed and `compileall` passed.
- Re-ran `npm test -- --reporter=dot`; Vitest still stops during config startup with `Error: spawn EPERM` from esbuild before discovering or executing test files. This is an execution-environment restriction, not an assertion failure.
- `git diff --check` passed. No commit, push, deployment, destructive database operation, or credential change was performed.

## 2026-12-10 — Approval binding and appointment integrity re-audit

- Re-audited approval-to-action binding in direct appointment creation and deterministic scheduling rules.
- Found a high-severity authorization gap: `create_direct_staff_appointment()` validated only that an approval was approved and had action type `confirm_appointment`; it did not bind that approval to the requested patient, clinician, time, department, or visit type. The direct path also omitted the clinician schedule check.
- Fixed the service to revalidate an exact canonical appointment payload and reject mismatched approval hashes. Added the same active-schedule validation used by provisional holds.
- Added regression coverage proving a mismatched approved proposal is rejected while the exact approved action succeeds.
- Added shared idempotency-key length validation (maximum 128 characters) and regression coverage, preventing oversized headers from becoming database errors.
- Verification: focused appointment/task suite `9 passed`; full backend suite `46 passed, 3 skipped`. The PostgreSQL integration skips still require explicit test URLs; no live database action was taken.

## 2026-12-10 — Atomic approved-workflow execution re-audit

- Inspected the approved-workflow execution sequence for partial side effects when a later deterministic operation fails.
- Found that appointment confirmation, staff-task creation, and outbound-reply recording ran in one session without a savepoint. A later failure could have left an earlier appointment confirmed while the workflow was marked `Failed`.
- Wrapped approved downstream operations in a SQLAlchemy nested transaction/savepoint. Failure now rolls back the downstream side effects while preserving the recorded human decision and failed workflow/audit state.
- Added a regression test that forces task creation to fail after appointment confirmation and verifies the appointment remains provisional and no task is persisted.
- Verification: full backend suite `47 passed, 3 skipped`; frontend TypeScript lint passed; Vite production build passed with only the known single-bundle size advisory. No live database operation or deployment was performed.

## 2026-12-10 — Mutation retry and upload-input re-audit

- Found that enquiry creation was non-idempotent even though network retries can repeat the same `POST`; added `Idempotency-Key` support using the existing organization-scoped request hash records.
- Added replay and payload-mismatch regression coverage. Oversized idempotency keys are rejected before persistence.
- Tightened multipart document input validation with department length bounds and sanitized persisted filenames, preventing oversized/path-like client filenames from reaching database/storage metadata.
- Verification: full backend suite `48 passed, 3 skipped`; no live database or external integration was modified.

## 2026-12-10 — Checkpoint privilege minimization

- Re-audited Alembic revision `003_langgraph_checkpoint_schema` against the runtime checkpointer's read-only readiness behavior.
- Reduced `careops_app` privileges on `checkpoint_migrations` from full DML to `SELECT`; checkpoint data tables retain only the DML required by `PostgresSaver`.
- Verification: migration-model tests `6 passed`; `alembic upgrade head --sql` regenerated successfully with no database connection or write.

## 2026-12-10 — LangGraph migration contract pinning

- Inspected the installed `langgraph-checkpoint-postgres` migration source: the current contract contains 10 migrations and normally seeds checkpoint versions `0` through `9` during `setup()`.
- Added explicit version seeding to revision `003` while keeping runtime startup free of DDL, and pinned `langgraph==1.3.0` plus `langgraph-checkpoint-postgres==3.2.1` in both deployment dependency manifests so the static schema cannot silently drift under a future package upgrade.
- Verification: full backend suite `48 passed, 3 skipped`; `pip check` and Python compilation passed; offline Alembic SQL generation passed.

## 2026-12-10 — Broad regression gate after hardening cycle

- Backend: `48 passed, 3 skipped`; skipped tests are the opt-in live PostgreSQL RLS/exclusion/audit checks.
- Frontend: `npm run lint` passed and `npm run build` passed. The only build advisory is the existing 584 kB JavaScript bundle warning.
- Repository hygiene: `git diff --check` passed. Vitest remains unexecuted in this sandbox because Vite/esbuild fails at startup with Windows `spawn EPERM`; it requires a normal Windows/CI runner.

## 2026-12-10 — Production health-check completeness

- Found that the Render health endpoint only checked basic SQL connectivity and could report healthy before the LangGraph checkpoint schema was available.
- Added a production-only, read-only `checkpoint_migrations` readiness query. Missing checkpoint schema now returns a structured 503, causing Render health checks to fail safely until revision `003` is applied.
- Added the corresponding optional frontend health response field. No schema or external service was modified.

## 2026-12-10 — Final cross-stack gate after health hardening

- Backend full suite: `49 passed, 3 skipped`; skipped tests remain the opt-in live PostgreSQL checks.
- Frontend `npm run lint`: passed. Frontend `npm run build`: passed with only the known 584 kB bundle advisory.
- The repository remains intentionally uncommitted and undeployed. Live migration/checkpointer/RLS verification and a normal-runner Vitest execution remain the only external verification gates.

## 2026-12-10 — Checkpoint readiness version validation

- Tightened both the production health endpoint and runtime checkpointer readiness to require checkpoint migration version `9` or newer, not merely table existence.
- Updated mocked readiness coverage; focused graph/config tests `13 passed` and full backend suite `49 passed, 3 skipped`.

## 2026-12-10 — Approved patient-reply content binding

- Re-audited human approval execution for outbound patient communications.
- Found that `send_enquiry_reply()` validated the approval status, target enquiry, and action hash, but did not require the submitted reply text to equal the reviewed draft. A valid approval could therefore be reused with substituted content.
- Fixed the service to compare the exact submitted reply with `draft_payload.draft_reply` before recording the outbound communication. Updated the existing administrative-reply test payload and added a regression test for post-approval content substitution.
- Verification: focused clinical-safety suite `12 passed`; broader backend/frontend gates are still being rerun after this security fix.
- No live database operation, migration, deployment, commit, push, or credential change was performed.

## 2026-12-10 — Final requested local gate

- Stopped the autonomous audit loop after the requested final checks.
- Backend: `53 passed, 3 skipped`; the skips are opt-in live PostgreSQL RLS/exclusion/audit tests not run without explicit database URLs.
- Frontend: TypeScript lint passed and Vite production build passed; the only build notice is the existing ~584 kB bundle advisory.
- The latest fixes include exact approved-reply binding, concurrent idempotency serialization, malformed schedule protection, patient-association fail-closed behavior, and frontend enquiry-create RBAC affordance alignment.
- Vitest remains unverified in this sandbox because esbuild cannot spawn (`spawn EPERM`) before test discovery; run it on a normal Windows/CI runner.
- Live Supabase migration `003`, production Postgres checkpointer, private Storage policy, Supabase Auth/JWKS, and deployed Vercel/Render environment values still require human-approved external verification. No live infrastructure, credentials, migration, commit, push, or deployment was changed.

## 2026-12-10 — Patient-to-appointment association hardening

- Re-audited the Appointment Agent's patient resolution path in the signature workflow.
- Found a high-impact data-integrity defect: if `patient_id` was absent, the agent selected the first patient in the organization. A document/enquiry for one patient could therefore create a provisional hold for another.
- Replaced the arbitrary fallback with a unique organization-scoped name match using the explicit request, extracted document name, or enquiry name; the agent now fails closed when no unique patient matches. Synthetic suffix normalization supports the seeded demo records without weakening tenant scoping.
- Added regression coverage proving an unknown patient name creates no hold; existing workflow and API tests were updated to provide explicit patient identity.
- Verification: focused agent/workflow/API suite `11 passed`; full backend regression is being rerun after this data-integrity fix.
- No live database operation, migration, deployment, commit, push, or credential change was performed.

## 2026-12-10 — Availability malformed-data guard

- Re-audited deterministic availability generation for malformed schedule data.
- Found that a legacy/admin `slot_minutes <= 0` value would produce a non-advancing cursor and could hang an availability request indefinitely.
- Added a fail-safe guard that skips non-positive intervals and added regression coverage using a malformed schedule fixture. This is intentionally a runtime protection; adding a database check constraint requires a separate migration/data audit and has not been run.
- Verification: focused appointment suite `5 passed`; full backend regression is being rerun after this change.
- No live database operation, migration, deployment, commit, push, or credential change was performed.

## 2026-12-10 — Concurrent idempotency retry hardening

- Re-audited the organization-scoped idempotency implementation for concurrent retries.
- Found a check-then-insert race: simultaneous requests with the same key could both pass the lookup; database uniqueness would prevent a duplicate record, but one request could surface a database error instead of replaying the committed result.
- Added a PostgreSQL transaction-scoped advisory lock keyed by organization, endpoint, and idempotency key. SQLite fixtures intentionally skip the PostgreSQL-only lock. Added regression coverage that verifies the lock is requested on PostgreSQL connections.
- Verification: focused task/approval suite `6 passed`; full backend suite `51 passed, 3 skipped`; Python compilation and frontend lint remain green.
- No live database operation, migration, deployment, commit, push, or credential change was performed.

## 2026-12-10 — Frontend RBAC affordance re-audit

- Inspected mutation controls across the workspace pages against backend permissions.
- Found that Patient Enquiries always rendered the `Log Enquiry` action even for roles without `enquiries:create`; the server denied the request, but the UI presented a misleading available action.
- Fixed the primary action to render only when the current role has `enquiries:create` and added a component regression test for read-only roles.
- Verification: TypeScript lint passed, production Vite build passed with the existing bundle-size advisory, and `git diff --check` passed. Vitest remains blocked before discovery by sandbox `spawn EPERM`.
- No live database operation, migration, deployment, commit, push, or credential change was performed.

## 2026-12-10 — Approval-binding regression gate

- Re-ran the full local release checks after binding outbound reply content to the approved draft.
- Backend: `50 passed, 3 skipped`; skipped cases remain the opt-in live PostgreSQL RLS/exclusion/audit checks.
- Frontend: `npm run lint` passed and `npm run build` passed with only the known single-bundle size advisory. `pip check`, Python compilation, offline Alembic SQL generation, and `git diff --check` passed.
- Frontend Vitest remains blocked before test discovery by the sandbox's Node child-process restriction (`spawn EPERM` in esbuild); it requires a normal Windows/CI runner.
- No live database operation, migration, deployment, commit, push, or credential change was performed.

