# SAGE — Architecture & Phase 0 Design Specification

## 1. Overview

SAGE is a local-first, plug-and-play AI problem-solving application that analyzes business problems, evaluates solution alternatives (SaaS, process changes, automation, custom software, infrastructure, or hybrids), and produces actionable implementation plans.

Core design principles:
- **Modular monolith** with strict boundaries between domain contracts, persistence, model providers, agent harness, services, API, worker, and UI.
- **Sequential execution by default** via a separate Python worker polling PostgreSQL (`FOR UPDATE SKIP LOCKED`), optimized for a 16 GB CPU-only laptop.
- **Human-in-the-loop gates** between major stages (`Problem Analyst` → `Approval` → `Solution Architect` → `Approval` → `Implementation Planner` → `Final Review`).
- **Source traceability** from extracted claims and recommendations back to ingested source chunks.

---

## 2. Module Boundaries & Package Architecture

```mermaid
flowchart TB
    UI["frontend (SvelteKit + TypeScript + Bun)"]
    API["sage.api (FastAPI /api/v1)"]
    SVC["sage.services (Application Core Managers)"]
    ING["sage.ingestion (Parsers & Chunker)"]
    HAR["sage.harness (Deterministic FSM & Context)"]
    AGT["sage.agents (Analyst, Architect, Planner)"]
    PRV["sage.providers (ModelProvider ABC & Ollama)"]
    WRK["sage.worker (Sequential Background Worker)"]
    STG["sage.storage (Repositories, FileStore, PostgreSQL + TSVECTOR)"]
    DOM["sage.domain (Pydantic v2 Contracts & Enums)"]
    CORE["sage.core (Config, Logging, Hashing, SecretResolver)"]

    UI --> API
    API --> SVC
    SVC --> ING
    SVC --> STG
    WRK --> HAR
    HAR --> AGT
    HAR --> PRV
    HAR --> STG
    ING --> STG
    AGT --> DOM
    SVC --> DOM
    API --> DOM
    STG --> DOM
    SVC --> CORE
    PRV --> CORE
```

- **Repository layout:** `pyproject.toml`, `.env.example`, `docs/architecture.md`, `docs/wiki/`, `deploy/` (`Containerfile.api`, `Containerfile.worker`, `Containerfile.ui`, `compose.yaml`), `src/sage/` (`core`, `domain`, `storage`, `ingestion`, `providers`, `harness`, `agents`, `services`, `api`, `worker`), `tests/`, and `frontend/` (SvelteKit 2 + Svelte 5 + TypeScript + Tailwind CSS v4 + shadcn-svelte `Dialog`/`Sheet` + `@lucide/svelte` + `zod` + `svelte-sonner` + Biome 2.x + Bun).

---

## 3. Normalized Database Design

The authoritative schema is defined in [001_initial.sql](../src/sage/storage/postgres/migrations/001_initial.sql) using compact PostgreSQL native column types (`UUID`, `BYTEA`, `BOOLEAN`, `TIMESTAMPTZ`, `ENUM`, `SMALLINT`, `JSONB`, and `TSVECTOR`).

### 3.1 Entity Relationships

```mermaid
erDiagram
    workspaces ||--o{ clients : owns
    workspaces ||--o{ projects : owns
    workspaces ||--o{ integration_configurations : configures
    clients ||--o{ projects : "scoped to (same workspace)"
    projects ||--o{ sources : contains
    sources ||--o{ source_chunks : "split into"
    source_chunks ||--|| source_chunks_fts : "indexed by (external content)"
    projects ||--o{ analysis_runs : executes
    model_configurations ||--o{ analysis_runs : "used by (nullable)"
    analysis_runs ||--o{ agent_executions : tracks
    agent_executions ||--o{ agent_artifacts : produces
    agent_executions ||--o{ agent_execution_inputs : consumes
    agent_artifacts ||--o{ agent_execution_inputs : "referenced as input"
    agent_artifacts ||--o{ agent_artifacts : "parent_artifact_id lineage"
    agent_artifacts ||--o{ approvals : "gated by"
    agent_artifacts ||--o{ decisions : records
```

### 3.2 Workspace & Client Isolation
- `projects.workspace_id` is always required (`NOT NULL`).
- `projects.client_id` is nullable for personal projects.
- `clients` defines a unique key on `(workspace_id, id)` and `projects` enforces a composite foreign key `(workspace_id, client_id)` referencing `clients(workspace_id, id)` with `ON DELETE CASCADE`, preventing cross-workspace client assignment at the database level.

### 3.3 Full-Text Search (`TSVECTOR` + `GIN`)
- `source_chunks.id` is a `BIGSERIAL` primary key with `SMALLINT` `chunk_index`.
- `source_chunks.content_tsv` is a `TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', content)) STORED` column indexed with `GIN` (`idx_source_chunks_tsv`), avoiding duplicate text tables or triggers.
- Full-text queries filter `sources.project_id` and rank matches via `ts_rank_cd` with `websearch_to_tsquery`.

### 3.4 Intentional Denormalizations & Snapshots

