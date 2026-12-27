# Workspaces, Clients, and Projects Guide

SAGE separates work into **Workspaces**, **Clients**, and **Projects** so personal problem-solving and freelance client engagements never mix.

## Ownership Hierarchy

```mermaid
flowchart TB
    WS["Workspace (Personal or Consulting)"]
    CL["Client (Scoped to Workspace)"]
    PR1["Personal Project (client_id = null)"]
    PR2["Client Project (workspace_id + client_id)"]
    SRC["Sources, Analyses, Artifacts"]

    WS --> CL
    WS --> PR1
    CL --> PR2
    PR1 --> SRC
    PR2 --> SRC
```

## Using Workspaces

- **Personal Workspace:** Created automatically on first startup (`slug: personal`). Ideal for internal workflows, personal tools, or quick evaluations.
- **Additional Workspaces:** Click **New Workspace** on the **Workspaces** page to open the creation dialog (for example, `Consulting` or `Client Engagements`).
- Deleting a non-personal workspace cascades to its clients, projects, sources, and analysis runs.

## Managing Clients

- Navigate to **Clients** and select the target workspace from the **Workspace & Problem** switcher at the bottom of the sidebar.
- Click **Add Client** to open the client dialog and enter client names and engagement notes.
- Client ownership is enforced at the database level: a project in Workspace A cannot be linked to a client from Workspace B.

## Managing Projects

- Navigate to **Projects** and click **New Project** to open the project dialog, optionally link a client in the active workspace, and track status (`active`, `completed`, `archived`).
- Use the **Project** selector in the sticky top bar to switch the active project across Dashboard, Sources, Analysis, Solution Design, and Implementation Plan.
