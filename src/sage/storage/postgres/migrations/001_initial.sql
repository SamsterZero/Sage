-- SAGE PostgreSQL Schema (Normalized v1)
-- Minimizes row and index footprint using native PostgreSQL types:
--   UUID (16B), BYTEA (32B SHA-256), BOOLEAN (1B), TIMESTAMPTZ (8B),
--   ENUMs (4B), SMALLINT (2B), JSONB, and generated TSVECTOR + GIN.

-- ---------------------------------------------------------------------------
-- 1. Compact Enum Types (4-byte OIDs vs variable-length TEXT)
-- ---------------------------------------------------------------------------

CREATE TYPE project_status AS ENUM ('active', 'archived', 'completed');
CREATE TYPE source_type AS ENUM (
    'manual', 'mom_json', 'mom_markdown', 'markdown', 'pdf', 'docx'
);
CREATE TYPE processing_status AS ENUM ('pending', 'processed', 'failed');
CREATE TYPE provider_type AS ENUM (
    'ollama', 'llamacpp', 'lmstudio', 'vllm',
    'openai', 'anthropic', 'gemini', 'openai_compatible'
);
CREATE TYPE runtime_mode AS ENUM ('external', 'managed');
CREATE TYPE run_status AS ENUM (
    'queued', 'running', 'awaiting_approval', 'completed', 'failed', 'cancelled'
);
CREATE TYPE analysis_stage AS ENUM (
    'problem_analysis', 'solution_design', 'implementation_plan', 'final_review'
);
CREATE TYPE agent_name AS ENUM (
    'problem_analyst', 'solution_architect', 'implementation_planner'
);
CREATE TYPE execution_stage AS ENUM (
    'problem_analysis', 'solution_design', 'implementation_plan'
);
CREATE TYPE execution_status AS ENUM (
    'running', 'succeeded', 'failed', 'timed_out', 'cancelled'
);
CREATE TYPE artifact_type AS ENUM (
    'problem_brief', 'solution_design', 'implementation_plan'
);
CREATE TYPE created_by_kind AS ENUM ('agent', 'user');
CREATE TYPE artifact_status AS ENUM (
    'draft', 'pending_approval', 'approved', 'rejected', 'superseded'
);
CREATE TYPE approval_status AS ENUM (
    'pending', 'approved', 'rejected', 'revision_requested', 'superseded'
);
CREATE TYPE decision_type AS ENUM (
    'problem_brief_approval',
    'solution_selection',
    'implementation_plan_approval',
    'stage_rollback'
);
CREATE TYPE integration_type AS ENUM ('mom_import', 'webhook', 'export');

-- ---------------------------------------------------------------------------
-- 2. Workspaces, Clients, Projects
-- ---------------------------------------------------------------------------

