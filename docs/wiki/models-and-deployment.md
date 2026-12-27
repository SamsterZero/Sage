# AI Providers, Security, and Deployment Guide

## Multi-Provider Architecture

SAGE decouples agent orchestration from any single inference vendor. All three agents (`Problem Analyst`, `Solution Architect`, `Implementation Planner`) consume the same `ModelProvider` abstraction.

```mermaid
flowchart LR
    UI["Settings -> AI Providers (/settings)"]
    API["FastAPI (/api/v1/models)"]
    PG["PostgreSQL (model_configurations + agent_model_assignments)"]
    SEC["SecretResolver (/run/secrets, env, OS keyring)"]
    REG["Provider Registry"]

    LOCAL["Local: Ollama, llama.cpp, LM Studio, vLLM"]
    CLOUD["Cloud: OpenAI, Anthropic, Google Gemini"]
    GEN["Generic: OpenAI-Compatible Endpoints"]

    UI --> API
    API --> PG
    API --> SEC
    API --> REG
    REG --> LOCAL
    REG --> CLOUD
    REG --> GEN
```

### Supported Providers

| Category | Provider | Default Endpoint | Discovery | Pull | API Key |
|---|---|---|---|---|---|
| Local | Ollama (`ollama`) | `http://localhost:11434` | `/api/tags` | Yes (`/api/pull`) | Optional |
| Local | llama.cpp server (`llamacpp`) | `http://localhost:8080` | `/v1/models` | No | Optional |
| Local | LM Studio (`lmstudio`) | `http://localhost:1234` | `/v1/models` | No | Optional |
| Local | vLLM (`vllm`) | `http://localhost:8001` | `/v1/models` | No | Optional |
| Cloud | OpenAI (`openai`) | `https://api.openai.com` | `/v1/models` | No | Required |
| Cloud | Anthropic (`anthropic`) | `https://api.anthropic.com` | `/v1/models` | No | Required |
| Cloud | Google Gemini (`gemini`) | `https://generativelanguage.googleapis.com` | `/v1beta/models` | No | Required |
| Generic | OpenAI-Compatible (`openai_compatible`) | `http://localhost:8000` | `/v1/models` | No | Optional |

### Capabilities, Discovery & Manual Fallback

- **Capabilities:** Each provider exposes explicit flags for `text_generation`, `structured_json`, `tool_calling`, `streaming`, `embeddings`, `vision`, and `model_discovery`.
- **Live Connection Testing:** Connection status is never cached as stale state in PostgreSQL. **Test Connection** distinguishes unreachable endpoints (`connection`), invalid credentials (`authentication`), and missing models (`model_not_found`).
- **Manual Model Entry:** If a generic endpoint disables `/v1/models`, enter the model identifier manually; discovery is optional.
- **Per-Agent Assignment:** Assign distinct providers/models to `Problem Analyst`, `Solution Architect`, and `Implementation Planner`, or leave them on **Use Global Default**. Explicit run-level selections override agent assignments.
- **Fail-Fast Retries:** `HarnessRunner` retries malformed/validation responses, but does not waste attempts retrying non-retryable `authentication`, `connection`, or `model_not_found` errors.

## Docker & Podman Deployment Guidance

Docker and Podman are deployment environments, not inference providers. SAGE does not require or automatically manage user containers.

- **Full-Stack Compose (`deploy/compose.yaml`):** Defines `postgres` (`postgres:17-alpine` with `postgres_data`), `sage-api` (`deploy/Containerfile.api`, port `8000`), `sage-worker` (`deploy/Containerfile.worker`), and `sage-ui` (`deploy/Containerfile.ui` + `deploy/nginx.conf`, port `8080`, proxying `/api/` to `sage-api`) sharing `sage_data` at `/data` for uploaded files and artifacts. Run with `podman compose -f deploy/compose.yaml up --build` (or `docker compose`).
- **PostgreSQL Storage (`SAGE_DATABASE_URL`):** SAGE uses PostgreSQL exclusively with compact native column types (`UUID`, `BYTEA` for 32-byte SHA-256 hashes, `BOOLEAN`, `TIMESTAMPTZ`, `ENUM` types, `SMALLINT`, `JSONB`, and generated `TSVECTOR` + `GIN` search). Configure `SAGE_DATABASE_URL` (defaults to `postgresql://sage:sage@127.0.0.1:5432/sage` locally or `postgres:5432` in Compose).
- **Optional Local Ollama Service:** `deploy/compose.yaml` includes an opt-in `ollama` service under the `local-ollama` profile (`--profile local-ollama`); when enabling it without a host Ollama instance, set `SAGE_OLLAMA_ENDPOINT=http://ollama:11434` in `.env` (or configure `http://ollama:11434` in **Settings → AI Providers**). By default, `sage-api` and `sage-worker` target `host.containers.internal:11434` (permitted by Compose's default `SAGE_ALLOWED_MODEL_HOSTS` alongside `host.docker.internal`).
- **Environment & Auth:** Copy `.env.example` to `.env`. Container builds default `SAGE_ENV=production` (`ERROR`-only logs). Because `sage-api` binds `0.0.0.0` inside the container, set `SAGE_API_KEY` (or explicitly set `SAGE_ALLOW_UNAUTHENTICATED_REMOTE=true` for trusted local-only networks).
- **Container Secrets:** Mount API keys at `/run/secrets/<secret_ref>` or pass `SAGE_SECRET_<REF>` environment variables, then reference `<secret_ref>` in **AI Providers** or **Integrations** instead of storing plaintext keys in PostgreSQL.

## Network & Endpoint Security

- **Loopback by default:** `SAGE_HOST=127.0.0.1` allows local keyless usage. Binding to a non-loopback host requires `SAGE_API_KEY` unless `SAGE_ALLOW_UNAUTHENTICATED_REMOTE=true` is set.
- **SSRF Allowlist:** Custom self-hosted endpoints must use `http` or `https` with a valid port and a host listed in `SAGE_ALLOWED_MODEL_HOSTS` (default: `localhost,127.0.0.1,::1,ollama`). Official cloud hosts (`api.openai.com`, `api.anthropic.com`, `generativelanguage.googleapis.com`) are automatically permitted for their matching provider types.
- **Secret Redaction:** API keys are stored in the OS keyring (local) or resolved from `/run/secrets` / environment variables (containers) and are never returned in API responses or logs.

## Troubleshooting Connection Failures

- **Connection Refused / Timeout:** Verify the local runtime (Ollama, LM Studio, llama.cpp, vLLM) or container port is running and reachable from the SAGE API/worker host.
- **Authentication Failed (401/403):** Re-enter the API key in **AI Providers** or verify `secret_ref` matches your environment variable / `/run/secrets/` file.
- **Model Not Found (404):** Run **Discover** on the provider card to list available models, or pull the model locally (for Ollama).
