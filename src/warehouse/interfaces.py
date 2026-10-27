"""Contrato da camada bronze do warehouse (DuckDB).

Cada `load_*` é atômico por arquivo: apaga o que existir daquele `sha256`,
insere de novo e marca o manifesto na mesma transação — reprocessar nunca duplica.
"""

from typing import Protocol

from src.ingestion.interfaces import FitMessages
from src.models.domain import FileStatus, IngestionReport, LandingFile


class WarehouseLockedError(Exception):
    """Outro processo (DBeaver, dbt, outra ingestão) está com o arquivo do warehouse aberto."""


class BronzeStore(Protocol):
    def start_run(self) -> int: ...

    def is_processed(self, sha256: str) -> bool: ...

    def load_fit(self, run_id: int, file: LandingFile, messages: FitMessages) -> int: ...

    def load_json(self, run_id: int, file: LandingFile) -> int: ...

    def record_file(
        self, run_id: int, file: LandingFile, status: FileStatus, error: str | None = None
    ) -> None: ...

    def finish_run(self, report: IngestionReport) -> None: ...
