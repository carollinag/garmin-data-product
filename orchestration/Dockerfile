FROM apache/airflow:3.3.2-python3.12

COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /usr/local/bin/uv

RUN pip install --no-cache-dir \
        "apache-airflow==3.3.2" \
        "astronomer-cosmos==1.15.1" \
        --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.3.2/constraints-3.12.txt"

# Ambiente separado para o pipeline (ingestão + dbt), só com as dependências base do uv.lock
# (sem o grupo "app"). Não dá para usar o ambiente do Airflow: com as constraints oficiais do
# Airflow 3.3.2, o dbt-core 1.12 não resolve (pathspec, jsonschema... fixados em versões
# incompatíveis) — e sem as constraints o Airflow roda com versões que ninguém testou.
USER root
RUN mkdir -p /opt/venvs /opt/project && chown airflow:root /opt/venvs /opt/project
USER airflow

ENV UV_PROJECT_ENVIRONMENT=/opt/venvs/pipeline \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy
COPY --chown=airflow:root pyproject.toml uv.lock /opt/project/
RUN cd /opt/project && uv sync --frozen --no-default-groups --no-install-project --python /usr/python/bin/python3.12
