# Getting Started with SAGE

## End-to-End Workflow

```mermaid
flowchart LR
    S1["1. New Problem (Floating Button): Description + Multi-File Upload"]
    S2["2. Automatic Personal Workspace & Project Creation"]
    S3["3. Problem Analyst -> Approval (/projects/[id])"]
    S4["4. Solution Architect -> Approval (/projects/[id])"]
    S5["5. Implementation Planner -> Export (/projects/[id])"]

    S1 --> S2 --> S3 --> S4 --> S5
```

## Running Locally

1. **Inference Provider:** Ensure a local runtime (Ollama, llama.cpp, LM Studio, or vLLM) is running or configure a cloud API (OpenAI, Anthropic, Google Gemini) or OpenAI-compatible endpoint in **Settings → AI Providers** (`/settings`).
2. **Backend API (`sage-api`):** Start FastAPI via `uv run uvicorn sage.api.app:create_app --factory --host 127.0.0.1 --port 8000`.
3. **Background Worker (`sage-worker`):** Start the sequential worker via `uv run python -m sage.worker.main`.
4. **Web Interface (`sage-ui`):** In `frontend/`, run `bun install` and `bun run dev` (proxies `/api` to `http://127.0.0.1:8000`).

## Using the Application

- **New Problem (Floating Action Button):** Click the bottom-right **New Problem** button from any page (except project detail) to describe a problem and/or drag and drop `.pdf`, `.docx`, `.md`, `.json`, or `.txt` files. SAGE automatically resolves or creates a `Personal` workspace, creates the project, ingests the evidence, and queues the Problem Analyst.
- **Workspace & Client Switcher:** Use the unified switcher at the bottom of the sidebar to switch workspaces or filter by client (with search when more than 7 clients exist).
- **Project Workspace (`/projects/[id]`):** Click any project row on **Dashboard** or **Projects** to track the 3-stage pipeline (`Problem Analysis -> Solution Design -> Implementation Plan`), inspect generated artifacts, compare solution alternatives, search or add evidence in the Evidence Drawer, and approve or request revisions at each human gate.
- **Administration & Settings:** **Workspaces** and **Clients** are under **Administration**, while **Settings** (`/settings`, housing **AI Providers** and **API & Connection**), the **Theme** toggle (dark/light), and the collapsible sidebar toggle live at the bottom of the sidebar.

## Logging & Production Mode

- **Backend (`structlog`):** Emits single-line structured JSON logs with automatic secret redaction. Set `SAGE_ENV=production` to enforce `ERROR`-only logging across `sage`, `uvicorn`, and `httpx` (`Settings.resolved_log_level()`).
- **Frontend (`pino`):** Logs client/API diagnostics via `pino` with secret redaction, automatically restricting output to `error` logs in production builds (`import.meta.env.PROD` / `NODE_ENV=production`).
- **User-Friendly UI Errors:** Network failures, HTTP status codes, and raw provider errors are translated into plain, actionable messages in the UI while technical details are recorded in logs.
