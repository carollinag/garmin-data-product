"""Caso de uso da ingestão: landing → bronze, um arquivo por vez.

Um arquivo ruim vira `failed` no manifesto e a execução segue — nunca derruba
o lote inteiro. Arquivo já carregado (mesmo sha256) é pulado; `failed` é
tentado de novo na próxima execução.
"""

from src.ingestion.interfaces import FitParser, LandingSource
from src.models.domain import IngestionReport, LandingFile
from src.warehouse.interfaces import BronzeStore


class IngestLandingUseCase:
    def __init__(
        self, source: LandingSource, fit_parser: FitParser, bronze_store: BronzeStore
    ) -> None:
        self._source = source
        self._fit_parser = fit_parser
        self._bronze_store = bronze_store

    def run(self) -> IngestionReport:
        report = IngestionReport(run_id=self._bronze_store.start_run())

        for file in self._source.list_files():
            report.files_seen += 1
            if self._bronze_store.is_processed(file.sha256):
                report.files_skipped += 1
                continue
            self._ingest(file, report)

        self._bronze_store.finish_run(report)
        return report

    def _ingest(self, file: LandingFile, report: IngestionReport) -> None:
        if file.kind == "other":
            self._bronze_store.record_file(report.run_id, file, "ignored")
            report.files_ignored += 1
            return

        try:
            if file.kind == "fit":
                rows = self._bronze_store.load_fit(
                    report.run_id, file, self._fit_parser.parse(file.content)
                )
            else:
                rows = self._bronze_store.load_json(report.run_id, file)
        except Exception as error:
            self._bronze_store.record_file(
                report.run_id, file, "failed", f"{type(error).__name__}: {error}"
            )
            report.files_failed += 1
            return

        report.files_loaded += 1
        report.rows_loaded += rows