| Table / Column | Why It Is Retained |
|---|---|
| `agent_executions.model_snapshot_json` | Immutable historical snapshot of model configuration at execution time; preserves auditability if `model_configurations` changes or is deleted. |
| `source_chunks.token_estimate` | Precomputed token count for prompt context-window budgeting without re-tokenizing on every run. |
| `sources.content_hash` | SHA-256 digest enabling per-project deduplication without re-reading files from disk. |
| `agent_artifacts.content_json`, `schema_version` | Self-contained immutable versioned JSON payload for side-by-side diffs and backward-compatible schema evolution. |
| `*.metadata_json`, `config_json`, `generation_params_json`, `clarification_answers_json`, `alternatives_considered_json` | Genuinely flexible payloads whose structure varies by source parser, provider, or question set. |

---

## 4. Artifact Versioning & Approval Lifecycle

### 4.1 Artifact Versioning
- `agent_artifacts` enforces uniqueness on `(execution_id, artifact_type, version)` and links revisions via `parent_artifact_id` referencing `agent_artifacts(id)` with `ON DELETE NO ACTION`.
- **Agent generation:** Execution `E1` produces `version = 1` (`created_by = 'agent'`, `parent_artifact_id = NULL`).
- **User edit / revision:** Editing an artifact within `E1` inserts a new row with `execution_id = E1`, `version = 2`, `parent_artifact_id = v1.id`, `created_by = 'user'`, and marks `v1` as `superseded`.
- **Agent re-run / rollback:** A new execution `E2` produces `version = 1` under `E2` with `parent_artifact_id` pointing to the prior artifact, preserving full cross-execution lineage.

### 4.2 Approval Lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending : "Artifact enters approval gate"
    pending --> approved : "Human approves (decided_at set)"
    pending --> rejected : "Human rejects (decided_at set)"
    pending --> revision_requested : "Human requests changes (decided_at set)"
    pending --> superseded : "Artifact revised before decision"
    approved --> [*]
    rejected --> [*]
    revision_requested --> [*]
    superseded --> [*]
```

- **Multiple attempts, single active gate:** An artifact may have multiple historical approval rows, but **at most one `pending` approval per artifact** is permitted at any time, enforced by the partial unique index `idx_approvals_one_pending_per_artifact` in [001_initial.sql](../src/sage/storage/postgres/migrations/001_initial.sql).
- **Revision impact:** Creating a new artifact revision transitions any `pending` approval on the superseded artifact to `superseded` and creates a fresh `pending` approval for the new revision. Completed approvals (`approved`, `rejected`, `revision_requested`) remain immutable audit records.

---

## 5. Integration Secret Management

- **Never store secrets in PostgreSQL:** `integration_configurations.config_json` must never contain API keys, passwords, bearer tokens, or credentials.
- **Secret references only:** `integration_configurations.secret_ref` stores an opaque reference key (e.g., `sage/integrations/<id>/api_key` or `MOM_WEBHOOK_TOKEN`).
- **Resolution order (implemented in `sage.core.security.SecretResolver` in Phase 1):**
  1. **Container secrets:** `/run/secrets/<secret_ref>` (Podman/Compose `secrets:` mount).
  2. **Environment variables:** Environment variable matching `secret_ref` (or `SAGE_SECRET_<NORMALIZED_REF>`).
  3. **OS Keyring (local personal use):** Python `keyring` backend (GNOME Keyring / macOS Keychain / Windows Credential Manager) when a local keyring is available.
- **Container guidance:** Use Podman (`podman-compose` / `podman compose`) with OCI-compatible `Containerfile.*` and `compose.yaml` (also compatible with Docker Compose). Supply integration secrets via `podman secret` / Compose `secrets:` or `.env` / environment injection to `sage-api` and `sage-worker`. Never bake secrets into images or log resolved secret values.

---

## 6. Pydantic Data Contracts (Summary)

All agent output contracts include `schema_version` (default `"1.0"`) and `source_references` linking `source_id` (`str`) and `chunk_id` (`int`, matching `source_chunks.id`).

- **`ProblemBrief`**: `executive_summary`, `business_objectives`, `stakeholders`, `current_situation`, `identified_problems`, `functional_requirements`, `non_functional_requirements`, `constraints`, `assumptions`, `open_questions`, `contradictions_or_gaps`, `source_references`.
- **`SolutionDesign`**: `recommended_approach`, `alternative_approaches`, `comparison_criteria`, `trade_offs`, `architecture`, `technology_recommendations`, `risks`, `estimated_complexity`, `justification`, `source_references`.
- **`ImplementationPlan`**: `objectives`, `phases`, `tasks`, `dependencies`, `deliverables`, `acceptance_criteria`, `risks`, `estimates_and_confidence`, `prerequisites`, `source_references`.

---

## 7. Git Branching Workflow

- `main` is protected: never commit directly, reset, rebase, or force-push.
- Each phase (1–9) is developed on its dedicated `phase/XX-...` branch created from the latest approved `main`, verified with tests/lint/type-checks, committed, and held for user review before merging into `main`.
