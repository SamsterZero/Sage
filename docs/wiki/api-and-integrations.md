# API & Integrations Wiki

## Request & Worker Flow

```mermaid
sequenceDiagram
    participant Client as External Tool / UI
    participant API as FastAPI (/api/v1)
    participant DB as SQLite + FileStore
    participant Worker as sage-worker
    participant Ollama as Ollama Runtime

    Client->>API: POST /projects/{id}/sources/upload
    API->>DB: Save raw file + FTS5 chunks
    Client->>API: POST /projects/{id}/analyses
    API->>DB: Queue AnalysisRun
    Worker->>DB: Claim queued run (BEGIN IMMEDIATE)
    Worker->>Ollama: Generate structured JSON
    Worker->>DB: Save AgentArtifact + Pending Approval
    Client->>API: POST /approvals/{id}/decide (approved)
    API->>DB: Advance run to next stage
```

## Versioned REST Endpoints (`/api/v1`)

| Area | Endpoints | Purpose |
|---|---|---|
| Health | `GET /api/v1/health` | API, SQLite, and `PRAGMA foreign_keys` status |
| Workspaces | `GET/POST /workspaces`, `GET/PATCH/DELETE /workspaces/{id}` | Workspace lifecycle |
| Clients | `GET/POST /workspaces/{id}/clients`, `GET/PATCH/DELETE /clients/{id}` | Client management within a workspace |
| Projects | `GET/POST /workspaces/{id}/projects`, `GET/PATCH/DELETE /projects/{id}` | Project lifecycle and client scoping |
| Sources | `GET/POST /projects/{id}/sources/manual`, `POST .../upload`, `GET .../search`, `GET/DELETE /sources/{id}` | Ingestion, deduplication, and FTS5 search |
| Models | `GET/POST /models`, `GET/PATCH/DELETE /models/{id}`, `POST .../health`, `POST .../pull` | Ollama runtime config and live health |
| Analyses | `GET/POST /projects/{id}/analyses`, `GET /analyses/{id}`, `POST .../cancel`, `POST .../rollback` | Run orchestration and stage rollback |
| Artifacts & Approvals | `GET /artifacts/{id}`, `POST .../revise`, `POST /approvals/{id}/decide` | Versioned revisions and human gates |

## MOM Integration

MOM remains completely independent of SAGE. Export meeting transcripts from MOM as JSON (`mom_json`) or Markdown (`mom_markdown`) and submit them via `POST /api/v1/projects/{project_id}/sources/upload` (or the **Sources** page in the UI).
