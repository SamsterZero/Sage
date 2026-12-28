# Contributing to SAGE

Thank you for contributing to SAGE. Please follow the project's branching, quality, and architectural standards.

## Branching & Pull Request Workflow

```mermaid
flowchart LR
    MAIN["main (protected)"]
    BR["phase/XX-... branch"]
    CHK["Tests + Lint + Strict Types + CodeRabbit"]
    PR["Pull Request -> main"]

    MAIN --> BR
    BR --> CHK
    CHK --> PR
    PR -->|"Human Review & Merge"| MAIN
```

- Never commit directly to `main`, force-push `main`, or rewrite `main`.
- Create feature/phase branches from the latest `main`.
- Every PR must pass CI checks before merge.

## Development Environment

- **Backend:** Managed with `uv` (`pyproject.toml`, `uv.lock`, `.venv`).
  - Run tests: `.venv/bin/pytest -v`
  - Lint & format: `.venv/bin/ruff check src tests` and `.venv/bin/ruff format --check src tests`
  - Type checks (strict): `.venv/bin/mypy src` and `.venv/bin/pyright`
- **Frontend:** Managed with `bun` in `frontend/` (SvelteKit, Svelte 5, Tailwind CSS v4, shadcn-svelte, `@lucide/svelte`, Biome 2.x).
  - Install: `bun install`
  - Lint & format: `bun run lint` and `bun run format:check` (`bun run format` to apply)
  - Type & Svelte diagnostics: `bun run check`
  - Unit tests: `bun test`
  - Production build: `bun run build`

## Code & Documentation Standards

- Keep the agent harness independent of FastAPI and model providers.
- Preserve database normalization, PostgreSQL `ENUM` / `CHECK` constraints, compact native column types (`UUID`, `BYTEA`, `BOOLEAN`, `TIMESTAMPTZ`, `JSONB`), and foreign-key integrity.
- Never store secrets in PostgreSQL or commit `.env` files.
- Use **Mermaid diagrams** rather than raw code blocks in Markdown documentation.
