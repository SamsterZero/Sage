# Changelog

All notable changes to SAGE are documented in this file.

## Unreleased

### Consolidated Code Review Remediation
- **Deployment & CI:** Restored optional `local-ollama` Compose profile (`deploy/compose.yaml`), commented out localhost `SAGE_OLLAMA_ENDPOINT` in `.env.example`, added dynamic Nginx DNS resolution (`deploy/nginx-resolver.sh`, `deploy/nginx.conf`), updated API `HEALTHCHECK` to probe `SAGE_PORT`, updated `seed_defaults` to sync persisted default Ollama endpoints, and replaced `dorny/paths-filter@v3` in `.github/workflows/ci.yaml` with `git diff` + `git fetch` fallback and mandatory PostgreSQL integration tests.
- **Agent Security:** Wrapped untrusted project metadata, source chunks, clarification answers, and reviewer notes in `<untrusted_source_data>` / `<source_chunk>` delimiters with tag neutralization (`src/sage/agents/prompts.py`), and added `validate_source_references` in `HarnessRunner` to reject fabricated or mismatched `source_id`/`chunk_id`/`source_name` citations.
- **Optional Hierarchy & Ownership:** Added migration `002_optional_hierarchy.sql` so `Workspace -> Client -> Project` are optional organizational folders (`ON DELETE SET NULL`), added top-level `/api/v1/clients` and `/api/v1/projects` endpoints with reparenting via `PATCH`, and enforced cross-workspace ownership validation in `ProjectService` and `IntegrationService.ingest_mom_transcript`.
- **PostgreSQL & Providers:** Added atomic `create_next_version` using `pg_advisory_xact_lock`, guaranteed `db.close()` on startup migration/seeding failure, restricted UI/runner `thinking_mode` controls to `ollama` (recording `effective_thinking_mode: "unsupported"` for other providers), and removed duplicate API-key checks and outdated SQLite references.

### Live Streaming & Thinking Mode Controls
- Added `GET /api/v1/analyses/{run_id}/stream` Server-Sent Events (SSE) endpoint (`src/sage/api/v1/analyses.py`) and `streamAnalysis` client subscription (`frontend/src/lib/api.ts`, `frontend/src/routes/projects/[id]/+page.svelte`) for automatic live updates during `queued`/`running` runs.
- Exposed three-state **Thinking Mode** (`Auto`, `Enabled`, `Disabled`) in **Settings → AI Providers** (`AIProvidersSection.svelte`, `OllamaProvider`) and recorded `thinking_mode` + `effective_thinking_mode` in `AgentExecution.model_snapshot` (`HarnessRunner`) and the run attempts table.

### Artifact UI, Performance & Compose Hardening
- Added `ArtifactContentView.svelte` and updated `ArtifactPanel.svelte` + `api.ts` for structured UI rendering of `ProblemBrief`, `SolutionDesign` (with side-by-side **Solution Comparison** table), and `ImplementationPlan`, plus **Raw JSON / Formatted View** toggle and **Copy .md** / **Export .md** actions.
- Improved agent prompt quality (`prompts.py`, `problem_analyst.py`, `solution_architect.py`, `implementation_planner.py`), cached compact JSON schemas (`separators=(",", ":")`), added bulk PostgreSQL `executemany` inserts (`PostgresSourceRepository`, `PostgresAgentExecutionRepository`), reused persistent `httpx.Client` in `OllamaProvider`, disabled `think` tokens on structured JSON for `qwen3`/`deepseek-r1`, and increased `LLMRequest.timeout_seconds` to `600.0`.
- Updated `deploy/compose.yaml` to load root `.env` via `env_file`, start `ollama` by default (`cpus: "2.0"`, `OLLAMA_KV_CACHE_TYPE=q8_0`, `http://ollama:11434`), and bind host ports to `127.0.0.1`; added `ProviderError` 502 handler in `app.py` and clear `NoKeyringError` handling in `SecretResolver`.

### PostgreSQL Storage Backend
- Added `psycopg` + `psycopg-pool` PostgreSQL storage backend (`src/sage/storage/postgres/`) using compact native column types (`UUID`, `BYTEA` for 32-byte SHA-256 hashes, `BOOLEAN`, `TIMESTAMPTZ`, 16 PostgreSQL `ENUM` types, `SMALLINT`, `JSONB`, and generated `TSVECTOR` + `GIN` full-text search) plus `FOR UPDATE SKIP LOCKED` worker claiming.
- Added `src/sage/storage/factory.py` (`create_database_manager`, `create_repositories`) and `SAGE_DATABASE_URL` in `Settings`, wired into `sage-api`, `sage-worker`, `/api/v1/health`, `deploy/compose.yaml` (`postgres:17-alpine`), and `.env.example` (PostgreSQL is the sole database backend).

### Phase 8 — Containerization (Podman / OCI)
- Added multi-stage OCI Containerfiles (`deploy/Containerfile.api`, `deploy/Containerfile.worker`, `deploy/Containerfile.ui`) running non-root with healthchecks and `deploy/nginx.conf` (`/api/` reverse proxy + static SPA fallback).
- Added `deploy/compose.yaml` (Podman Compose / Docker Compose compatible) orchestrating `sage-api`, `sage-worker`, `sage-ui`, shared `sage_data` volume, and an opt-in `local-ollama` profile.
- Added `.containerignore`, `.env.example`, unit validation in `tests/unit/test_deploy_configs.py`, and updated `docs/wiki/models-and-deployment.md`.