CREATE TABLE workspaces (
    id          UUID PRIMARY KEY,
    name        VARCHAR(120) NOT NULL,
    slug        VARCHAR(120) NOT NULL UNIQUE,
    is_personal BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE clients (
    id           UUID PRIMARY KEY,
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    name         VARCHAR(120) NOT NULL,
    notes        TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (workspace_id, id)
);
CREATE INDEX idx_clients_workspace_id ON clients(workspace_id);

CREATE TABLE projects (
    id           UUID PRIMARY KEY,
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    client_id    UUID,
    name         VARCHAR(160) NOT NULL,
    description  TEXT,
    status       project_status NOT NULL DEFAULT 'active',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    FOREIGN KEY (workspace_id, client_id)
        REFERENCES clients(workspace_id, id) ON DELETE CASCADE
);
CREATE INDEX idx_projects_workspace_id ON projects(workspace_id);
CREATE INDEX idx_projects_workspace_client ON projects(workspace_id, client_id);

-- ---------------------------------------------------------------------------
-- 3. Sources, Chunks, and Native TSVECTOR + GIN Search
-- ---------------------------------------------------------------------------

CREATE TABLE sources (
    id                UUID PRIMARY KEY,
    project_id        UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name              VARCHAR(255) NOT NULL,
    source_type       source_type NOT NULL,
    file_path         TEXT,
    content_hash      BYTEA NOT NULL CHECK (octet_length(content_hash) = 32),
    processing_status processing_status NOT NULL DEFAULT 'pending',
    metadata_json     JSONB NOT NULL DEFAULT '{}'::jsonb,
    imported_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (project_id, content_hash)
);
CREATE INDEX idx_sources_project_id ON sources(project_id);

CREATE TABLE source_chunks (
    id             BIGSERIAL PRIMARY KEY,
    source_id      UUID NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    chunk_index    SMALLINT NOT NULL CHECK (chunk_index >= 0),
    content        TEXT NOT NULL,
    content_tsv    TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    location_json  JSONB NOT NULL DEFAULT '{}'::jsonb,
    token_estimate INTEGER NOT NULL DEFAULT 0 CHECK (token_estimate >= 0),
    UNIQUE (source_id, chunk_index)
);
CREATE INDEX idx_source_chunks_source_id ON source_chunks(source_id);
CREATE INDEX idx_source_chunks_tsv ON source_chunks USING GIN(content_tsv);

-- ---------------------------------------------------------------------------
-- 4. Model Configurations & Agent Assignments
-- ---------------------------------------------------------------------------

CREATE TABLE model_configurations (
    id                     UUID PRIMARY KEY,
    name                   VARCHAR(120) NOT NULL UNIQUE,
    provider_type          provider_type NOT NULL,
    runtime_mode           runtime_mode NOT NULL,
    endpoint               TEXT NOT NULL,
    model_identifier       VARCHAR(255) NOT NULL,
    context_window         INTEGER NOT NULL CHECK (context_window > 0),
    generation_params_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    secret_ref             VARCHAR(255),
    capabilities_json      JSONB NOT NULL DEFAULT '{}'::jsonb,
    provider_config_json   JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_default             BOOLEAN NOT NULL DEFAULT FALSE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX idx_model_configurations_single_default
    ON model_configurations(is_default) WHERE is_default = TRUE;

CREATE TABLE agent_model_assignments (
    agent_name      agent_name PRIMARY KEY,
    model_config_id UUID NOT NULL REFERENCES model_configurations(id) ON DELETE CASCADE,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- 5. Analysis Runs, Agent Executions, Normalized Inputs, and Artifacts
-- ---------------------------------------------------------------------------

CREATE TABLE analysis_runs (
    id              UUID PRIMARY KEY,
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    status          run_status NOT NULL DEFAULT 'queued',
    current_stage   analysis_stage NOT NULL DEFAULT 'problem_analysis',
    auto_advance    BOOLEAN NOT NULL DEFAULT FALSE,
    model_config_id UUID REFERENCES model_configurations(id) ON DELETE SET NULL,
    error_message   TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_analysis_runs_project_status ON analysis_runs(project_id, status);
CREATE INDEX idx_analysis_runs_status_created ON analysis_runs(status, created_at);

CREATE TABLE agent_executions (
    id                  UUID PRIMARY KEY,
    run_id              UUID NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
    agent_name          agent_name NOT NULL,
    stage               execution_stage NOT NULL,
    attempt             SMALLINT NOT NULL DEFAULT 1 CHECK (attempt >= 1),
    status              execution_status NOT NULL DEFAULT 'running',
    model_snapshot_json JSONB NOT NULL,
    prompt_tokens       INTEGER CHECK (prompt_tokens IS NULL OR prompt_tokens >= 0),
    completion_tokens   INTEGER CHECK (completion_tokens IS NULL OR completion_tokens >= 0),
    duration_ms         INTEGER CHECK (duration_ms IS NULL OR duration_ms >= 0),
    error_message       TEXT,
    started_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at         TIMESTAMPTZ
);
CREATE INDEX idx_agent_executions_run_stage ON agent_executions(run_id, stage, attempt);

CREATE TABLE agent_artifacts (
    id                 UUID PRIMARY KEY,
    execution_id       UUID NOT NULL REFERENCES agent_executions(id) ON DELETE CASCADE,
    artifact_type      artifact_type NOT NULL,
    version            SMALLINT NOT NULL CHECK (version >= 1),
    parent_artifact_id UUID REFERENCES agent_artifacts(id) ON DELETE NO ACTION,
    created_by         created_by_kind NOT NULL,
    schema_version     VARCHAR(16) NOT NULL,
    content_json       JSONB NOT NULL,
    status             artifact_status NOT NULL DEFAULT 'draft',
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (execution_id, artifact_type, version)
);
CREATE INDEX idx_agent_artifacts_execution_id ON agent_artifacts(execution_id);
CREATE INDEX idx_agent_artifacts_parent_id ON agent_artifacts(parent_artifact_id);

CREATE TABLE agent_execution_inputs (
    execution_id UUID NOT NULL REFERENCES agent_executions(id) ON DELETE CASCADE,
    artifact_id  UUID NOT NULL REFERENCES agent_artifacts(id) ON DELETE CASCADE,
    PRIMARY KEY (execution_id, artifact_id)
);
CREATE INDEX idx_agent_execution_inputs_artifact_id ON agent_execution_inputs(artifact_id);

-- ---------------------------------------------------------------------------
-- 6. Approvals, Decisions, and Integrations
-- ---------------------------------------------------------------------------

CREATE TABLE approvals (
    id                         UUID PRIMARY KEY,
    artifact_id                UUID NOT NULL REFERENCES agent_artifacts(id) ON DELETE CASCADE,
    status                     approval_status NOT NULL DEFAULT 'pending',
    reviewer_notes             TEXT,
    clarification_answers_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    decided_at                 TIMESTAMPTZ,
    created_at                 TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_approvals_artifact_status ON approvals(artifact_id, status);
CREATE UNIQUE INDEX idx_approvals_one_pending_per_artifact
    ON approvals(artifact_id) WHERE status = 'pending';

CREATE TABLE decisions (
    id                           UUID PRIMARY KEY,
    artifact_id                  UUID NOT NULL REFERENCES agent_artifacts(id) ON DELETE CASCADE,
    title                        VARCHAR(255) NOT NULL,
    decision_type                decision_type NOT NULL,
    selected_option              TEXT NOT NULL,
    alternatives_considered_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    rationale                    TEXT NOT NULL,
    created_at                   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_decisions_artifact_id ON decisions(artifact_id);

CREATE TABLE integration_configurations (
    id               UUID PRIMARY KEY,
    workspace_id     UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    name             VARCHAR(120) NOT NULL,
    integration_type integration_type NOT NULL,
    config_json      JSONB NOT NULL DEFAULT '{}'::jsonb,
    secret_ref       VARCHAR(255),
    is_enabled       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_integration_configs_workspace_id
    ON integration_configurations(workspace_id);
