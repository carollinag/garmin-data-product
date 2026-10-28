# Arquitetura

Este documento descreve as camadas do projeto, o que cada uma faz, os limites entre elas e as
decisões de design por trás.

## Princípio central

> **Toda regra de negócio e todo cálculo vivem em código determinístico e testado — SQL no dbt.
> O LLM só recebe resultados prontos e os transforma em linguagem natural.**

Na prática:

- Pace, zonas de FC, carga semanal e **as regras de recomendação** são modelos dbt com testes
  de dado e de conciliação. Nada disso é calculado em Python no app, e muito menos no prompt.
- A Nexa (LLM) nunca lê o warehouse: recebe um resumo estruturado (`TrainingSummary`) montado a
  partir da gold.
- Cada camada depende de uma interface (`Protocol`) da camada de baixo, nunca da implementação.

## Fluxo de dados

```
Garmin Connect (export manual: zip / FIT / JSON)
  │
  ▼
data/landing/                         ← fora do Git (dado pessoal, GPS)
  │  LocalLandingSource · GarminFitParser (SDK oficial)
  ▼
BRONZE  (Python)   bronze.fit_messages · json_documents · ingestion_manifest · ingestion_runs
  ▼
SILVER  (dbt)      stg_fit__* · int_* · seeds (regras, catálogo de exercícios)
  ▼
GOLD    (dbt)      fct_activity · fct_lap · fct_activity_hr_zone · fct_weekly_load
                   dim_hr_zones (SCD2) · dim_date
                   fct_recommendation · dim_exercise · bridge_rule_exercise
  │
  ├──► Dashboard (Streamlit)          GoldReader — DataFrames
  └──► TrainingReader — modelos de domínio
         ├──► BuildTrainingSummaryUseCase ──► Nexa (LLM) ──► CLI · API · página do dashboard
         └──► Servidor MCP (ferramentas sobre a gold)

Airflow orquestra landing → bronze → silver/gold (uma task por modelo dbt, via Cosmos).
```

---

## Camadas

### 1. Ingestão (`src/ingestion/`) e bronze (`src/warehouse/bronze.py`)

Arquivos exportados do Garmin Connect caem em `data/landing/` (ver
[`data_sources.md`](data_sources.md)) e são carregados como chegaram:

- **Bronze não interpreta o dado.** Unidade (semicírculos, m/s), fuso e regra de negócio são da
  silver. A bronze guarda cada mensagem FIT em JSON (schema-on-read).
- **Idempotente por arquivo:** cada carga apaga o que existe daquele `sha256` e insere de novo,
  junto com o manifesto, na mesma transação. Conteúdo já carregado é pulado; `failed` é tentado
  de novo. Zips aninhados são percorridos (`export.zip!parte.zip!123.fit`).
- **Um arquivo ruim não derruba o lote:** vira `failed` no manifesto, com a mensagem de erro.
- CLI: `uv run python -m src.ingestion.cli`.

### 2. Silver e gold (`transform/`, dbt-duckdb)

Detalhes dos modelos, grão e descobertas em [`transform/README.md`](../transform/README.md).

- **A gold é conciliada com o relógio:** testes do dbt comparam distância, tempo e tempo em zona
  recalculados ponto a ponto com os totais que o próprio Garmin grava.
- **SCD2 das zonas de FC** derivado dos dados de cada atividade.
- **Regras de recomendação em SQL** (`fct_recommendation`): uma linha por semana × regra
  disparada, com o valor observado, o limite e o valor de referência. Limites, rótulos e
  severidades ficam no seed `recommendation_rules.csv` — mudar um limite não exige código.
- **Catálogo de exercícios** (`dim_exercise`, seed `exercises.csv`) curado por profissional e
  ligado às regras (`bridge_rule_exercise`). Só exercícios com `review_status = 'aprovado'`
  chegam à Nexa; os exemplos iniciais nascem como `revisar`.

### 3. Orquestração (`orchestration/`, Airflow)

Ver [`orchestration/README.md`](../orchestration/README.md). DAG `garmin_pipeline`, manual por
padrão (cron opcional): ingestão → short-circuit se não há arquivo novo → dbt com uma task por
modelo e por seed (Cosmos). Pool de 1 vaga porque o DuckDB aceita um só processo escrevendo. A
ingestão e o dbt rodam num ambiente Python separado, só com as dependências base.

Sem Airflow, o mesmo pipeline roda à mão: `uv run python -m src.ingestion.cli` e
`uv run dbt build --project-dir transform --profiles-dir transform`.

### 4. Leitura da gold (`src/warehouse/gold.py`, `src/warehouse/training.py`)

Dois leitores, dois consumidores:

| Leitor | Devolve | Quem usa |
|---|---|---|
| `GoldReader` (`DuckDbGoldReader`) | `pandas.DataFrame` | dashboard |
| `TrainingReader` (`DuckDbTrainingReader`) | modelos de domínio (Pydantic) | Nexa, API, MCP |

- **Ninguém trava o warehouse.** Toda leitura abre uma conexão DuckDB somente leitura e fecha em
  seguida (`src/warehouse/connection.py`). Se a ingestão/dbt estiver escrevendo, o erro vira
  `WarehouseLockedError`; sem gold construída, `WarehouseNotReadyError` — cada consumidor
  transforma isso numa mensagem que diz o que fazer.
- O `TrainingReader` não usa pandas: o app não depende do dashboard.

### 5. Resumo para a IA (`src/services/training_summary.py`)

