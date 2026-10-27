"""CLI da ingestão: carrega tudo que for novo na landing para a bronze.

Rodar com: uv run python -m src.ingestion.cli

Pode rodar quantas vezes quiser — arquivo já carregado é pulado (pelo sha256 do
conteúdo) e arquivo que falhou é tentado de novo. Os detalhes de cada arquivo
ficam em `bronze.ingestion_manifest`; o resumo da execução em `bronze.ingestion_runs`.
"""

from src.services.pipeline_container import build_pipeline_container
from src.warehouse.interfaces import WarehouseLockedError


def main() -> None:
    container = build_pipeline_container()
    try:
        report = container.ingest_landing.run()
    except WarehouseLockedError:
        print(
            "O warehouse está aberto em outro programa (DBeaver? dbt?). "
            "Desconecte e rode de novo."
        )
        raise SystemExit(1) from None
    print(report.model_dump_json(indent=2))
    if report.files_failed:
        print(
            f"{report.files_failed} arquivo(s) falharam — ver "
            "`select * from bronze.ingestion_manifest where status = 'failed'`."
        )


if __name__ == "__main__":
    main()
