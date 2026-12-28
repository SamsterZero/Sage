# Analysis, Revisions, and Human Approval Guide

SAGE executes three specialized agents sequentially (`Problem Analyst` → `Solution Architect` → `Implementation Planner`) with human approval gates between stages.

## Stage & Approval Workflow

```mermaid
stateDiagram-v2
    [*] --> ProblemAnalysis : "Queue Run"
    ProblemAnalysis --> AwaitingApproval1 : "ProblemBrief v1"
    AwaitingApproval1 --> SolutionDesign : "Approve"
    AwaitingApproval1 --> ProblemAnalysis : "Request Revision / Rollback"
    SolutionDesign --> AwaitingApproval2 : "SolutionDesign v1"
    AwaitingApproval2 --> ImplementationPlan : "Approve"
    AwaitingApproval2 --> SolutionDesign : "Request Revision / Rollback"
    ImplementationPlan --> AwaitingApproval3 : "ImplementationPlan v1"
    AwaitingApproval3 --> Completed : "Approve (Final Review)"
```

## Starting an Analysis Run

1. Open **Analysis** in the sidebar and confirm the active project in the top bar.
2. Click **New Analysis Run** in the header to open the run-launch dialog.
3. Choose a **Model Configuration** (or leave on **Default Model**).
4. Keep **Auto-advance past approval gates** unchecked for human-in-the-loop review (recommended), or check it for unattended runs.
5. Click **Queue Analysis Run**. Ensure `sage-worker` is running to claim and execute queued stages.
6. While a run is `queued` or `running`, the workspace subscribes to live Server-Sent Events (`GET /api/v1/analyses/{run_id}/stream`) and updates run status, stage artifacts, approvals, and attempt metadata (including `effective_thinking_mode`) automatically without refreshing.

## Reviewing, Editing, and Comparing Artifacts

- **Three-Layer Artifact Model:**
  - **Structured JSON (System of record):** Stored in PostgreSQL `JSONB`, validated against Pydantic contracts, and used for agent-to-agent handoffs, versioning, and approval tracking.
  - **UI Formatted View (Primary experience):** Renders Problem Briefs (summary, stakeholders, numbered `FR`/`NFR` requirements, constraints, assumptions, open questions), Solution Designs (side-by-side **Solution Comparison** table, architecture, pros/cons, trade-offs, risks), and Implementation Plans (phases, tasks, acceptance criteria, estimates). Toggle **Raw JSON** anytime.
  - **Markdown Export (Documentation):** Click **Copy .md** or **Export .md** on any artifact (or export the full project bundle) for downloadable reports, GitHub, and Notion.
- **Source References & Grounding:** Every artifact displays the cited `source_name`, `chunk_id`, `location`, and `excerpt` from your project sources. Untrusted document and input text is isolated in `<untrusted_source_data>` delimiters, and `HarnessRunner` validates every generated `SourceReference` (`source_id`, `chunk_id`, `source_name`) against the supplied context chunks.
- **Edit & Save Revision:** Click **Edit & Save Revision** to modify the artifact JSON directly. Saving creates a new immutable version (`v2`, `v3`, ...) with `created_by: user`, marks the previous version `superseded`, and moves the active `pending` approval to the new version.
- **Compare Versions:** When multiple versions exist, select a prior version in **Compare against** to inspect field-by-field additions, removals, and changes.

## Approval Decisions & Stage Rollback

- **Approve & Continue:** Records an immutable `Decision` and queues the next stage (or completes the run after Implementation Plan).
- **Clarification Questions:** When `ProblemBrief` includes `open_questions`, fill in answers before approving or requesting revision; answers are passed automatically to downstream agents.
- **Request Revision:** Re-queues the current stage with your reviewer notes and clarification answers.
- **Reject:** Marks the artifact `rejected` and halts the run as `failed`.
- **Rollback:** Use **Rollback to Problem Analysis** to return to an earlier stage cleanly.

## Solution Comparison & Plan Export

- Use **Solution Design** (or the **Solution Design** stage tab in `/projects/[id]`) to compare the recommended approach (SaaS, process change, automation, custom software, infrastructure, or hybrid) side by side in the **Solution Comparison** table and pros/cons cards.
- Use **Implementation Plan** to review phases, tasks, acceptance criteria, and confidence-tagged estimates, and click **Copy .md**, **Export .md**, or **Export JSON** to save the report.
