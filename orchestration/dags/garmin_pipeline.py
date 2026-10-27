"""Pipeline Garmin: landing → bronze (ingestão Python) → silver/gold (dbt via Cosmos).

Por padrão só roda manualmente (▶ Trigger na UI). Para agendar, defina GARMIN_PIPELINE_SCHEDULE
com um cron (ex.: "*/30 * * * *"). Termina cedo se não chegou arquivo novo (o mesmo padrão
"aborta se não há dado novo" de pipelines incrementais). `force_dbt` reconstrói a silver/gold
mesmo sem dado novo — útil depois de mudar um modelo.

Todas as tasks usam o pool `duckdb_writer` (1 vaga): o DuckDB aceita um só processo
escrevendo, e o Cosmos cria uma task por modelo, que senão rodariam em paralelo.
"""

import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow.sdk import Param, dag, get_current_context, task
from cosmos import DbtTaskGroup, ExecutionConfig, ProfileConfig, ProjectConfig, RenderConfig

PROJECT_DIR = Path(os.environ.get("PIPELINE_PROJECT_DIR", "/opt/project"))
PIPELINE_VENV = Path("/opt/venvs/pipeline/bin")
DUCKDB_POOL = "duckdb_writer"
SCHEDULE = os.environ.get("GARMIN_PIPELINE_SCHEDULE") or None


@dag(
    schedule=SCHEDULE,
    start_date=datetime(2026, 10, 1),
    catchup=False,
    max_active_runs=1,
    params={"force_dbt": Param(False, type="boolean")},
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2), "pool": DUCKDB_POOL},
    tags=["garmin", "dbt"],
)
def garmin_pipeline():
    @task.external_python(python=str(PIPELINE_VENV / "python"), expect_airflow=False)
    def ingest_landing() -> dict:
        import sys

        sys.path.insert(0, "/opt/project")
        from src.services.pipeline_container import build_pipeline_container

        report = build_pipeline_container().ingest_landing.run()
        print(report.model_dump_json(indent=2))
        return report.model_dump()

    @task.short_circuit
    def has_new_data(report: dict) -> bool:
        if report["files_failed"]:
            print(
                f"{report['files_failed']} arquivo(s) falharam — ver "
                "bronze.ingestion_manifest where status = 'failed'."
            )
        return report["files_loaded"] > 0 or get_current_context()["params"]["force_dbt"]

    dbt = DbtTaskGroup(
        group_id="dbt",
        project_config=ProjectConfig(PROJECT_DIR / "transform"),
        profile_config=ProfileConfig(
            profile_name="garmin_warehouse",
            target_name="dev",
            profiles_yml_filepath=PROJECT_DIR / "transform" / "profiles.yml",
        ),
        execution_config=ExecutionConfig(dbt_executable_path=str(PIPELINE_VENV / "dbt")),
        # Testes que olham dois modelos (ex.: relationships) viram tasks próprias, depois de
        # ambos; senão rodariam junto com o primeiro modelo, antes de o segundo existir.
        render_config=RenderConfig(should_detach_multiple_parents_tests=True),
    )

    has_new_data(ingest_landing()) >> dbt


garmin_pipeline()
