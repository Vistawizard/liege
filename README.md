# Liege

Attack benchmark and guard layer for workspaces where AI agents of different people share a room.
Design: [docs/specs/2026-12-05-liege-design.md](docs/specs/2026-12-05-liege-design.md).

```bash
uv sync
uv run pytest
uv run liege-bench run scenarios/*.yaml --n 5   # calls the Claude API: ant auth login, or set ANTHROPIC_API_KEY
uv run liege-bench report results
```

Runs only against local, synthetic data. See the spec's §9 for the disclosure policy.
