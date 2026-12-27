# Models, Security, and Deployment Guide

## Model Configuration (16 GB CPU-Only Default)

On first startup, SAGE seeds a default CPU-friendly configuration using `qwen3:4b` on `http://localhost:11434` with an `8192`-token context window.

```mermaid
flowchart LR
    UI["Model Settings Page"]
    API["FastAPI (/api/v1/models)"]
    CFG["SQLite model_configurations"]
    OLL["Ollama Runtime (/api/tags, /api/chat, /api/pull)"]

    UI --> API
    API --> CFG
    API -->|"Live Health Check / Pull"| OLL
```

- **External vs Managed:** Select `external` when connecting to an already-running local Ollama instance, or `managed` when targeting a SAGE-managed container runtime.
- **Live Health Checks:** Connection status is never cached as stale state in SQLite; click **Check Health** on **Model Settings** to query `/api/tags` live.
- **Pull Model:** Click **Pull Model** to instruct the configured Ollama runtime to download and verify the model identifier.
- **Context Window Precedence:** The configured `context_window` always overrides any stale `num_ctx` value in `generation_params`.

## Network & Endpoint Security

- **Loopback by default:** `SAGE_HOST=127.0.0.1` allows local keyless usage. Binding to a non-loopback host (such as `0.0.0.0`) requires `SAGE_API_KEY` to be set unless `SAGE_ALLOW_UNAUTHENTICATED_REMOTE=true` is explicitly configured.
- **SSRF Allowlist:** Model endpoints must use `http` or `https` with a valid port and a host listed in `SAGE_ALLOWED_MODEL_HOSTS` (default: `localhost,127.0.0.1,::1,ollama`, plus the host from `SAGE_OLLAMA_ENDPOINT`).
- **Browser API Settings:** If you enable `SAGE_API_KEY` or run the API on a separate host, enter the API URL and Bearer key on **Application Settings** and click **Save & Test Connection**.
