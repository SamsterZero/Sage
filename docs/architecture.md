# SAGE — Architecture & Phase 0 Design Specification

## 1. Overview

SAGE is a local-first, plug-and-play AI problem-solving application that analyzes business problems, evaluates solution alternatives (SaaS, process changes, automation, custom software, infrastructure, or hybrids), and produces actionable implementation plans.

Core design principles:
- **Modular monolith** with strict boundaries between domain contracts, persistence, model providers, agent harness, services, API, worker, and UI.
- **Sequential execution by default** via a separate Python worker polling SQLite, optimized for a 16 GB CPU-only laptop.
- **Human-in-the-loop gates** between major stages (`Problem Analyst → Approval → Solution Architect → Approval → Implementation Planner → Final Review`).
- **Source traceability** from extracted claims and recommendations back to ingested source chunks.

---

## 2. Module Boundaries & Directory Layout

```text
Sage/
├── pyproject.toml
├── .env.example
├── docs/
│   └── architecture.md
├── deploy/
│   ├── Containerfile.api
│   ├── Containerfile.worker
│   ├── Containerfile.ui
│   └── compose.yaml
├── src/sage/
│   ├── core/          # Config, structured logging, hashing, secret resolution, auth
│   ├── domain/        # Pydantic v2 entities, enums, and versioned agent contracts
│   ├── storage/       # Abstract repositories, FileStore, SQLite + FTS5 implementation
│   ├── ingestion/     # Source parsers (manual, MOM JSON/MD, MD, PDF, DOCX) & chunker
│   ├── providers/     # ModelProvider ABC + Ollama adapter (external & managed)
│   ├── harness/       # Deterministic FSM, retries/timeouts, Pydantic repair, context builder
│   ├── agents/        # ProblemAnalyst, SolutionArchitect, ImplementationPlanner
│   ├── services/      # Application core managers
│   ├── api/           # FastAPI app and versioned /api/v1 routers
│   └── worker/        # Standalone Python worker process
├── tests/
└── frontend/          # React + TypeScript + Vite UI
```

---

## 3. Normalized Database Design

