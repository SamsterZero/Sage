-- SAGE Initial Database Schema (Normalized v1)
-- Enforces strict foreign keys, workspace/client isolation,
-- controlled enum/boolean CHECK constraints, artifact versioning,
-- approval lifecycle invariants, and external-content FTS5 search.

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- 1. Workspaces, Clients, Projects
-- ---------------------------------------------------------------------------

CREATE TABLE workspaces (
    id          TEXT PRIMARY KEY NOT NULL,
    name        TEXT NOT NULL,
    slug        TEXT NOT NULL UNIQUE,
    is_personal INTEGER NOT NULL DEFAULT 0 CHECK (is_personal IN (0, 1)),
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE clients (
    id           TEXT PRIMARY KEY NOT NULL,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    name         TEXT NOT NULL,
    notes        TEXT,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    UNIQUE (workspace_id, id)
);
CREATE INDEX idx_clients_workspace_id ON clients(workspace_id);

CREATE TABLE projects (
    id           TEXT PRIMARY KEY NOT NULL,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    client_id    TEXT,
    name         TEXT NOT NULL,
    description  TEXT,
    status       TEXT NOT NULL DEFAULT 'active'
                 CHECK (status IN ('active', 'archived', 'completed')),
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    FOREIGN KEY (workspace_id, client_id)
        REFERENCES clients(workspace_id, id) ON DELETE CASCADE
);
CREATE INDEX idx_projects_workspace_id ON projects(workspace_id);
CREATE INDEX idx_projects_workspace_client ON projects(workspace_id, client_id);

-- ---------------------------------------------------------------------------
-- 2. Sources, Chunks, and External-Content FTS5
-- ---------------------------------------------------------------------------

CREATE TABLE sources (
    id                TEXT PRIMARY KEY NOT NULL,
    project_id        TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name              TEXT NOT NULL,
    source_type       TEXT NOT NULL
                      CHECK (source_type IN (
                          'manual',
                          'mom_json',
                          'mom_markdown',
                          'markdown',
                          'pdf',
                          'docx'
                      )),
    file_path         TEXT,
    content_hash      TEXT NOT NULL,
    processing_status TEXT NOT NULL DEFAULT 'pending'
                      CHECK (processing_status IN ('pending', 'processed', 'failed')),
    metadata_json     TEXT NOT NULL DEFAULT '{}',
    imported_at       TEXT NOT NULL,
    UNIQUE (project_id, content_hash)
);
CREATE INDEX idx_sources_project_id ON sources(project_id);

CREATE TABLE source_chunks (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id      TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    chunk_index    INTEGER NOT NULL CHECK (chunk_index >= 0),
    content        TEXT NOT NULL,
    location_json  TEXT NOT NULL DEFAULT '{}',
    token_estimate INTEGER NOT NULL DEFAULT 0 CHECK (token_estimate >= 0),
    UNIQUE (source_id, chunk_index)
);
CREATE INDEX idx_source_chunks_source_id ON source_chunks(source_id);

CREATE VIRTUAL TABLE source_chunks_fts USING fts5(
    content,
    content='source_chunks',
    content_rowid='id',
    tokenize='porter unicode61'
);

CREATE TRIGGER trg_source_chunks_ai AFTER INSERT ON source_chunks BEGIN
    INSERT INTO source_chunks_fts(rowid, content) VALUES (new.id, new.content);
END;

CREATE TRIGGER trg_source_chunks_ad AFTER DELETE ON source_chunks BEGIN
    INSERT INTO source_chunks_fts(source_chunks_fts, rowid, content)
    VALUES ('delete', old.id, old.content);
END;

CREATE TRIGGER trg_source_chunks_au AFTER UPDATE OF content ON source_chunks BEGIN
    INSERT INTO source_chunks_fts(source_chunks_fts, rowid, content)
    VALUES ('delete', old.id, old.content);
    INSERT INTO source_chunks_fts(rowid, content) VALUES (new.id, new.content);
END;

-- ---------------------------------------------------------------------------
-- 3. Model Configurations
-- ---------------------------------------------------------------------------

CREATE TABLE model_configurations (
    id                     TEXT PRIMARY KEY NOT NULL,
    name                   TEXT NOT NULL UNIQUE,
    provider_type          TEXT NOT NULL
                           CHECK (provider_type IN ('ollama', 'openai_compatible')),
    runtime_mode           TEXT NOT NULL
                           CHECK (runtime_mode IN ('external', 'managed')),
    endpoint               TEXT NOT NULL,
    model_identifier       TEXT NOT NULL,
    context_window         INTEGER NOT NULL CHECK (context_window > 0),
    generation_params_json TEXT NOT NULL DEFAULT '{}',
    is_default             INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    created_at             TEXT NOT NULL,
    updated_at             TEXT NOT NULL
);

CREATE UNIQUE INDEX idx_model_configurations_single_default
    ON model_configurations(is_default) WHERE is_default = 1;

-- ---------------------------------------------------------------------------
-- 4. Analysis Runs, Agent Executions, Normalized Inputs, and Artifacts
-- ---------------------------------------------------------------------------

CREATE TABLE analysis_runs (
    id              TEXT PRIMARY KEY NOT NULL,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    status          TEXT NOT NULL DEFAULT 'queued'
                    CHECK (status IN (
                        'queued',
                        'running',
                        'awaiting_approval',
                        'completed',
                        'failed',
                        'cancelled'
                    )),
    current_stage   TEXT NOT NULL DEFAULT 'problem_analysis'
                    CHECK (current_stage IN (
                        'problem_analysis',
                        'solution_design',
                        'implementation_plan',
                        'final_review'
                    )),
    auto_advance    INTEGER NOT NULL DEFAULT 0 CHECK (auto_advance IN (0, 1)),
    model_config_id TEXT REFERENCES model_configurations(id) ON DELETE SET NULL,
    error_message   TEXT,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);
CREATE INDEX idx_analysis_runs_project_status ON analysis_runs(project_id, status);
CREATE INDEX idx_analysis_runs_status_created ON analysis_runs(status, created_at);

CREATE TABLE agent_executions (
    id                  TEXT PRIMARY KEY NOT NULL,
    run_id              TEXT NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
    agent_name          TEXT NOT NULL
                        CHECK (agent_name IN (
                            'problem_analyst',
                            'solution_architect',
                            'implementation_planner'
                        )),
    stage               TEXT NOT NULL
                        CHECK (stage IN (
                            'problem_analysis',
                            'solution_design',
                            'implementation_plan'
                        )),
    attempt             INTEGER NOT NULL DEFAULT 1 CHECK (attempt >= 1),
    status              TEXT NOT NULL DEFAULT 'running'
                        CHECK (status IN (
                            'running',
                            'succeeded',
                            'failed',
                            'timed_out',
                            'cancelled'
                        )),
    model_snapshot_json TEXT NOT NULL,
    prompt_tokens       INTEGER CHECK (prompt_tokens IS NULL OR prompt_tokens >= 0),
    completion_tokens   INTEGER CHECK (completion_tokens IS NULL OR completion_tokens >= 0),
    duration_ms         INTEGER CHECK (duration_ms IS NULL OR duration_ms >= 0),
    error_message       TEXT,
    started_at          TEXT NOT NULL,
    finished_at         TEXT
);
CREATE INDEX idx_agent_executions_run_stage ON agent_executions(run_id, stage, attempt);

CREATE TABLE agent_artifacts (
    id                 TEXT PRIMARY KEY NOT NULL,
    execution_id       TEXT NOT NULL REFERENCES agent_executions(id) ON DELETE CASCADE,
    artifact_type      TEXT NOT NULL
                       CHECK (artifact_type IN (
                           'problem_brief',
                           'solution_design',
                           'implementation_plan'
                       )),
    version            INTEGER NOT NULL CHECK (version >= 1),
    parent_artifact_id TEXT REFERENCES agent_artifacts(id) ON DELETE NO ACTION,
    created_by         TEXT NOT NULL CHECK (created_by IN ('agent', 'user')),
    schema_version     TEXT NOT NULL,
    content_json       TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'draft'
                       CHECK (status IN (
                           'draft',
                           'pending_approval',
                           'approved',
                           'rejected',
                           'superseded'
                       )),
    created_at         TEXT NOT NULL,
    UNIQUE (execution_id, artifact_type, version)
);
CREATE INDEX idx_agent_artifacts_execution_id ON agent_artifacts(execution_id);
CREATE INDEX idx_agent_artifacts_parent_id ON agent_artifacts(parent_artifact_id);

CREATE TABLE agent_execution_inputs (
    execution_id TEXT NOT NULL REFERENCES agent_executions(id) ON DELETE CASCADE,
    artifact_id  TEXT NOT NULL REFERENCES agent_artifacts(id) ON DELETE CASCADE,
    PRIMARY KEY (execution_id, artifact_id)
);
CREATE INDEX idx_agent_execution_inputs_artifact_id ON agent_execution_inputs(artifact_id);

-- ---------------------------------------------------------------------------
-- 5. Approvals, Decisions, and Integrations
-- ---------------------------------------------------------------------------

CREATE TABLE approvals (
    id                         TEXT PRIMARY KEY NOT NULL,
    artifact_id                TEXT NOT NULL REFERENCES agent_artifacts(id) ON DELETE CASCADE,
    status                     TEXT NOT NULL DEFAULT 'pending'
                               CHECK (status IN (
                                   'pending',
                                   'approved',
                                   'rejected',
                                   'revision_requested',
                                   'superseded'
                               )),
    reviewer_notes             TEXT,
    clarification_answers_json TEXT NOT NULL DEFAULT '{}',
    decided_at                 TEXT,
    created_at                 TEXT NOT NULL
);
CREATE INDEX idx_approvals_artifact_status ON approvals(artifact_id, status);
CREATE UNIQUE INDEX idx_approvals_one_pending_per_artifact
    ON approvals(artifact_id) WHERE status = 'pending';

CREATE TABLE decisions (
    id                           TEXT PRIMARY KEY NOT NULL,
    artifact_id                  TEXT NOT NULL REFERENCES agent_artifacts(id) ON DELETE CASCADE,
    title                        TEXT NOT NULL,
    decision_type                TEXT NOT NULL
                                 CHECK (decision_type IN (
                                     'problem_brief_approval',
                                     'solution_selection',
                                     'implementation_plan_approval',
                                     'stage_rollback'
                                 )),
    selected_option              TEXT NOT NULL,
    alternatives_considered_json TEXT NOT NULL DEFAULT '[]',
    rationale                    TEXT NOT NULL,
    created_at                   TEXT NOT NULL
);
CREATE INDEX idx_decisions_artifact_id ON decisions(artifact_id);

CREATE TABLE integration_configurations (
    id               TEXT PRIMARY KEY NOT NULL,
    workspace_id     TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    name             TEXT NOT NULL,
    integration_type TEXT NOT NULL
                     CHECK (integration_type IN ('mom_import', 'webhook', 'export')),
    config_json      TEXT NOT NULL DEFAULT '{}',
    secret_ref       TEXT,
    is_enabled       INTEGER NOT NULL DEFAULT 1 CHECK (is_enabled IN (0, 1)),
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
);
CREATE INDEX idx_integration_configs_workspace_id
    ON integration_configurations(workspace_id);
