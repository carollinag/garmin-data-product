# Arquitetura

Este documento descreve a arquitetura do projeto: as camadas, suas responsabilidades, os limites
entre elas, e as decisões de design que sustentam a evolução futura do sistema.

## Princípio central

> **Toda regra de negócio e todo cálculo vivem em código. O LLM só recebe resultados prontos e os
> transforma em linguagem natural.**

Isso significa, na prática:

- O LLM nunca soma, divide, calcula pace, nem decide se um treino foi "puxado" — isso é
  determinístico e pertence ao **Analytics Engine** e ao **Recommendation Engine**.
- O LLM nunca chama a API do Strava nem o servidor MCP diretamente — ele só enxerga o que a
  camada de IA (`llm/`) decide expor a ele, sempre como um resumo estruturado.
- Cada camada conhece apenas a camada imediatamente abaixo dela na cadeia, através de uma
  interface (ABC/Protocol), nunca de detalhes de implementação.

## Fluxo de dados

```
Usuário
  │
  ▼
┌─────────────────────┐
│ Authentication        │  OAuth2 do Strava, storage e refresh de tokens
└──────────┬───────────┘
           ▼
┌─────────────────────┐
│ MCP Server             │  ferramentas pequenas de comunicação com o Strava
└──────────┬───────────┘
           ▼
┌─────────────────────┐
│ Persistence (SQLite)  │  cache de atividades, splits, streams, athlete
└──────────┬───────────┘
           ▼
┌─────────────────────┐
│ Analytics Engine       │  pace, distância, elevação, consistência, recordes
└──────────┬───────────┘
           ▼
┌─────────────────────┐
│ Recommendation Engine │  regras de negócio → recomendações estruturadas
└──────────┬───────────┘
           ▼
┌─────────────────────┐
│ AI Layer (LLM)         │  interpreta o resumo estruturado em linguagem natural
└──────────┬───────────┘
           ▼
┌─────────────────────┐
│ Chat Interface         │  orquestra pergunta → dados → IA → resposta
└──────────┬───────────┘
           ▼
       Resposta
```

Cada seta representa uma fronteira de interface: a camada de cima só conhece o **contrato**
(assinatura de métodos e modelos Pydantic) da camada de baixo, nunca sua implementação concreta.
Isso é o que permite, por exemplo, trocar SQLite por PostgreSQL ou Strava por Garmin sem
reescrever as camadas de cima.

---

## Camadas

### 1. Authentication (`src/auth/`)

**Responsabilidade:** gerenciar todo o ciclo de vida do OAuth2 com o Strava — autorização inicial,
armazenamento seguro de tokens, renovação automática antes da expiração, e exposição de um
cliente HTTP já autenticado para a camada de MCP.

**Nunca deve:**
- Vazar detalhes de OAuth (client_id, client_secret, tokens brutos) para camadas acima do MCP.
- Ser conhecida por Analytics, Recommendations, LLM ou Chat — essas camadas nem sabem que Strava
  usa OAuth2.

**Interface conceitual exposta:**
- `get_valid_access_token(athlete_id) -> str`
- `handle_oauth_callback(code) -> AthleteCredentials`
- `refresh_if_needed(credentials) -> AthleteCredentials`