`BuildTrainingSummaryUseCase` monta o `TrainingSummary`: semana atual (que pode estar em
andamento), semana anterior, as recomendações das duas (com exercícios aprovados) e a última
atividade. É o único dado que a Nexa enxerga, e também o que `GET /summary`, o MCP e o dashboard
mostram — sem tocar no LLM.

### 6. AI Layer (`src/llm/`)

- `LLMProvider` (`Protocol`) com implementações para OpenAI, Azure OpenAI e Anthropic
  (`src/llm/providers.py`) — o único lugar que importa um SDK de IA.
- `PromptBuilder` é o único lugar que traduz a persona ([`ai_persona.md`](ai_persona.md)) em
  system prompt, incluindo como ler cada campo do resumo.
- `is_llm_configured` diz se há credencial para o provedor escolhido (o dashboard usa para não
  quebrar sem chave).

### 7. Chat (`src/chat/`)

`DefaultChatService.ask(question)` = resumo pronto + persona + pergunta → LLM. Nenhum cálculo,
nenhuma decisão. CLI: `uv run python -m src.chat.cli` (`--summary` imprime o JSON sem chamar o LLM).

### 8. API (`src/api/`)

FastAPI, só transporte: `GET /health`, `GET /summary`, `POST /chat/ask` (`{"question": "..."}`).
Warehouse ocupado ou sem gold → `503` com a explicação.

### 9. Servidor MCP (`src/mcp/server.py`)

Ferramentas pequenas e de uma responsabilidade sobre a gold: `get_training_summary`, `get_weeks`,
`get_recommendations`, `get_exercises`, `get_recent_activities`, `get_activity`,
`get_activity_hr_zones`. Permite conversar com os próprios dados num cliente MCP (por exemplo, o
Claude Desktop). Como a Nexa, nunca calcula: só devolve o que o dbt já entregou.
Rodar com `uv run python -m src.mcp.server`.

### 10. Dashboard — Streamlit (`src/dashboard/`)

`uv run streamlit run src/dashboard/app.py` → http://localhost:8501. Páginas:

- **Visão geral:** volume e minutos em Z4+ por semana, evolução do pace, cartões das últimas 4
  semanas × 4 anteriores.
- **Atividade:** totais, pace por volta, dinâmica de corrida, tempo em zona.
- **Recomendações:** regras disparadas na semana atual e na anterior, com os exercícios
  sugeridos e a situação de revisão de cada um; histórico; catálogo.
- **Nexa:** chat com o LLM e o resumo que ele recebe (funciona sem chave, só mostrando o resumo).
- **Qualidade dos dados:** conciliação com o relógio, manifesto e execuções da ingestão.

Decisões:

- **Só lê a gold** (e o controle de carga da bronze). Ele formata e desenha; não calcula regra.
- **Dependências no grupo `dashboard`** (streamlit, que traz pandas e altair), fora da imagem do
  Airflow. O pipeline nunca importa pandas (há teste para isso).
- **Cores validadas** (contraste e separação dos degraus) para tema claro e escuro; zonas de FC
  numa escala ordinal de um azul só.

### `src/services/`, `src/models/`, `src/config/`

- `services/pipeline_container.py` — composition root do pipeline e dos leitores da gold. Não
  importa nada do app (fastapi, SDKs de LLM, MCP), porque roda no ambiente enxuto do Airflow.
- `services/container.py` — `Container(PipelineContainer)`: o app completo (resumo, LLM, chat).
  Cada peça é um `cached_property`, então construir o container não exige credenciais.
- `services/ingest_landing.py`, `services/training_summary.py` — casos de uso.
- `models/domain.py` — modelos compartilhados entre camadas (Pydantic), sem lógica.
- `config/settings.py` — configuração por variáveis de ambiente (`.env`, ver `.env.example`).

---

## Princípios de design aplicados

| Princípio | Onde aparece |
|---|---|
| **S**ingle Responsibility | Um modelo dbt por grão; uma regra por bloco de `fct_recommendation`; uma ferramenta MCP por pergunta. |
| **O**pen/Closed | Regra nova = um bloco no SQL + uma linha no seed; exercício novo = uma linha no CSV. |
| **L**iskov Substitution | Qualquer `LLMProvider`, `GoldReader` ou `TrainingReader` substitui outro sem quebrar o consumidor. |
| **I**nterface Segregation | Leitor em DataFrame para o dashboard e leitor tipado para o app, em vez de um leitor genérico. |
| **D**ependency Inversion | Chat, API e MCP dependem de `Protocol`s; DuckDB e os SDKs de IA ficam atrás deles. |

Separação adicional: **dados** (`transform/`, onde ficam cálculo e regra) isolados de
**consumo** (`dashboard/`, `chat/`, `api/`, `mcp/`) e de **integração** (`ingestion/`,
`llm/` nas implementações concretas).

## Evoluções possíveis

| Evolução | Como a arquitetura viabiliza |
|---|---|
| Sono, VFC, estresse (export completo do Garmin) | Já chegam na bronze (`json_documents`); falta o staging e um fato diário na gold. |
| Outro relógio (Coros, Polar) | Novo parser na ingestão; da silver para cima nada muda se o FIT for o mesmo. |
| Warehouse na nuvem (MotherDuck, BigQuery) | Troca do adapter do dbt e dos leitores; o SQL dos modelos é quase todo portável. |
| Novas regras | Bloco novo em `fct_recommendation` + linha no seed + teste com cenário sintético. |
