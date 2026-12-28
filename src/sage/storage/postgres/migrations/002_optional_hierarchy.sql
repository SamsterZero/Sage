-- Make Workspace -> Client -> Project relationships optional organizational folders.
-- Clients can exist without a Workspace; Projects can exist independently of both.

ALTER TABLE clients
    DROP CONSTRAINT IF EXISTS clients_workspace_id_fkey,
    ALTER COLUMN workspace_id DROP NOT NULL,
    ADD CONSTRAINT clients_workspace_id_fkey
        FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE SET NULL;

ALTER TABLE projects
    DROP CONSTRAINT IF EXISTS projects_workspace_id_client_id_fkey,
    DROP CONSTRAINT IF EXISTS projects_workspace_id_fkey,
    ALTER COLUMN workspace_id DROP NOT NULL,
    ADD CONSTRAINT projects_workspace_id_fkey
        FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE SET NULL,
    ADD CONSTRAINT projects_client_id_fkey
        FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_projects_client_id
    ON projects(client_id) WHERE client_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_integration_configurations_workspace_id
    ON integration_configurations(workspace_id);
