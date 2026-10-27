# Strava Insight — Análise Esportiva com MCP + IA

Projeto de portfólio que conecta a uma conta do Strava, coleta e processa atividades esportivas,
e usa um LLM **apenas para interpretar métricas já calculadas**. O
objetivo não é "mais um chatbot que consulta o Strava", e sim demonstrar arquitetura de software
bem separada em camadas, usando o Model Context Protocol (MCP) como camada de integração com a
API do Strava.

> Status: ✅ MVP completo (OAuth2 → MCP → Persistence → Analytics → Recommendations → LLM → Chat), pendente apenas de credenciais reais para uso ponta a ponta.

## A ideia central

> **O LLM nunca calcula. O LLM só explica.**

Toda regra de negócio — pace, distância, elevação, recordes pessoais, detecção de fadiga,
recomendações de treino — vive em código determinístico e testável. A IA recebe um resumo
estruturado (já pronto) e o transforma em linguagem natural: explicações, respostas de chat,
insights, resumos de desempenho.

O assistente conversacional se chama **Nexa** — tom de treinador motivacional e honesto, sempre
em PT-BR. Persona completa em [`docs/ai_persona.md`](docs/ai_persona.md).

## Fluxo de dados

```
Usuário
  │  autoriza a aplicação
  ▼
OAuth2 (Authentication)
  │  tokens válidos, renovados automaticamente
  ▼
MCP Server
  │  ferramentas pequenas: get_last_activity, get_activities, get_activity(id), ...
  ▼
Persistence (SQLite)
  │  cache de atividades, splits, streams, athlete
  ▼
Analytics Engine
  │  pace, distância, elevação, consistência, recordes — só números
  ▼
Recommendation Engine
  │  regras de negócio → recomendações estruturadas
  ▼
AI Layer (LLM)
  │  recebe resumo estruturado, nunca acessa Strava/MCP diretamente
  ▼
Chat Interface
  │
  ▼
Resposta em linguagem natural
```

Ver detalhamento completo de cada camada, contratos e decisões de design em
[`docs/architecture.md`](docs/architecture.md).

## Stack

| Área              | Tecnologia                          |
|-------------------|--------------------------------------|
| Linguagem         | Python                              |
| API               | FastAPI                             |
| Persistência      | SQLite + SQLAlchemy (ORM)           |
| Integração Strava | Model Context Protocol (MCP) — SDK oficial (`mcp`, FastMCP) |
| IA                | OpenAI API / Azure OpenAI           |
| Validação/Modelos | Pydantic                            |
| Testes            | pytest                              |

## Estrutura do projeto

```
src/
├── auth/            # OAuth2 do Strava, storage e refresh de tokens
├── mcp/              # Servidor MCP — ferramentas de comunicação com a API do Strava
├── database/         # Modelos ORM, engine, repositórios (SQLite → PostgreSQL-ready)
├── analytics/         # Cálculo de métricas esportivas (toda a matemática mora aqui)
├── recommendations/  # Regras de negócio para recomendações de treino
├── llm/               # Camada de IA — só interpreta resumos estruturados
├── chat/             # Orquestração das conversas (pergunta → dados → IA → resposta)
├── services/          # Casos de uso que coordenam as camadas acima
├── api/               # Endpoints FastAPI (auth callback, chat, etc.)
├── models/            # Modelos de domínio compartilhados (Pydantic/dataclasses)
└── config/            # Configuração e variáveis de ambiente

tests/    # Testes automatizados (pytest)
docs/     # Documentação de arquitetura e decisões de design
```

## MVP

- [x] OAuth2 com o Strava
- [x] Servidor MCP com as 7 ferramentas de coleta
- [x] Persistência em SQLite
- [x] Analytics Engine (métricas essenciais + evolução + fadiga)
- [x] Recommendation Engine (as 3 regras do escopo original)
- [x] AI Layer (Nexa interpretando resumos)
- [x] Chat funcional via CLI e API

Dashboard Streamlit sobre a gold do Garmin: `uv run streamlit run src/dashboard/app.py` (ver
[`docs/architecture.md`](docs/architecture.md#10-dashboard--streamlit-srcdashboard)).

## Como rodar

### 1. Instalar dependências

```bash
uv sync
```

### 2. Configurar credenciais

```bash
cp .env.example .env
```

Preencha `STRAVA_CLIENT_ID`/`STRAVA_CLIENT_SECRET` (crie um app em
[strava.com/settings/api](https://www.strava.com/settings/api), com Authorization Callback Domain
`localhost`) e `OPENAI_API_KEY` (ou as variáveis `AZURE_OPENAI_*` + `LLM_PROVIDER=azure_openai`).

### 3. Autorizar sua conta do Strava (uma vez)

```bash
uv run python -m src.auth.oauth2_manager
```

Abre o navegador, você aprova, e os tokens ficam salvos localmente em `.strava_tokens.json`.

### 4. Conversar com a Nexa (CLI)

```bash
uv run python -m src.chat.cli <seu_athlete_id> --sync
```

`--sync` busca suas atividades do Strava antes de abrir o chat; nas próximas vezes pode omitir.

### 5. Ou rodar como API

```bash
uv run uvicorn src.api.main:app --reload
```

- `GET /health`
- `POST /sync/{athlete_id}`
- `POST /chat/ask` — body `{"athlete_id": 123, "question": "Como foi minha semana?"}`

### Rodar os testes

```bash
uv run pytest
uv run ruff check .
```

## Licença

Projeto pessoal de portfólio.
