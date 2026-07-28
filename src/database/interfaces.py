"""Contrato da camada de Persistence (Repository pattern). Ver docs/architecture.md — seção 3.

Camadas acima dependem só destas interfaces, nunca do SQLAlchemy diretamente —
é isso que permite trocar SQLite por PostgreSQL sem tocar em Analytics/MCP.
"""

from datetime import date
from typing import Protocol

from src.models.domain import Activity, Athlete, PeriodMetrics, Split, Stream


class ActivityRepository(Protocol):
    def save(self, activity: Activity) -> None: ...

    def get_by_id(self, activity_id: int) -> Activity | None: ...

    def list_by_period(self, athlete_id: int, start: date, end: date) -> list[Activity]: ...

    def list_all(self, athlete_id: int) -> list[Activity]: ...


class AthleteRepository(Protocol):
    def save(self, athlete: Athlete) -> None: ...

    def get_by_id(self, athlete_id: int) -> Athlete | None: ...


class SplitRepository(Protocol):
    def save_many(self, splits: list[Split]) -> None: ...

    def list_by_activity(self, activity_id: int) -> list[Split]: ...


class StreamRepository(Protocol):
    def save_many(self, streams: list[Stream]) -> None: ...

    def list_by_activity(self, activity_id: int) -> list[Stream]: ...


class PeriodMetricsRepository(Protocol):
    """Cache de resumos de período (a "Activity Summary" do escopo original)."""

    def save(self, athlete_id: int, period_type: str, metrics: PeriodMetrics) -> None: ...

    def get(
        self, athlete_id: int, period_type: str, start: date, end: date
    ) -> PeriodMetrics | None: ...
