# Getting Started with SAGE

## End-to-End Workflow

```mermaid
flowchart LR
    S1["1. New Problem (Floating Button): Description + Multi-File Upload"]
    S2["2. Automatic Personal Workspace & Project Creation"]
    S3["3. Problem Analyst -> Approval (/workspace)"]
    S4["4. Solution Architect -> Approval (/workspace)"]
    S5["5. Implementation Planner -> Export (/workspace)"]

    S1 --> S2 --> S3 --> S4 --> S5
```

## Running Locally

1. **Inference Provider:** Ensure a local runtime (Ollama, llama.cpp, LM Studio, or vLLM) is running or configure a cloud API (OpenAI, Anthropic, Google Gemini) or OpenAI-compatible endpoint in **AI Providers**.
2. **Backend API (`sage-api`):** Start FastAPI via `uv run uvicorn sage.api.app:create_app --factory --host 127.0.0.1 --port 8000`.
3. **Background Worker (`sage-worker`):** Start the sequential worker via `uv run python -m sage.worker.main`.
4. **Web Interface (`sage-ui`):** In `frontend/`, run `bun install` and `bun run dev` (proxies `/api` to `http://127.0.0.1:8000`).

## Using the Application

- **New Problem (Floating Action Button):** Click the bottom-right **New Problem** button from any page to describe a problem and/or drag and drop `.pdf`, `.docx`, `.md`, `.json`, or `.txt` files. SAGE automatically resolves or creates a `Personal` workspace, creates the project, ingests the evidence, and queues the Problem Analyst.
- **Workspace & Problem Switcher:** Use the unified switcher at the bottom of the sidebar to switch workspaces or jump between problems (with search when more than 7 problems exist).
- **Problem Workspace (`/workspace`):** Track the 3-stage pipeline (`Problem Analysis -> Solution Design -> Implementation Plan`), inspect generated artifacts, compare solution alternatives, search or add evidence in the Evidence Drawer, and approve or request revisions at each human gate.
- **Administration:** Workspaces, Clients, **AI Providers**, and Application Settings are available in secondary navigation for optional organization and runtime tuning.
