# API & Integrations Wiki

## Request & Worker Flow

```mermaid
sequenceDiagram
    participant Client as External Tool / MOM / UI
    participant API as FastAPI (/api/v1)
    participant DB as PostgreSQL + FileStore
    participant Worker as sage-worker
    participant Provider as AI Provider

    Client->>API: POST /integrations/mom/ingest
    API->>DB: Save raw file + TSVECTOR chunks + optional AnalysisRun
    Worker->>DB: Claim queued run (FOR UPDATE SKIP LOCKED)
    Worker->>Provider: Generate structured JSON
    Worker->>DB: Save AgentArtifact + Pending Approval
    Client->>API: POST /approvals/{id}/decide (approved)
    API->>DB: Advance run to next stage
    Client->>API: GET /projects/{id}/export?format=markdown
```

## Versioned REST Endpoints (`/api/v1`)

| Area | Endpoints | Purpose |
|---|---|---|
| Health | `GET /api/v1/health` | API and PostgreSQL connectivity status |
| Workspaces | `GET/POST /workspaces`, `GET/PATCH/DELETE /workspaces/{id}` | Workspace lifecycle |
| Clients | `GET/POST /clients`, `GET/POST /workspaces/{id}/clients`, `GET/PATCH/DELETE /clients/{id}` | Optional client folder management and reparenting |
| Projects | `GET/POST /projects`, `GET/POST /workspaces/{id}/projects`, `GET/PATCH/DELETE /projects/{id}`, `GET /projects/{id}/export` | Project lifecycle, reparenting, and JSON/Markdown export |
| Problems | `POST /problems` | Zero-friction problem intake (auto workspace/project + multi-file upload) |
| Sources | `GET/POST /projects/{id}/sources/manual`, `POST .../upload`, `GET .../search`, `GET/DELETE /sources/{id}` | Ingestion, deduplication, and full-text search |
| Models | `GET /models/providers`, `GET/POST /models`, `GET/PATCH/DELETE /models/{id}`, `POST .../health`, `GET .../discover`, `PUT /models/assignments/{agent}` | Multi-provider config, discovery, and per-agent assignment |
| Analyses | `GET/POST /projects/{id}/analyses`, `GET /analyses/{id}`, `GET /analyses/{id}/stream`, `POST .../cancel`, `POST .../rollback` | Run orchestration, live SSE updates, and stage rollback |
| Artifacts & Approvals | `GET /artifacts/{id}`, `GET /artifacts/{id}/export`, `POST .../revise`, `POST /approvals/{id}/decide` | Versioned revisions, JSON/Markdown export, and human gates |
| Integrations | `GET/POST /workspaces/{id}/integrations`, `GET/PATCH/DELETE /integrations/{id}`, `POST /integrations/mom/ingest` | Integration configs and MOM automation ingestion |

## MOM Integration & External Automation

MOM remains completely independent of SAGE. External tools or MOM exports can submit transcripts in two ways:

1. **Automated JSON/Markdown Endpoint:** Send `transcript_json` or `transcript_markdown` to `POST /api/v1/integrations/mom/ingest`. Omit `project_id` to auto-create a project in the target or Personal workspace, and set `start_analysis: true` to queue the Problem Analyst immediately.
2. **Multipart File Upload:** Upload `.json` (`mom_json`) or `.md` (`mom_markdown`) files to `POST /api/v1/projects/{project_id}/sources/upload` or `POST /api/v1/problems`.

## Exporting Artifacts & Projects

- **Single Artifact:** `GET /api/v1/artifacts/{artifact_id}/export?format=json` or `?format=markdown` (`text/markdown`).
- **Project Bundle:** `GET /api/v1/projects/{project_id}/export?format=json` or `?format=markdown` (includes project metadata and the latest artifact for each stage).
