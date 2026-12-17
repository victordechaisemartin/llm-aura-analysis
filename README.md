# LLM aura analysis

Measure how developers perceive each AI lab (its "aura") from Hacker News comments, then test whether changes in aura come before changes in API usage on OpenRouter. End product: a public dashboard.

See `PLAN.md` for the build order and `docs/SPEC.md` for definitions and formulas.

## Setup

```bash
uv sync
cp .env.example .env     # then fill in the keys
```

## Checks

```bash
uv run ruff check .
uv run pytest
```
