from datetime import UTC, date, datetime

from src.database.repositories import (
    SqlAlchemyActivityRepository,
    SqlAlchemyAthleteRepository,
    SqlAlchemyPeriodMetricsRepository,
    SqlAlchemySplitRepository,
    SqlAlchemyStreamRepository,
)
from src.models.domain import Activity, Athlete, PeriodMetrics, Split, Stream


def _activity(**overrides: object) -> Activity:
    defaults = dict(
        id=1,
        athlete_id=42,
        name="Corrida matinal",
        sport_type="Run",
        distance_km=10.0,
        moving_time_s=3000,
        elapsed_time_s=3100,
        total_elevation_gain_m=120.0,
        start_date=datetime(2026, 7, 20, 10, 0, 0, tzinfo=UTC),
        average_speed_kmh=12.0,
        max_speed_kmh=16.0,
    )
    return Activity(**{**defaults, **overrides})


def _metrics(**overrides: object) -> PeriodMetrics:
    defaults = dict(
        period_start=date(2026, 7, 13),
        period_end=date(2026, 7, 19),
        total_distance_km=42.0,
        runs_count=5,
        average_pace="5:18",
        max_pace="4:50",
        min_pace="6:00",
        total_moving_time_s=15000,
        average_moving_time_s=3000,
        total_elevation_gain_m=300.0,
        longest_run_km=18.0,
        fastest_run_pace="4:50",
        most_active_weekday="Saturday",
        consistency_score=0.8,
    )
    return PeriodMetrics(**{**defaults, **overrides})


def test_athlete_repository_round_trip(session_factory) -> None:
    repo = SqlAlchemyAthleteRepository(session_factory)
    athlete = Athlete(id=42, username="maria", firstname="Maria", lastname="Carollina")

    repo.save(athlete)

    assert repo.get_by_id(42) == athlete


def test_athlete_repository_returns_none_when_missing(session_factory) -> None:
    repo = SqlAlchemyAthleteRepository(session_factory)

    assert repo.get_by_id(999) is None


def test_activity_repository_save_and_get_round_trip(session_factory) -> None:
    SqlAlchemyAthleteRepository(session_factory).save(Athlete(id=42))
    repo = SqlAlchemyActivityRepository(session_factory)
    activity = _activity()

    repo.save(activity)

    assert repo.get_by_id(1) == activity


def test_activity_repository_save_is_idempotent_upsert(session_factory) -> None:
    SqlAlchemyAthleteRepository(session_factory).save(Athlete(id=42))
    repo = SqlAlchemyActivityRepository(session_factory)

    repo.save(_activity())
    repo.save(_activity(name="Corrida matinal (atualizada)"))

    assert repo.get_by_id(1).name == "Corrida matinal (atualizada)"
    assert len(repo.list_all(42)) == 1


def test_activity_repository_list_by_period_filters_by_date_range(session_factory) -> None:
    SqlAlchemyAthleteRepository(session_factory).save(Athlete(id=42))
    repo = SqlAlchemyActivityRepository(session_factory)
    repo.save(_activity(id=1, start_date=datetime(2026, 7, 10, 8, 0, tzinfo=UTC)))
    repo.save(_activity(id=2, start_date=datetime(2026, 7, 20, 8, 0, tzinfo=UTC)))
    repo.save(_activity(id=3, start_date=datetime(2026, 8, 1, 8, 0, tzinfo=UTC)))

    result = repo.list_by_period(42, date(2026, 7, 1), date(2026, 7, 31))

    assert [a.id for a in result] == [1, 2]


def test_activity_repository_list_all_orders_by_start_date(session_factory) -> None:
    SqlAlchemyAthleteRepository(session_factory).save(Athlete(id=42))
    repo = SqlAlchemyActivityRepository(session_factory)
    repo.save(_activity(id=2, start_date=datetime(2026, 7, 20, 8, 0, tzinfo=UTC)))
    repo.save(_activity(id=1, start_date=datetime(2026, 7, 10, 8, 0, tzinfo=UTC)))

    result = repo.list_all(42)

    assert [a.id for a in result] == [1, 2]


def test_split_repository_save_many_replaces_existing_for_activity(session_factory) -> None:
    SqlAlchemyAthleteRepository(session_factory).save(Athlete(id=42))
    SqlAlchemyActivityRepository(session_factory).save(_activity())
    repo = SqlAlchemySplitRepository(session_factory)

    repo.save_many(
        [
            Split(
                activity_id=1,
                split_index=1,
                distance_km=1.0,
                elapsed_time_s=300,
                average_speed_kmh=12.0,
                elevation_difference_m=5.0,
            )
        ]
    )
    repo.save_many(
        [
            Split(
                activity_id=1,
                split_index=1,
                distance_km=1.0,
                elapsed_time_s=290,
                average_speed_kmh=12.4,
                elevation_difference_m=5.0,
            ),
            Split(
                activity_id=1,
                split_index=2,
                distance_km=1.0,
                elapsed_time_s=295,
                average_speed_kmh=12.2,
                elevation_difference_m=3.0,
            ),
        ]
    )

    splits = repo.list_by_activity(1)

    assert [s.split_index for s in splits] == [1, 2]
    assert splits[0].elapsed_time_s == 290


def test_stream_repository_save_many_replaces_existing_for_activity(session_factory) -> None:
    SqlAlchemyAthleteRepository(session_factory).save(Athlete(id=42))
    SqlAlchemyActivityRepository(session_factory).save(_activity())
    repo = SqlAlchemyStreamRepository(session_factory)

    repo.save_many([Stream(activity_id=1, type="heartrate", data=[120.0, 130.0])])
    repo.save_many([Stream(activity_id=1, type="heartrate", data=[125.0, 135.0, 140.0])])

    streams = repo.list_by_activity(1)

    assert len(streams) == 1
    assert streams[0].data == [125.0, 135.0, 140.0]


def test_period_metrics_repository_save_and_get(session_factory) -> None:
    repo = SqlAlchemyPeriodMetricsRepository(session_factory)
    metrics = _metrics()

    repo.save(42, "week", metrics)

    assert repo.get(42, "week", metrics.period_start, metrics.period_end) == metrics


def test_period_metrics_repository_save_overwrites_existing(session_factory) -> None:
    repo = SqlAlchemyPeriodMetricsRepository(session_factory)
    metrics = _metrics()
    repo.save(42, "week", metrics)

    updated = metrics.model_copy(update={"total_distance_km": 50.0})
    repo.save(42, "week", updated)

    result = repo.get(42, "week", metrics.period_start, metrics.period_end)
    assert result.total_distance_km == 50.0


def test_period_metrics_repository_get_returns_none_when_missing(session_factory) -> None:
    repo = SqlAlchemyPeriodMetricsRepository(session_factory)

    assert repo.get(42, "week", date(2026, 7, 13), date(2026, 7, 19)) is None