### Phase 7 — API and Integrations
- Added `ExportService` and `GET /api/v1/artifacts/{id}/export` + `GET /api/v1/projects/{id}/export` supporting `json` and `markdown` formats.
- Added `IntegrationService` and `/api/v1/workspaces/{id}/integrations`, `/api/v1/integrations/{id}`, and `POST /api/v1/integrations/mom/ingest` for MOM JSON/Markdown automation with secret-ref redaction and deduplication.
- Added integration tests for integration CRUD, secret redaction, MOM automation, and JSON/Markdown exports, and updated `docs/wiki/api-and-integrations.md`.

### Observability, Error Handling & CI
- Migrated backend structured JSON logging (`src/sage/core/logging.py`) to `structlog` with recursive secret redaction and enforced `ERROR`-only logging when `SAGE_ENV` is `production` or `prod`.
- Added `pino` (`frontend/src/lib/logger.ts`) for frontend logging (restricted to `error` logs in production with secret redaction) and centralized user-friendly UI error formatting (`frontend/src/lib/errors.ts`).
- Updated `.github/workflows/ci.yaml` with `dorny/paths-filter@v3` change detection (`backend` vs `frontend`) and a `ci-summary` gate, and updated `.gitignore` for Python/uv, Bun/Vite, env, and IDE artifacts.

### Multi-Provider AI Inference Architecture
- Added database migration `002_multi_provider.sql` expanding `model_configurations` (`provider_type`, `secret_ref`, `capabilities_json`, `provider_config_json`) and adding `agent_model_assignments`.
- Implemented provider adapters (`OllamaProvider`, `OpenAICompatibleProvider` for OpenAI / llama.cpp / LM Studio / vLLM / generic endpoints, `AnthropicProvider`, and `GeminiProvider`) with explicit `ProviderCapabilities` and `ProviderError` retryability classification.
- Updated `ModelService`, `/api/v1/models` (`/providers`, `/{id}/discover`, `/assignments`), `SageWorker`, and `HarnessRunner` for per-agent model assignment, secret-ref API key storage, and fail-fast handling on authentication/connection errors.
- Integrated **AI Providers** and **API & Connection** into tabbed **Settings** (`/settings`, with `/models` redirecting cleanly), moved **Settings** and the **Theme** icon button (dark/light mode) to the bottom of a collapsible icons-only sidebar, and moved the project detail workspace to `/projects/[id]`.
- Replaced the top app bar with a unified **Workspace & Problem** popover switcher at the bottom of the sidebar (with keyboard navigation and search above 7 problems), moved **New Problem** to a bottom-right floating action button, extracted `NewProjectDialog`, and cleaned up the **Dashboard** and **Projects** tables.

### Phase 6 — Web Interface (SvelteKit + TypeScript + Bun)
- Built SvelteKit 2 + Svelte 5 + TypeScript UI (`frontend/`) with Bun, Tailwind CSS v4, shadcn-svelte primitives (`Button`, `Badge`, `Card`, `Dialog`, `Sheet`), `@lucide/svelte` icons, `zod` schema validation, `svelte-sonner` toasts, and `ui-ux-pro-max` Teal/slate design tokens.
- Added problem-first intake (`POST /api/v1/problems` via `ProblemService` and `/new`) that automatically resolves or creates a `Personal` workspace, creates the project, ingests manual descriptions and multi-file uploads (PDF, DOCX, Markdown, JSON, Plain Text) with duplicate/error reporting, and queues analysis without manual setup friction.
- Built the central 3-stage Problem Workspace (`/workspace`) uniting `Problem Analysis -> Solution Design -> Implementation Plan`, artifact review/comparison/export, human approval gates, and a slide-over Evidence Drawer with FTS5 search and drag-and-drop upload, while moving Workspaces, Clients, and Settings into secondary navigation.
- Added artifact version selector, field-level JSON diff viewer, inline revision editor, and source reference viewer.
- Added Biome 2.x (`lint`, `format`, `format:check`) to `frontend/` and `.github/workflows/ci.yaml`.
- Added configurable `SAGE_CORS_ORIGINS` middleware and `frontend-checks` CI job.
- Added `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `SUPPORT.md`, GitHub templates, `CODEOWNERS`, Dependabot, and `docs/wiki/` guides.

### Phase 5 — Three Agents
- Implemented `ProblemAnalystAgent`, `SolutionArchitectAgent`, and `ImplementationPlannerAgent` with strict anti-hallucination grounding and source chunk traceability.
- Wired `default_agents()` into `SageWorker`.

### Phase 4 — Agent Harness & Worker
- Implemented normalized workflow repositories (`analysis_runs`, `agent_executions`, `agent_execution_inputs`, `agent_artifacts`, `approvals`, `decisions`).
- Implemented `HarnessRunner` (JSON extraction, Pydantic validation, retry-with-repair, approval gating), `ContextBuilder`, `SageWorker`, and `/api/v1` analysis/artifact/approval endpoints.

### Phase 3 — Model Provider
- Implemented `ModelProvider` protocol, `OllamaProvider` (external and managed runtimes, runtime health checks, model pull), `/api/v1/models` endpoints, SSRF host allowlist, non-loopback auth guard, and strict Pyright checks.

### Phase 2 — Source Ingestion
- Implemented parsers for manual text, Markdown, MOM Markdown, MOM JSON, PDF, and DOCX with bounded chunking and external-content SQLite FTS5 search.

### Phase 1 — Application Foundation
- Initialized Python project with `uv`, Pydantic settings, structured JSON logging with secret redaction, `SecretResolver`, `FileStore`, SQLite migration runner, and `/api/v1` workspace/client/project endpoints.

### Phase 0 — Architecture & Normalized Schema
- Designed normalized SQLite schema (`001_initial.sql`), approval lifecycle, secret management, and Podman-first containerization architecture.
