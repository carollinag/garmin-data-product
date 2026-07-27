# Strava Insight — Análise Esportiva com MCP + IA

Projeto de portfólio que conecta a uma conta do Strava, coleta e processa atividades esportivas,
e usa um LLM **apenas para interpretar métricas já calculadas**. O
objetivo não é "mais um chatbot que consulta o Strava", e sim demonstrar arquitetura de software
bem separada em camadas, usando o Model Context Protocol (MCP) como camada de integração com a
API do Strava.

> Status: 🚧 em construção — MVP em progresso.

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

- [ ] OAuth2 com o Strava
- [ ] Servidor MCP com ferramentas básicas de coleta
- [ ] Persistência em SQLite
- [ ] Analytics Engine (métricas essenciais)
- [ ] Recommendation Engine (regras básicas)
- [ ] AI Layer (interpretação de resumos)
- [ ] Chat funcional via CLI ou API

Sem dashboard nesta fase — ver evoluções futuras em [`docs/architecture.md`](docs/architecture.md).

## Como rodar

_(a preencher quando o setup de dependências e variáveis de ambiente estiver definido)_

## Licença

Projeto pessoal de portfólio.
