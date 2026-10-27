import subprocess
import sys

from src.config.settings import Settings
from src.services.container import Container
from src.services.pipeline_container import PipelineContainer, build_pipeline_container

_APP_MODULES = (
    "fastapi", "openai", "anthropic", "mcp", "httpx", "sqlalchemy", "src.llm", "src.mcp",
    "pandas", "streamlit",
)


def _settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        landing_dir=str(tmp_path / "landing"),
        warehouse_path=str(tmp_path / "warehouse.duckdb"),
    )


def test_pipeline_container_does_not_import_app_dependencies() -> None:
    # Processo novo: no processo do pytest outros testes já importaram o app inteiro.
    code = (
        "import sys; import src.services.pipeline_container; "
        f"print([m for m in {_APP_MODULES!r} if m in sys.modules])"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )

    assert result.stdout.strip() == "[]"


def test_pipeline_container_runs_ingestion_on_empty_landing(tmp_path) -> None:
    container = build_pipeline_container(_settings(tmp_path))

    report = container.ingest_landing.run()

    assert (report.run_id, report.files_seen) == (1, 0)
    container.bronze_store.close()


def test_app_container_reuses_pipeline_pieces() -> None:
    assert issubclass(Container, PipelineContainer)