**Padrão de referência:** servidor de callback HTTP local (`localhost:8080/callback`), validação
de `state` (anti-CSRF), tokens persistidos com permissão restrita (`0o600`) e renovação automática
com margem de segurança antes da expiração (ex.: 5 min) — padrão validado no projeto
[`gurretl/labs/Lab-37`](https://github.com/gurretl/labs/blob/main/Lab-37), usado aqui como
inspiração para a implementação concreta desta camada.

**SOLID:** Single Responsibility (só cuida de autenticação) e Dependency Inversion (o MCP Server
depende de uma interface `TokenProvider`, não da implementação concreta de OAuth2 do Strava —
abre caminho para Garmin/Polar/Coros terem seus próprios `TokenProvider` no futuro).

---

### 2. MCP Server (`src/mcp/`)

**Responsabilidade:** ser a única camada que conversa com a API do Strava, expondo isso como um
conjunto de ferramentas MCP pequenas e reutilizáveis — não um serviço monolítico.

**Implementação:** SDK oficial do MCP (pacote `mcp`, via `FastMCP`) — em vez de reimplementar
JSON-RPC/stdio na mão, o que mantém o servidor fiel ao protocolo real e sem boilerplate de
transporte.

**Ferramentas (uma responsabilidade cada):**
- `get_last_activity()`
- `get_activities(after, before, page)`
- `get_activity(id)`
- `get_activity_stream(id, keys)`
- `get_week_activities()`
- `get_month_activities()`
- `get_personal_records()`

**Nunca deve:**
- Calcular métricas (isso é do Analytics).
- Conhecer regras de negócio ou recomendações.
- Persistir dados diretamente sem passar pela camada de Persistence.

**SOLID:** Interface Segregation (várias tools pequenas ao invés de um `get_activity_stats()`
gigante — cada consumidor pede só o que precisa) e Open/Closed (novas tools podem ser adicionadas
sem alterar as existentes).

---

### 3. Persistence (`src/database/`)

**Responsabilidade:** cache local das atividades e dados relacionados, evitando chamadas
repetidas à API do Strava e viabilizando análises históricas e comparações entre períodos.

**Entidades:**
- `Athlete`
- `Activity`
- `Split`
- `Stream` (quando disponível)
- `ActivitySummary`

**Nunca deve:**
- Conter lógica de cálculo de métricas esportivas (isso é do Analytics — o banco guarda dados
  brutos/normalizados, não métricas derivadas de negócio).
- Expor detalhes do SQLAlchemy (sessions, queries) para camadas acima — tudo passa por um
  `Repository`.

**Interface conceitual exposta (Repository pattern):**
- `ActivityRepository`: `save`, `get_by_id`, `list_by_period(start, end)`, `list_all`
- `AthleteRepository`, `StreamRepository`, `SplitRepository` seguindo o mesmo padrão.

**SOLID:** Dependency Inversion — Analytics e MCP dependem de interfaces `*Repository`
(`Protocol`/ABC), não do SQLAlchemy diretamente. Trocar SQLite por PostgreSQL é trocar a
implementação concreta do repositório, sem tocar em nenhuma camada de cima.

---

### 4. Analytics Engine (`src/analytics/`)

**Responsabilidade:** a camada mais importante do projeto. Recebe atividades (via Persistence) e
calcula métricas — **toda** matemática do sistema mora aqui.

**Métricas calculadas:**
- Pace médio, máximo, mínimo
- Distância total, semanal, mensal
- Tempo total, tempo médio
- Elevação acumulada
- Frequência semanal, dias mais ativos
- Maior corrida, corrida mais rápida
- Evolução de pace, evolução de distância
- Consistência semanal
- Recordes pessoais

**Nunca deve:**
- Decidir o que recomendar ao usuário (isso é do Recommendation Engine).
- Gerar texto em linguagem natural (isso é do LLM).
- Chamar a API do Strava ou o MCP diretamente — só trabalha com dados já persistidos.

**Design:** cada família de métrica é um **calculator** independente (`PaceCalculator`,
`DistanceCalculator`, `ElevationCalculator`, `ConsistencyCalculator`, `PersonalRecordsCalculator`
etc.), todos implementando uma interface comum, orquestrados por um `AnalyticsService` que monta
o resumo estruturado final.

**SOLID:** Single Responsibility (um calculator por família de métrica) e Open/Closed (novas
métricas = novo calculator, sem alterar os existentes).

---

### 5. Recommendation Engine (`src/recommendations/`)

**Responsabilidade:** aplicar regras de negócio determinísticas sobre a saída do Analytics para
gerar recomendações **estruturadas** (não texto livre).

**Exemplos de regras:**
- Volume semanal aumentou > 20% → sugerir recuperação.
- Vários dias consecutivos de treino → sugerir descanso.
- Pace vem melhorando → destacar evolução.

**Nunca deve:**
- Escrever a recomendação em linguagem natural — devolve algo como
  `Recommendation(code="SUGGEST_RECOVERY", severity="medium", context={...})`, e é o LLM que
  transforma isso em frase.
- Calcular métricas (usa o que o Analytics já calculou).

**Design:** cada regra é uma classe/função `Rule` independente, com uma assinatura comum
(`evaluate(metrics: AnalyticsSummary) -> Recommendation | None`), avaliadas por um
`RecommendationEngine` que as agrega.

**SOLID:** Open/Closed (novas regras = novas classes `Rule`, sem tocar no engine) e Strategy
pattern (cada regra é uma estratégia intercambiável).

---

### 6. AI Layer (`src/llm/`)

**Responsabilidade:** transformar o resumo estruturado (Analytics + Recommendations) em
explicações, insights e respostas em linguagem natural.

**Contrato de entrada** (exemplo, já no formato do pedido original):

```json
{
  "period_distance_km": 42,
  "period_runs": 5,
  "average_pace": "5:18",
  "longest_run_km": 18,
  "fatigue_score": 71,
  "recommendations": [
    {"code": "VOLUME_SPIKE", "label": "Rest tomorrow", "severity": "medium", "context": {}}
  ]
}
```

`period_*` porque o período é parametrizável (semana, mês, ...) — não fica travado em 7 dias.
`recommendations` são objetos estruturados vindos do Recommendation Engine (não texto livre) —
ver seção 5.

**Nunca deve:**
- Consultar o Strava, o MCP, ou o banco de dados diretamente.
- Fazer nenhum cálculo — se um número não vem pronto no resumo, o LLM não o inventa.

**Design:** uma interface `LLMProvider` (`generate(prompt, context) -> str`) com implementações
concretas trocáveis (`OpenAIProvider`, `AzureOpenAIProvider`), e um `PromptBuilder` que monta o
prompt a partir do resumo estruturado — mantendo o "system prompt" que reforça as regras acima
(explicar, nunca calcular) centralizado em um único lugar.

**Persona:** a identidade, tom de voz e regras rígidas do assistente (nome **Nexa**, treinador
motivacional e honesto, sempre PT-BR) estão especificadas em
[`docs/ai_persona.md`](ai_persona.md) — é a fonte de verdade para o `PromptBuilder`.

**SOLID:** Dependency Inversion (o resto do sistema depende de `LLMProvider`, não de um SDK
específico) — troca de OpenAI para Azure OpenAI, ou para outro provider, sem impacto nas demais
camadas.

---

### 7. Chat Interface (`src/chat/`)

**Responsabilidade:** orquestrar a conversa — recebe a pergunta do usuário, decide quais dados de
Analytics/Recommendations são relevantes, monta o contexto, chama a AI Layer, e devolve a
resposta.

**Perguntas suportadas (exemplos):**
- "Como foi meu mês?"
- "Qual foi minha corrida mais rápida?"
- "Estou evoluindo?"
- "Quanto corri este ano?"
- "Qual foi minha maior distância?"
- "Em quais dias costumo correr?"

**Nunca deve:**
- Falar diretamente com o MCP ou com o Strava — sempre via Analytics/Recommendations (que por sua
  vez consultam a Persistence, populada a partir do MCP).

**SOLID:** Single Responsibility — o Chat é puramente orquestração, sem lógica de cálculo nem de
regras de negócio.

---

### 8. API (`src/api/`)

**Responsabilidade:** expor a aplicação via HTTP (FastAPI) — endpoint de callback OAuth2, endpoint
de chat, e futuramente endpoints de dashboard/relatórios. Fina camada de transporte: recebe
request, delega para `services/`, devolve response.

---

### 9. Ingestion + Warehouse — Garmin (`src/ingestion/`, `src/warehouse/`, `transform/`) — em construção

Nova fonte de dados, substituindo o Strava aos poucos (branch `garmin-de`). Arquivos exportados do
Garmin Connect caem em `data/landing/` (ver [`data_sources.md`](data_sources.md)) e viram um
warehouse em camadas no DuckDB:

```
data/landing/ (zip, FIT, JSON)
  │  LocalLandingSource — desce em zips aninhados, sha256 por conteúdo
  ▼
GarminFitParser — SDK oficial, mensagens JSON-safe, sem converter unidade
  ▼
BRONZE (Python)  DuckDbBronzeStore — fit_messages · json_documents · ingestion_manifest · ingestion_runs
  ▼
SILVER (dbt)     tipos, unidades, fuso, pausas, SCD2 das zonas de FC
  ▼
GOLD (dbt)       fct_activity · fct_lap · fct_activity_hr_zone · fct_weekly_load · dim_hr_zones · dim_date
```

- **Bronze não interpreta o dado.** Unidade (semicírculos, m/s), fuso e regra de negócio são da
  silver. Detalhes dos modelos, grão e descobertas em [`transform/README.md`](../transform/README.md).
- **Idempotente por arquivo:** cada carga apaga o que existe daquele `sha256` e insere de novo,
  junto com o manifesto, na mesma transação. Conteúdo já carregado é pulado; `failed` é tentado de novo.
- **Um arquivo ruim não derruba o lote:** vira `failed` no manifesto, com a mensagem de erro.
- **A gold é conciliada com o relógio:** testes do dbt comparam distância, tempo e tempo em zona
  recalculados dos pontos com os totais que o próprio Garmin grava.
- **Orquestração: Airflow** (`orchestration/`, ver [`orchestration/README.md`](../orchestration/README.md)).
  DAG `garmin_pipeline`, manual por padrão (cron opcional): ingestão → short-circuit se não há arquivo novo → dbt com
  uma task por modelo (Cosmos). Pool de 1 vaga porque o DuckDB aceita um só processo escrevendo.
  Sem Airflow, o mesmo pipeline roda à mão: `uv run python -m src.ingestion.cli` e
  `uv run dbt build --project-dir transform --profiles-dir transform`.

### 10. Dashboard — Streamlit (`src/dashboard/`)

`uv run streamlit run src/dashboard/app.py` → http://localhost:8501. Três páginas: **Visão geral**
(volume e minutos em Z4+ por semana, evolução do pace, cartões das últimas 4 semanas × 4 anteriores),
**Atividade** (totais, pace por volta, dinâmica de corrida, tempo em zona) e **Qualidade dos dados**
(conciliação com o relógio, manifesto e execuções da ingestão).

- **Só lê a gold** (e o controle de carga da bronze), por `GoldReader` (`src/warehouse/gold.py`).
  Nenhum cálculo de negócio no dashboard: ele formata e desenha o que o dbt já entregou.
- **Não trava o warehouse.** Cada consulta abre uma conexão DuckDB somente leitura e fecha em
  seguida, com cache de 60 s. Se a ingestão/dbt/DAG estiver escrevendo, a página mostra um aviso em
  vez de erro; sem gold construída, mostra o passo a passo.
- **Dependências no grupo `dashboard`** (streamlit, que traz pandas e altair). O `GoldReader` só
  importa pandas para tipagem, então o `PipelineContainer` continua rodando no ambiente do Airflow.
- **Cores validadas** (contraste e separação dos degraus) para tema claro e escuro; zonas de FC numa
  escala ordinal de um azul só.

### `src/services/`, `src/models/`, `src/config/`

- **`services/`**: casos de uso que coordenam múltiplas camadas (ex.: `SyncActivitiesUseCase` que
  usa MCP + Persistence; `AskQuestionUseCase` que usa Analytics + Recommendations + LLM).
  Mantém a orquestração fora do FastAPI e fora do Chat, reutilizável por ambos.
- **`models/`**: modelos de domínio compartilhados entre camadas (Pydantic), como
  `Activity`, `AnalyticsSummary`, `Recommendation` — o "idioma comum" entre as camadas.
- **`config/`**: configuração via variáveis de ambiente (credenciais Strava, chave de LLM, path do
  banco), centralizada e validada com Pydantic Settings.

---

## Princípios de design aplicados

| Princípio | Onde se aplica |
|---|---|
| **S**ingle Responsibility | Cada camada faz uma coisa; dentro do Analytics, um calculator por métrica; dentro do MCP, uma tool por operação. |
| **O**pen/Closed | Novas métricas (Analytics), novas regras (Recommendations) e novas tools (MCP) são adicionadas sem alterar código existente. |
| **L**iskov Substitution | Qualquer implementação de `Repository`, `LLMProvider` ou `TokenProvider` pode substituir outra sem quebrar o consumidor. |
| **I**nterface Segregation | MCP expõe tools pequenas e específicas ao invés de uma interface gigante (`get_activity_stats()`). |
| **D**ependency Inversion | Camadas superiores dependem de interfaces (`Protocol`/ABC), não de implementações concretas — SQLAlchemy, OpenAI SDK e o cliente HTTP do Strava ficam isolados atrás de abstrações. |

Separação adicional: **domínio** (`models/`, regras em `analytics/` e `recommendations/`) fica
isolado de **infraestrutura** (`database/`, `auth/`, `llm/` nas suas implementações concretas) e
de **integração** (`mcp/`, `api/`). Isso é o que permite os planos de evolução futura abaixo sem
reescrever o núcleo do sistema.

---

## MVP

Escopo mínimo para o projeto ser funcional ponta a ponta:

- OAuth2 (Authentication)
- MCP Server
- SQLite (Persistence)
- Coleta de atividades
- Analytics Engine
- Chat
- AI Layer

**Fora do MVP:** dashboard web.

## Evoluções futuras

A arquitetura em camadas + interfaces foi pensada para viabilizar, sem reescrever o núcleo:

| Evolução | Como a arquitetura viabiliza |
|---|---|
| Dashboard Web / gráficos | Novo consumidor de `services/` e `analytics/` via API — não exige mudança nas camadas de dados. |
| Comparação entre períodos | Já suportado pelo modelo de `Persistence` + `Analytics`; vira uma nova operação no `AnalyticsService`. |
| Sincronização automática | Novo `service` agendado (cron/worker) reutilizando o `SyncActivitiesUseCase` existente. |
| Suporte a Garmin / Polar / Coros / Apple Health | Cada um vira um novo `TokenProvider` + novo MCP Server, ambos implementando as mesmas interfaces já definidas para o Strava. |
| Exportação de relatórios / PDF | Novo consumidor de `AnalyticsSummary`, sem tocar em como as métricas são calculadas. |
| Sistema de metas | Nova entidade de domínio + novas regras no Recommendation Engine. |
| Notificações | Novo `service` que reage a eventos do Recommendation Engine. |
| Ranking de evolução | Nova métrica no Analytics Engine, consumida pelo Dashboard/API. |
| Troca SQLite → PostgreSQL | Troca da implementação concreta dos `Repository`, sem alterar `analytics/`, `recommendations/`, `llm/`, `chat/`. |
