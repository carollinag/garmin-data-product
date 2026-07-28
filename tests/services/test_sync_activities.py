from datetime import UTC, datetime

from src.models.domain import Activity
from src.services.sync_activities import SyncActivitiesUseCase


def _activity(**overrides: object) -> Activity:
    defaults = dict(
        id=1,
        athlete_id=42,
        name="Corrida",
        sport_type="Run",
        distance_km=10.0,
        moving_time_s=3000,
        elapsed_time_s=3100,
        total_elevation_gain_m=50.0,
        start_date=datetime(2026, 7, 20, 8, 0, tzinfo=UTC),
        average_speed_kmh=12.0,
        max_speed_kmh=15.0,
    )
    return Activity(**{**defaults, **overrides})


class _FakeStravaDataSource:
    def __init__(self, pages: list[list[Activity]]) -> None:
        self._pages = pages
        self.requested_pages: list[int] = []

    def get_last_activity(self, athlete_id: int):
        raise NotImplementedError

    def get_activities(
        self, athlete_id: int, page: int = 1, per_page: int = 30
    ) -> list[Activity]:
        self.requested_pages.append(page)
        index = page - 1
        return self._pages[index] if index < len(self._pages) else []

    def get_activity(self, athlete_id: int, activity_id: int):
        raise NotImplementedError

    def get_activity_stream(self, athlete_id: int, activity_id: int, keys: list[str]):
        raise NotImplementedError

    def get_week_activities(self, athlete_id: int):
        raise NotImplementedError

    def get_month_activities(self, athlete_id: int):
        raise NotImplementedError

    def get_personal_records(self, athlete_id: int):
        raise NotImplementedError


class _FakeActivityRepository:
    def __init__(self) -> None:
        self.saved: list[Activity] = []

    def save(self, activity: Activity) -> None:
        self.saved.append(activity)

    def get_by_id(self, activity_id: int):
        raise NotImplementedError

    def list_by_period(self, athlete_id: int, start, end):
        raise NotImplementedError

    def list_all(self, athlete_id: int):
        raise NotImplementedError


def test_sync_saves_all_activities_across_pages() -> None:
    page_1 = [_activity(id=1), _activity(id=2)]
    page_2 = [_activity(id=3)]
    data_source = _FakeStravaDataSource([page_1, page_2])
    repository = _FakeActivityRepository()

    synced = SyncActivitiesUseCase(data_source, repository).run(athlete_id=42, per_page=2)

    assert synced == 3
    assert [a.id for a in repository.saved] == [1, 2, 3]
    assert data_source.requested_pages == [1, 2, 3]


def test_sync_stops_at_first_empty_page() -> None:
    data_source = _FakeStravaDataSource([[_activity(id=1)], []])
    repository = _FakeActivityRepository()

    synced = SyncActivitiesUseCase(data_source, repository).run(athlete_id=42, max_pages=5)

    assert synced == 1
    assert data_source.requested_pages == [1, 2]


def test_sync_respects_max_pages() -> None:
    data_source = _FakeStravaDataSource(
        [[_activity(id=1)], [_activity(id=2)], [_activity(id=3)]]
    )
    repository = _FakeActivityRepository()

    synced = SyncActivitiesUseCase(data_source, repository).run(athlete_id=42, max_pages=2)

    assert synced == 2
    assert data_source.requested_pages == [1, 2]
