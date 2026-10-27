# orchestration/ — Airflow

Orquestra o pipeline: **landing → bronze** (ingestão Python) **→ silver/gold** (dbt, um modelo
por task via [Cosmos](https://github.com/astronomer/astronomer-cosmos)).

```
garmin_pipeline (manual por padrão; agendável por cron; uma execução por vez)
  ingest_landing ──► has_new_data ──► dbt (task group)
  (Python externo)   (short-circuit)   stg_* → int_* → fct_*/dim_*, cada modelo seguido dos seus testes
```

## Subir

Precisa do Docker Desktop rodando. Na primeira vez a imagem leva alguns minutos para ser construída.

```bash
# da raiz do repositório
docker compose -f orchestration/docker-compose.yaml up -d --build
```

Abra **http://localhost:8080** (sem login, é uso local). A DAG `garmin_pipeline` nasce **pausada**:
ligue no botão da lista e dispare com **Trigger** (▶). Para reconstruir a silver/gold sem arquivo
novo (por exemplo, depois de mudar um modelo do dbt), dispare com o parâmetro `force_dbt = true`.

**Agendamento.** Por padrão a DAG só roda quando você dispara. Para rodar sozinha, suba com um cron:

```bash
GARMIN_PIPELINE_SCHEDULE="*/30 * * * *" docker compose -f orchestration/docker-compose.yaml up -d
```

Com agendamento, **ligar a DAG já dispara uma execução** (a do horário mais recente que ainda não
rodou); sem agendamento, ligar não dispara nada.

**Acompanhar ao vivo.** Abra a DAG → clique na execução (coluna do Grid ou lista de runs) → aba
**Graph**: as tasks mudam de cor conforme rodam (cinza = na fila, verde-claro = rodando,
verde = sucesso, rosa = pulada, vermelho = falhou). Clique numa task → **Logs** para ver a saída
dela enquanto roda.

```bash
docker compose -f orchestration/docker-compose.yaml down      # parar (mantém o histórico)
docker compose -f orchestration/docker-compose.yaml down -v   # parar e apagar o histórico do Airflow
```

## Decisões

- **Dois ambientes Python na mesma imagem.** Com as constraints oficiais do Airflow 3.3.2, o
  `dbt-core` 1.12 não resolve (o Airflow fixa versões de `pathspec`, `jsonschema`... incompatíveis
  com o dbt). Então o Airflow e o Cosmos ficam no ambiente da imagem, e a ingestão + dbt num ambiente
  separado (`/opt/venvs/pipeline`), instalado do `uv.lock` **só com as dependências base** — o grupo
  `app` (fastapi, SDKs de LLM, MCP) fica de fora. A ingestão roda com `@task.external_python` via
  `PipelineContainer` (que não importa o app) e o Cosmos chama o `dbt` desse ambiente
  (`dbt_executable_path`).
- **Pool `duckdb_writer` com 1 vaga.** O DuckDB aceita um processo escrevendo por vez, e o Cosmos
  cria uma task por modelo, que o Airflow rodaria em paralelo. O pool serializa as escritas.
- **Termina cedo sem dado novo.** `has_new_data` é um short-circuit: se a ingestão não carregou
  nenhum arquivo, o dbt é pulado (aparece como *skipped*, não como erro).
- **Testes do dbt como tasks.** Um teste que falha (por exemplo, uma conciliação com o relógio)
  bloqueia os modelos que dependem dele, e a falha aparece na task certa.
- **Retentativas.** 2 tentativas, a cada 2 min, para o caso de o arquivo estar travado por outro
  programa por alguns instantes.

## Cuidados

- **Desconecte o DBeaver enquanto a DAG roda.** O arquivo `data/warehouse.duckdb` é o mesmo, montado
  dentro do container. Não confie no lock do DuckDB entre o macOS e o container.
- **Memória.** O Docker Desktop precisa de pelo menos 4 GB (Settings → Resources).
- `PIPELINE_DATA_DIR` troca a pasta de dados montada (padrão `../data`). Use para testar com dados
  sintéticos sem mexer nos reais.

## Verificar sem abrir a UI

```bash
# DAG sem erro de import
docker compose -f orchestration/docker-compose.yaml run --rm airflow-apiserver airflow dags list-import-errors

# Executa a DAG inteira uma vez, no terminal, sem scheduler
docker compose -f orchestration/docker-compose.yaml run --rm airflow-apiserver \
  airflow dags test garmin_pipeline
```
