"""Contrato da camada de MCP Server. Ver docs/architecture.md — seção 2.

StravaDataSource é o que as tools do FastMCP chamam por trás. Cada método mapeia
1:1 para uma tool MCP — nenhuma delas calcula nada, só busca e normaliza dados.
"""

from typing import Protocol

from src.models.domain import Activity, PersonalRecords, Stream


class StravaDataSource(Protocol):
    def get_last_activity(self, athlete_id: int) -> Activity | None: ...

    def get_activities(
        self, athlete_id: int, page: int = 1, per_page: int = 30
    ) -> list[Activity]: ...

    def get_activity(self, athlete_id: int, activity_id: int) -> Activity: ...

    def get_activity_stream(
        self, athlete_id: int, activity_id: int, keys: list[str]
    ) -> list[Stream]: ...

    def get_week_activities(self, athlete_id: int) -> list[Activity]: ...

    def get_month_activities(self, athlete_id: int) -> list[Activity]: ...

    def get_personal_records(self, athlete_id: int) -> PersonalRecords: ...
