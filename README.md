# SAGE — Local-First AI Problem-Solving Application

SAGE analyzes business problems, evaluates solution alternatives (existing SaaS products, process changes, workflow automation, custom software, infrastructure changes, or hybrids), and produces actionable implementation plans.

## Core Philosophy

SAGE identifies the **best** solution to a problem rather than assuming custom software development is necessary. Every recommendation is grounded in ingested source documents and gated by human review.

## High-Level Architecture

```mermaid
flowchart LR
    UI["SvelteKit + TS UI (Bun)"]
    API["FastAPI (/api/v1)"]
    WRK["sage-worker (Sequential)"]
    DB["SQLite + FTS5 + FileStore"]
    LLM["Ollama (qwen3:4b default)"]

    UI --> API
    API --> DB
    WRK --> DB
    WRK --> LLM
```

## Components

- **Backend (`src/sage/`):** Python 3.11+, FastAPI, Pydantic v2, SQLite (normalized schema + external-content FTS5), `FileStore`, `OllamaProvider`, deterministic agent harness, and sequential `sage-worker`.
- **Agents:** `ProblemAnalystAgent` → `SolutionArchitectAgent` → `ImplementationPlannerAgent`, with mandatory human approval gates between stages.
- **Frontend (`frontend/`):** SvelteKit 2 + Svelte 5 + TypeScript + Bun, covering Dashboard, Workspaces, Clients, Projects, Sources, Analysis, Solution Design, Implementation Plan, Model Settings, and Application Settings.
- **Containerization (`deploy/`):** Podman / Podman Compose (`Containerfile.*` + `compose.yaml`, Phase 8).

## Documentation

- [Architecture Specification](docs/architecture.md)
- [Getting Started Wiki](docs/wiki/getting-started.md)
- [Workspaces, Clients & Projects Guide](docs/wiki/workspaces-and-projects.md)
- [Sources & FTS5 Search Guide](docs/wiki/sources-and-search.md)
- [Analysis, Revisions & Approvals Guide](docs/wiki/analysis-and-approvals.md)
- [Models, Security & Deployment Guide](docs/wiki/models-and-deployment.md)
- [API & Integrations Wiki](docs/wiki/api-and-integrations.md)
- [Contributing Guide](CONTRIBUTING.md)
- [Security Policy](SECURITY.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Support](SUPPORT.md)
- [Changelog](CHANGELOG.md)
- [License](LICENSE) (Apache 2.0)
