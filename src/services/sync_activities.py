"""Único ponto de contato entre MCP e Persistence — nenhuma outra camada faz essa ponte.

Busca atividades via StravaDataSource (MCP) e grava via ActivityRepository
(Persistence), paginando até não haver mais resultados ou atingir o limite.
"""

from src.database.interfaces import ActivityRepository
from src.mcp.interfaces import StravaDataSource

_DEFAULT_MAX_PAGES = 5
_DEFAULT_PER_PAGE = 100


class SyncActivitiesUseCase:
    def __init__(
        self, data_source: StravaDataSource, activity_repository: ActivityRepository
    ) -> None:
        self._data_source = data_source
        self._activity_repository = activity_repository

    def run(
        self,
        athlete_id: int,
        max_pages: int = _DEFAULT_MAX_PAGES,
        per_page: int = _DEFAULT_PER_PAGE,
    ) -> int:
        synced = 0
        for page in range(1, max_pages + 1):
            activities = self._data_source.get_activities(
                athlete_id, page=page, per_page=per_page
            )
            if not activities:
                break
            for activity in activities:
                self._activity_repository.save(activity)
                synced += 1
        return synced
