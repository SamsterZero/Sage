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
- Deleting a workspace unlinks its clients and projects (`ON DELETE SET NULL`) rather than destroying independent work.

## Managing Clients

- Clients can belong to a workspace or exist independently (`workspace_id: null`) via `GET/POST /api/v1/clients` or `/api/v1/workspaces/{id}/clients`.
- Navigate to **Clients** and select the target workspace from the **Workspace & Client** switcher at the bottom of the sidebar, then click **Add Client** to enter client names and engagement notes.
- Cross-workspace ownership is enforced at the service and API layers: a project in Workspace A cannot be linked to a client from Workspace B.

## Managing Projects

- Projects can belong to a workspace and/or client, or exist independently (`workspace_id: null`, `client_id: null`) via `GET/POST /api/v1/projects` or `/api/v1/workspaces/{id}/projects`, and can be reparented via `PATCH /api/v1/projects/{id}` and `PATCH /api/v1/clients/{id}`.
- Navigate to **Projects** and click **New Project** to open the project dialog, optionally link a client in the active workspace, and track status (`active`, `completed`, `archived`).
- Click any project row on **Projects** or **Dashboard** to open its **Project Workspace** at `/projects/[id]`.
