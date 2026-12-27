-- ---------------------------------------------------------------------------
-- 002_multi_provider.sql — Multi-provider AI configurations & agent assignments
-- ---------------------------------------------------------------------------

PRAGMA foreign_keys = OFF;

CREATE TABLE model_configurations_new (
    id                     TEXT PRIMARY KEY NOT NULL,
    name                   TEXT NOT NULL UNIQUE,
    provider_type          TEXT NOT NULL
                           CHECK (provider_type IN (
                               'ollama',
                               'llamacpp',
                               'lmstudio',
                               'vllm',
                               'openai',
                               'anthropic',
                               'gemini',
                               'openai_compatible'
                           )),
    runtime_mode           TEXT NOT NULL
                           CHECK (runtime_mode IN ('external', 'managed')),
    endpoint               TEXT NOT NULL,
    model_identifier       TEXT NOT NULL,
    context_window         INTEGER NOT NULL CHECK (context_window > 0),
    generation_params_json TEXT NOT NULL DEFAULT '{}',
    secret_ref             TEXT,
    capabilities_json      TEXT NOT NULL DEFAULT '{}',
    provider_config_json   TEXT NOT NULL DEFAULT '{}',
    is_default             INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    created_at             TEXT NOT NULL,
    updated_at             TEXT NOT NULL
);

INSERT INTO model_configurations_new (
    id, name, provider_type, runtime_mode, endpoint, model_identifier,
    context_window, generation_params_json, is_default, created_at, updated_at
)
SELECT
    id, name, provider_type, runtime_mode, endpoint, model_identifier,
    context_window, generation_params_json, is_default, created_at, updated_at
FROM model_configurations;

DROP TABLE model_configurations;
ALTER TABLE model_configurations_new RENAME TO model_configurations;

CREATE UNIQUE INDEX idx_model_configurations_single_default
    ON model_configurations(is_default) WHERE is_default = 1;

CREATE TABLE agent_model_assignments (
    agent_name      TEXT PRIMARY KEY NOT NULL
                    CHECK (agent_name IN (
                        'problem_analyst',
                        'solution_architect',
                        'implementation_planner'
                    )),
    model_config_id TEXT NOT NULL REFERENCES model_configurations(id) ON DELETE CASCADE,
    updated_at      TEXT NOT NULL
);

PRAGMA foreign_keys = ON;
PRAGMA foreign_key_check;