The authoritative schema is defined in [001_initial.sql](file:///home/Samster/Projects/Python/Sage/src/sage/storage/sqlite/migrations/001_initial.sql).

### 3.1 Entity Relationships

```text
workspaces ──< clients ──< projects (also directly <── workspaces)
    │                         │
    │                         ├──< sources ──< source_chunks ── (FTS5 external content)
    │                         │
    │                         └──< analysis_runs ──< agent_executions ──< agent_artifacts
    │                                                     │                    │
    │                                                     └──< agent_execution_inputs >──┘
    │                                                                          ├──< approvals
    │                                                                          └──< decisions
    └──< integration_configurations

model_configurations ──< analysis_runs (ON DELETE SET NULL)
```

### 3.2 Workspace & Client Isolation
- `projects.workspace_id` is always required (`NOT NULL`).
- `projects.client_id` is nullable for personal projects.
- `clients` defines `UNIQUE (workspace_id, id)` and `projects` defines `FOREIGN KEY (workspace_id, client_id) REFERENCES clients(workspace_id, id) ON DELETE CASCADE`, preventing cross-workspace client assignment at the database level.

### 3.3 External-Content FTS5
- `source_chunks.id` is `INTEGER PRIMARY KEY AUTOINCREMENT`.
- `source_chunks_fts` uses `content='source_chunks'`, `content_rowid='id'`, indexing only `content`.
- `AFTER INSERT`, `AFTER DELETE`, and `AFTER UPDATE OF content` triggers keep the index synchronized.
- Full-text queries join `source_chunks_fts -> source_chunks -> sources` to filter by `sources.project_id`.

### 3.4 Intentional Denormalizations & Snapshots

| Table / Column | Why It Is Retained |
|---|---|
| `agent_executions.model_snapshot_json` | Immutable historical snapshot of model configuration at execution time; preserves auditability if `model_configurations` changes or is deleted. |
| `source_chunks.token_estimate` | Precomputed token count for prompt context-window budgeting without re-tokenizing on every run. |
| `sources.content_hash` | SHA-256 digest enabling `UNIQUE (project_id, content_hash)` deduplication without re-reading files from disk. |
| `agent_artifacts.content_json`, `schema_version` | Self-contained immutable versioned JSON payload for side-by-side diffs and backward-compatible schema evolution. |
| `*.metadata_json`, `config_json`, `generation_params_json`, `clarification_answers_json`, `alternatives_considered_json` | Genuinely flexible payloads whose structure varies by source parser, provider, or question set. |

---

## 4. Artifact Versioning & Approval Lifecycle

### 4.1 Artifact Versioning
- `agent_artifacts` enforces `UNIQUE (execution_id, artifact_type, version)` and links revisions via `parent_artifact_id REFERENCES agent_artifacts(id) ON DELETE RESTRICT`.
- **Agent generation:** Execution `E1` produces `version = 1` (`created_by = 'agent'`, `parent_artifact_id = NULL`).
- **User edit / revision:** Editing an artifact within `E1` inserts a new row with `execution_id = E1`, `version = 2`, `parent_artifact_id = v1.id`, `created_by = 'user'`, and marks `v1.status = 'superseded'`.
- **Agent re-run / rollback:** A new execution `E2` produces `version = 1` under `E2` with `parent_artifact_id` pointing to the prior artifact, preserving full cross-execution lineage.

### 4.2 Approval Lifecycle
- **Multiple attempts, single active gate:** An artifact may have multiple historical approval rows, but **at most one `pending` approval per artifact** is permitted at any time, enforced by:
  ```sql
  CREATE UNIQUE INDEX idx_approvals_one_pending_per_artifact
      ON approvals(artifact_id) WHERE status = 'pending';
  ```
- **State transitions:**
  - `pending`: Active gate awaiting human review (`decided_at IS NULL`).
  - `approved`: Human approved (`decided_at` set); harness may advance to the next stage.
  - `rejected`: Human rejected (`decided_at` set); run halts/fails unless revised.
  - `revision_requested`: Human requested changes with optional `reviewer_notes` and `clarification_answers_json` (`decided_at` set).
  - `superseded`: A `pending` approval on an artifact that was replaced by a newer revision before a decision was made (`decided_at` set to supersession time).
- **Revision impact:** Creating a new artifact revision transitions any `pending` approval on the superseded artifact to `superseded` and creates a fresh `pending` approval for the new revision. Completed approvals (`approved`, `rejected`, `revision_requested`) remain immutable audit records.

---

## 5. Integration Secret Management

- **Never store secrets in SQLite:** `integration_configurations.config_json` must never contain API keys, passwords, bearer tokens, or credentials.
- **Secret references only:** `integration_configurations.secret_ref` stores an opaque reference key (e.g., `sage/integrations/<id>/api_key` or `MOM_WEBHOOK_TOKEN`).
- **Resolution order (implemented in `sage.core.security.SecretResolver` in Phase 1):**
  1. **Container secrets:** `/run/secrets/<secret_ref>` (Podman/Compose `secrets:` mount).
  2. **Environment variables:** Environment variable matching `secret_ref` (or `SAGE_SECRET_<NORMALIZED_REF>`).
  3. **OS Keyring (local personal use):** Python `keyring` backend (GNOME Keyring / macOS Keychain / Windows Credential Manager) when a local keyring is available.
- **Container guidance:** Use Podman (`podman-compose` / `podman compose`) with OCI-compatible `Containerfile.*` and `compose.yaml` (also compatible with Docker Compose). Supply integration secrets via `podman secret` / Compose `secrets:` or `.env` / environment injection to `sage-api` and `sage-worker`. Never bake secrets into images or log resolved secret values.

---

## 6. Pydantic Data Contracts (Summary)

All agent output contracts include `schema_version: str = "1.0"` and `source_references: list[SourceReference]` where `SourceReference` links `source_id: str` and `chunk_id: int` (matching `source_chunks.id`).

- **`ProblemBrief`**: `executive_summary`, `business_objectives`, `stakeholders`, `current_situation`, `identified_problems`, `functional_requirements`, `non_functional_requirements`, `constraints`, `assumptions`, `open_questions`, `contradictions_or_gaps`, `source_references`.
- **`SolutionDesign`**: `recommended_approach`, `alternative_approaches`, `comparison_criteria`, `trade_offs`, `architecture`, `technology_recommendations`, `risks`, `estimated_complexity`, `justification`, `source_references`.
- **`ImplementationPlan`**: `objectives`, `phases`, `tasks`, `dependencies`, `deliverables`, `acceptance_criteria`, `risks`, `estimates_and_confidence`, `prerequisites`, `source_references`.

---

## 7. Git Branching Workflow

- `main` is protected: never commit directly, reset, rebase, or force-push.
- Each phase (1–9) is developed on its dedicated `phase/XX-...` branch created from the latest approved `main`, verified with tests/lint/type-checks, committed, and held for user review before merging into `main`.
