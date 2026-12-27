## Summary

Describe the changes in this pull request and which phase/issue it addresses.

## Checklist

- [ ] Branch originates from the latest `main` and does not modify `main` directly
- [ ] Backend tests pass (`.venv/bin/pytest -v`)
- [ ] Backend lint, format, and strict type checks pass (`ruff`, `mypy`, `pyright`)
- [ ] Frontend checks pass (`bun run lint`, `bun run format:check`, `bun run check`, `bun test`, `bun run build`)
- [ ] Markdown documentation uses Mermaid diagrams instead of raw code blocks
- [ ] No secrets, `.env` files, or local database files are committed
