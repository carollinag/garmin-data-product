---
name: architecture-guardian
description: Use before writing, editing, or reviewing any code in this repo (strava-insight) — enforces the layered architecture (Auth → MCP → Persistence → Analytics → Recommendations → LLM → Chat), the "LLM never calculates" rule, the Nexa persona, and this project's testing/commit conventions. Trigger on any task touching src/ or tests/, adding a new layer, changing an interfaces.py contract, or touching src/llm or src/recommendations.
---

# Architecture Guardian — strava-insight

Source of truth for architecture: `docs/architecture.md`. Source of truth for the AI
persona: `docs/ai_persona.md`. This skill is the operational checklist derived from
both — read those two files if you need the full rationale; use this file as the
enforcement checklist while writing code.

## The one rule everything else follows from

**Toda regra de negócio e todo cálculo vivem em código determinístico. O LLM só
recebe resultados prontos e os transforma em linguagem natural.**

Before writing or approving any change, ask: *does this add a calculation, a
threshold, or a decision inside `src/llm/` or `src/chat/`?* If yes, stop — that
logic belongs in `src/analytics/` (math) or `src/recommendations/` (business
rules), not in a prompt or in the LLM layer.

## Layer boundaries (each layer only knows the interface below it)

```
Auth → MCP → Persistence → Analytics → Recommendations → LLM → Chat → API
```

- `src/auth/` — OAuth2 only. Nothing above MCP may import `AthleteCredentials`
  or know Strava uses OAuth2.
- `src/mcp/` — talks to the Strava API only. Fetches/normalizes data; never
  calculates a metric, never decides a recommendation. Tools stay small and
  single-purpose (see `src/mcp/interfaces.py` — 7 tools, not one big
  `get_activity_stats()`).
- `src/database/` — SQLAlchemy stays inside `src/database/repositories.py` and
  `src/database/orm.py`. Every other layer depends only on
  `src/database/interfaces.py` Protocols.
- `src/analytics/` — all math. One `MetricCalculator` per metric family
  (`src/analytics/calculators.py`), orchestrated by `DefaultAnalyticsService`.
  Adding a metric = adding a calculator, not editing the service's control flow.
- `src/recommendations/` — business rules only, one `Rule` class per rule
  (Strategy pattern, `src/recommendations/rules.py`). A `Rule` returns a
  structured `Recommendation` (code/label/severity/context), never a sentence.
- `src/llm/` — the only place a concrete AI SDK (OpenAI/Azure/Anthropic) is
  imported. `PromptBuilder` (`src/llm/prompt_builder.py`) is the single place
  that translates `docs/ai_persona.md` into an actual system prompt — don't
  duplicate persona text anywhere else.
- `src/chat/` — pure orchestration (`DefaultChatService`). Talks to Analytics,
  Recommendations, and the LLM provider; never touches MCP or Strava directly.
- `src/services/` — composition roots and cross-layer use cases
  (`sync_activities.py`, `ingest_landing.py`). `pipeline_container.py` wires
  only the data pipeline (ingestion + warehouse) and must never import app
  layers (llm, mcp, auth, api, chat, database) — it runs in the lean pipeline
  environment Airflow uses (enforced by `tests/services/test_pipeline_container.py`).
  `container.py` (`Container`, inherits `PipelineContainer`) is the *only* file
  allowed to import concrete implementations from every layer at once.
- Dependencies: base `[project.dependencies]` = pipeline only; app packages
  (fastapi, LLM SDKs, mcp, httpx, sqlalchemy) live in the `app` dependency group.

If a change needs a layer to reach two levels down (e.g. `chat/` importing
something from `mcp/`), that's a signal the abstraction is wrong — go through
the layer in between instead.

## Nexa (the AI persona)

Identity, tone, and the 5 hard rules live in `docs/ai_persona.md`; the code
copy is `NEXA_SYSTEM_PROMPT` in `src/llm/prompt_builder.py`. If you change the
persona, update **both** — the doc is the spec, the constant is the
implementation, and they must not drift apart. Never hand-write a system
prompt string anywhere else in the codebase.

## Interfaces are contracts — changing one is a real decision, not a refactor

`interfaces.py` in each layer is a `Protocol`. Past sessions have legitimately
changed a committed interface signature when implementation revealed the
original shape was wrong — e.g. `MCP.get_personal_records` returning
`AthleteStats` (Strava's raw stats) instead of a computed `PersonalRecords`,
or `Rule.evaluate` taking a `RecommendationContext` instead of a bare
`PeriodMetrics`. That's fine, but every time it happens:

1. Explain *why* the original signature couldn't work (usually: it lacked
   data some concrete implementation needed).
2. Keep the change additive where possible (add a new type/field rather than
   removing one) unless the old shape was actually wrong.
3. Say so explicitly to the user and in the commit message — don't silently
   change a contract another layer might depend on.

## Testing conventions to match

- Every concrete implementation gets tests in the mirrored `tests/<layer>/`
  path.
- **External SDKs/APIs are always mocked** (`unittest.mock`) — Strava HTTP
  calls, OpenAI/Azure/Anthropic clients, the OAuth token endpoint. No test
  hits the network.
- **The database is not mocked** — `tests/database/` runs against a real
  temp-file SQLite DB (see `tests/database/conftest.py`). Repositories are
  cheap enough to test for real; don't fake SQLAlchemy.
- Cross-layer orchestration (`ChatService`, `SyncActivitiesUseCase`) is tested
  with hand-written fakes implementing the relevant `Protocol`, not mocks —
  see `tests/chat/test_service.py` for the pattern.
- A `cached_property`-based object (`Container`) is seeded for tests by
  writing directly into `instance.__dict__[name]`, never
  `unittest.mock.patch.object` — `patch.object` reads the "original" value on
  entry, which would force real (credential-requiring) construction. See
  `tests/api/test_endpoints.py`.
- Before calling anything done: `uv run ruff check .` and `uv run pytest -q`
  both clean.

## Working style this project has established

- Implement one layer/feature at a time, run lint + tests, report a short
  summary, then **stop and ask before committing** — never commit
  automatically, even after a clean test run.
- Keep scope to what was asked. Don't add speculative abstractions, extra
  endpoints, or "while I'm here" refactors.
- No code comments beyond a one-line docstring/note where the *why* is
  non-obvious (e.g. explaining a unit convention or a deliberately simplified
  heuristic). Never restate what the code already says.
