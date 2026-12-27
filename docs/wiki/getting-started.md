# Getting Started with SAGE

## End-to-End Workflow

```mermaid
flowchart LR
    S1["1. Select Workspace & Project"]
    S2["2. Ingest Sources / MOM Transcripts"]
    S3["3. Problem Analyst -> Approval"]
    S4["4. Solution Architect -> Approval"]
    S5["5. Implementation Planner -> Export"]

    S1 --> S2 --> S3 --> S4 --> S5
```

## Running Locally

1. **Ollama Runtime:** Ensure Ollama is running locally (default `http://localhost:11434`) with `qwen3:4b` pulled, or configure an external endpoint in **Model Settings**.
2. **Backend API (`sage-api`):** Start FastAPI via `uv run uvicorn sage.api.app:create_app --factory --host 127.0.0.1 --port 8000`.
3. **Background Worker (`sage-worker`):** Start the sequential worker via `uv run python -m sage.worker.main`.
4. **Web Interface (`sage-ui`):** In `frontend/`, run `bun install` and `bun run dev` (proxies `/api` to `http://127.0.0.1:8000`).

## Using the Application

- **Workspaces & Clients:** SAGE seeds a `Personal` workspace automatically. Create additional workspaces and clients for freelance engagements.
- **Sources:** Enter manual problem descriptions or upload `.json` (MOM), `.md`, `.pdf`, or `.docx` files. Use FTS5 search to verify extracted chunks.
- **Human Review:** After each agent stage completes, inspect the generated artifact, view source references, edit a revision if needed, answer clarification questions, and click **Approve & Continue** (or **Request Revision** / **Reject**).
