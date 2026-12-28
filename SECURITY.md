# Security Policy

## Local-First Security Model

SAGE is designed as a local-first application that can also be deployed for individual freelance clients in isolated instances.

### Network & Authentication
- By default, the API binds to `127.0.0.1` (loopback).
- Binding `SAGE_HOST` to a non-loopback address without `SAGE_API_KEY` is rejected at startup unless `SAGE_ALLOW_UNAUTHENTICATED_REMOTE=true` is explicitly set.
- When `SAGE_API_KEY` is configured, all `/api/v1` endpoints (except `/api/v1/health`) require a matching `Authorization: Bearer <token>` header compared in constant time.

### SSRF Protection for Model Endpoints
- Model configuration endpoints validate that URLs use `http` or `https`, specify a valid port (`1..65535`), contain no embedded credentials, and target a host listed in `SAGE_ALLOWED_MODEL_HOSTS` (default: `localhost,127.0.0.1,::1,ollama` plus `SAGE_OLLAMA_ENDPOINT`).

### Integration Secret Management
- Secrets (API keys, webhook tokens, passwords) are **never** stored in PostgreSQL (`integration_configurations.config_json` / `model_configurations`).
- PostgreSQL stores only an opaque `secret_ref` resolved at runtime in this order:

```mermaid
flowchart LR
    REF["integration_configurations.secret_ref"]
    SEC["1. Container secret (/run/secrets/ref)"]
    ENV["2. Environment variable (SAGE_SECRET_...)"]
    KEY["3. OS Keyring (sage-integrations)"]

    REF --> SEC
    SEC -->|"Not found"| ENV
    ENV -->|"Not found"| KEY
```

### Filesystem & Logging Safety
- `FileStore` validates ID segments and resolves paths within the configured storage root to prevent directory traversal.
- Structured JSON logging automatically redacts sensitive keys (`password`, `secret`, `token`, `api_key`, `authorization`, `credential`).

## Reporting a Vulnerability

Please report security issues privately via GitHub Security Advisories on the repository rather than opening a public issue.
