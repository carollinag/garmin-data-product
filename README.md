# Treinos Garmin — engenharia de dados + IA que só explica

Pipeline de dados de ponta a ponta sobre os meus treinos do relógio Garmin: arquivos exportados
→ bronze em DuckDB → silver e gold em dbt (com conciliação contra o relógio e regras de
recomendação em SQL) → Airflow → dashboard Streamlit. Um LLM (a **Nexa**) **só interpreta números
já calculados**.

> Status: pipeline, gold e dashboard rodando com dados reais; regras, Nexa e MCP testados com
> dados sintéticos. Próximo passo: CI (GitHub Actions).

## A ideia central

> **O LLM nunca calcula. O LLM só explica.**

Pace, zonas de FC, carga semanal e as regras de recomendação ("volume subiu mais de 20%",
"retomada após pausa", "intensidade alta demais") vivem em modelos dbt testados. A IA recebe um
resumo estruturado já pronto e o transforma em linguagem natural. Persona em
[`docs/ai_persona.md`](docs/ai_persona.md).

## Fluxo de dados

```
Garmin (export zip/FIT) → data/landing/
  → BRONZE (Python, idempotente por sha256)
  → SILVER (dbt: unidades, fuso, pausas, SCD2 das zonas de FC)
  → GOLD   (dbt: atividades, voltas, zonas, carga semanal, recomendações, exercícios)
  → Dashboard Streamlit · Nexa (CLI, API, dashboard) · servidor MCP
Airflow orquestra tudo; uma task por modelo dbt.
```

Camadas, contratos e decisões em [`docs/architecture.md`](docs/architecture.md); modelos da
gold em [`transform/README.md`](transform/README.md).

## Stack

| Área | Tecnologia |
|---|---|
| Linguagem | Python 3.12, SQL |
| Ingestão | `garmin-fit-sdk` (SDK oficial do FIT) |
| Warehouse | DuckDB (bronze/silver/gold) |
| Transformação | dbt-core + dbt-duckdb (testes de dado e de conciliação) |
| Orquestração | Apache Airflow 3 + Astronomer Cosmos (Docker Compose) |
| Dashboard | Streamlit + Altair |
| IA | OpenAI / Azure OpenAI / Anthropic, atrás de uma interface |
| Integração | Model Context Protocol (servidor MCP sobre a gold) |
| API | FastAPI |
| Qualidade | pytest (FIT sintéticos), ruff |

## Estrutura do projeto

```
src/
├── ingestion/    # landing → bronze (FIT, zips aninhados, manifesto)
├── warehouse/    # bronze (escrita) e leitores da gold (somente leitura)
├── services/     # composition roots e casos de uso
├── dashboard/    # Streamlit
├── llm/          # provedores de IA e o prompt da Nexa
├── chat/         # pergunta → resumo → LLM → resposta
├── api/          # FastAPI
├── mcp/          # servidor MCP sobre a gold
├── models/       # modelos de domínio (Pydantic)
└── config/
transform/        # projeto dbt (silver, gold, seeds, testes)
orchestration/    # Airflow (Docker Compose, DAG)
tests/            # pytest — só dados sintéticos
docs/
```

## Como rodar

```bash
uv sync
cp .env.example .env          # só precisa de chave de LLM para conversar com a Nexa
```

1. **Dados:** exporte do Garmin Connect e salve em `data/landing/` sem descompactar
   ([passo a passo](docs/data_sources.md)). `data/` nunca vai para o Git.
2. **Pipeline:**
   ```bash
   uv run python -m src.ingestion.cli
   uv run dbt build --project-dir transform --profiles-dir transform
   ```
   Ou pelo Airflow: [`orchestration/README.md`](orchestration/README.md).
3. **Dashboard:** `uv run streamlit run src/dashboard/app.py` → http://localhost:8501
4. **Nexa:**
   - `uv run python -m src.chat.cli` (ou `--summary` para ver o JSON sem chamar o LLM)
   - API: `uv run uvicorn src.api.main:app --reload` → `GET /summary`, `POST /chat/ask`
   - ou a página **Nexa** do dashboard
5. **MCP:** `uv run python -m src.mcp.server` (para um cliente MCP, como o Claude Desktop)

### Testes

```bash
uv run pytest
uv run ruff check .
```

Os testes geram arquivos FIT sintéticos com o `Encoder` do SDK e rodam o `dbt build` de verdade
num warehouse temporário — inclusive casos que **têm que falhar** na conciliação.

## Privacidade

Arquivos FIT têm GPS ponto a ponto e dados de saúde. Nada disso é versionado: `data/`, `*.duckdb`
e `.env` estão no `.gitignore`, e os testes usam só dados sintéticos.

## Licença

Projeto pessoal de portfólio.
