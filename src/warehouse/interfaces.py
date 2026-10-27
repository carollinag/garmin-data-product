"""Contratos do warehouse (DuckDB): escrita na bronze e leitura da gold.

Na bronze, cada `load_*` é atômico por arquivo: apaga o que existir daquele `sha256`,
insere de novo e marca o manifesto na mesma transação — reprocessar nunca duplica.
"""

from typing import TYPE_CHECKING, Protocol

from src.ingestion.interfaces import FitMessages
from src.models.domain import FileStatus, IngestionReport, LandingFile

if TYPE_CHECKING:
    import pandas as pd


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


class WarehouseNotReadyError(Exception):
    """O warehouse ainda não existe ou a gold ainda não foi construída pelo dbt."""


class GoldReader(Protocol):
    """Leitura da gold (e do controle de carga da bronze) para o dashboard.

    Cada método devolve um `pandas.DataFrame`.
    """

    def weekly_load(self) -> "pd.DataFrame": ...

    def activities(self) -> "pd.DataFrame": ...

    def laps(self, activity_id: str) -> "pd.DataFrame": ...

    def hr_zones(self, activity_id: str) -> "pd.DataFrame": ...

    def hr_zone_reconciliation(self) -> "pd.DataFrame": ...

    def ingestion_runs(self, limit: int = 20) -> "pd.DataFrame": ...

    def manifest_summary(self) -> "pd.DataFrame": ...
