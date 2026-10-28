---
name: architecture-guardian
description: Use before writing, editing, or reviewing any code in this repo (Garmin training data pipeline) — enforces the layered architecture (ingestion → bronze → dbt silver/gold → readers → summary → LLM/chat/API/MCP/dashboard), the "LLM never calculates" rule (metrics and recommendation rules live in dbt), the Nexa persona, and this project's testing/commit conventions. Trigger on any task touching src/, transform/, orchestration/ or tests/, changing an interfaces.py contract, a dbt model or seed, or touching src/llm.
---

# Architecture Guardian — treinos Garmin

Source of truth for architecture: `docs/architecture.md`. Source of truth for the AI
persona: `docs/ai_persona.md`. dbt models and rules: `transform/README.md`. This skill
is the operational checklist derived from them.

## The one rule everything else follows from

**Toda regra de negócio e todo cálculo vivem em código determinístico e testado — SQL no
dbt. O LLM só recebe resultados prontos e os transforma em linguagem natural.**

Before writing or approving any change, ask: *does this add a calculation, a threshold,
or a decision inside `src/llm/`, `src/chat/`, `src/mcp/`, `src/api/` or
`src/dashboard/`?* If yes, stop — metrics belong in a dbt model (`transform/models/`),
recommendation rules in `fct_recommendation.sql` with their limits in
`transform/seeds/recommendation_rules.csv`. Presentation formatting (pace label, pt-BR
numbers) is fine in Python; business logic is not.

## Layer boundaries

```
landing → ingestion (src/ingestion) → bronze (src/warehouse/bronze.py)
  → silver/gold (transform/, dbt) → readers (src/warehouse/gold.py, training.py)
  → BuildTrainingSummaryUseCase → LLM (src/llm) → chat / API / MCP / dashboard
```

- `src/ingestion/` + `src/warehouse/bronze.py` — load files as they come (JSON
  payload, raw units). Idempotent per sha256; never interprets units or rules.
- `transform/` — all math and all business rules, with data tests and
  reconciliation tests against the device totals. Reference data (rule limits,
  exercise catalog) are seeds. Only `review_status = 'aprovado'` exercises reach Nexa;
  the user (a physiotherapist) curates the catalog — never mark examples approved.
- `src/warehouse/` readers — read-only, short-lived DuckDB connections
  (`connection.py`); never hold the file (DuckDB is single-writer). `GoldReader` →
  DataFrames for the dashboard; `TrainingReader` → domain models (no pandas) for the app.
- `src/services/` — composition roots and use cases (`ingest_landing.py`,
  `training_summary.py`). `pipeline_container.py` wires the pipeline and the gold
  readers and must never import app layers (llm, mcp, api, chat) nor pandas/streamlit —
  it runs in the lean pipeline environment Airflow uses (enforced by
  `tests/services/test_pipeline_container.py`). `container.py` (`Container`, inherits
  `PipelineContainer`) is the *only* file allowed to import concrete implementations
  from every layer at once.
- `src/llm/` — the only place a concrete AI SDK (OpenAI/Azure/Anthropic) is imported.
  `PromptBuilder` (`src/llm/prompt_builder.py`) is the single place that translates
  `docs/ai_persona.md` into a system prompt.
- `src/chat/` — pure orchestration: summary + persona + question → LLM.
- `src/mcp/`, `src/api/` — thin transports over readers/use cases.
- `src/dashboard/` — Streamlit; reads the gold only; chart colors validated per theme.
- Dependencies: base `[project.dependencies]` = pipeline only; app packages (fastapi,
  LLM SDKs, mcp) in the `app` group; streamlit in the `dashboard` group; httpx (for
  FastAPI's TestClient) in `dev`.

If a change needs a layer to reach two levels down (e.g. `chat/` querying DuckDB),
that's a signal the abstraction is wrong — go through the layer in between instead.

## Nexa (the AI persona)

Identity, tone, and the 5 hard rules live in `docs/ai_persona.md`; the code
copy is `NEXA_SYSTEM_PROMPT` in `src/llm/prompt_builder.py`. If you change the
persona, update **both** — the doc is the spec, the constant is the
implementation, and they must not drift apart. Never hand-write a system
prompt string anywhere else in the codebase.

## Interfaces are contracts — changing one is a real decision, not a refactor

`interfaces.py` in each layer is a `Protocol`. Past sessions have legitimately
changed a committed interface signature when implementation revealed the
original shape was wrong — e.g. the Nexa input moving from `AthleteSummary`
(Strava-era, Python analytics) to `TrainingSummary` (built from the dbt gold), or
the summary assembly moving out of `ChatService` into `BuildTrainingSummaryUseCase`
so it can be built without an LLM key. That's fine, but every time it happens:

1. Explain *why* the original signature couldn't work (usually: it lacked
   data some concrete implementation needed).
2. Keep the change additive where possible (add a new type/field rather than
   removing one) unless the old shape was actually wrong.
3. Say so explicitly to the user and in the commit message — don't silently
   change a contract another layer might depend on.

## Testing conventions to match

- Every concrete implementation gets tests in the mirrored `tests/<layer>/`
  path.
- **External SDKs/APIs are always mocked** (`unittest.mock`) — OpenAI/Azure/Anthropic
  clients. No test hits the network.
- **The warehouse is not mocked** — tests build a real DuckDB from synthetic FIT
  files (`tests/ingestion/factories.py`, Encoder of the official SDK) and run the real
  `dbt build`. The session fixture `gold_warehouse` (`tests/conftest.py`) runs dbt in a
  subprocess so read-only readers can open the file. Never use real user data in tests.
- Each dbt rule gets a synthetic scenario that makes it fire *and* not fire
  (`tests/transform/test_recommendations.py`).
- Cross-layer orchestration (`ChatService`, `BuildTrainingSummaryUseCase`) is tested
  with hand-written fakes implementing the relevant `Protocol`, not mocks —
  see `tests/services/test_training_summary.py` for the pattern. Shared domain
  objects come from `tests/domain_factories.py`.
- Dashboard pages are smoke-tested with Streamlit's `AppTest` on the synthetic warehouse.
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
  automatically, even after a clean test run. Never push without explicit OK.
- Never commit `data/`, `*.duckdb`, `.env`; never print GPS coordinates or personal
  body data when inspecting the user's warehouse.
- Warn before stopping/restarting the user's Airflow stack.
- Keep scope to what was asked. Don't add speculative abstractions, extra
  endpoints, or "while I'm here" refactors.
- No code comments beyond a one-line docstring/note where the *why* is
  non-obvious (e.g. explaining a unit convention or a deliberately simplified
  heuristic). Never restate what the code already says.
