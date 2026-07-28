from datetime import UTC, date, datetime

from src.analytics.service import DefaultAnalyticsService
from src.models.domain import Activity, PeriodMetrics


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


def _metrics(**overrides: object) -> PeriodMetrics:
    defaults = dict(
        period_start=date(2026, 7, 13),
        period_end=date(2026, 7, 19),
        total_distance_km=40.0,
        runs_count=4,
        average_pace="5:30",
        max_pace="6:00",
        min_pace="5:00",
        total_moving_time_s=12000,
        average_moving_time_s=3000,
        total_elevation_gain_m=200.0,
        longest_run_km=12.0,
        fastest_run_pace="5:00",
        most_active_weekday="Saturday",
        consistency_score=0.7,
    )
    return PeriodMetrics(**{**defaults, **overrides})


def test_summarize_period_ignores_non_running_activities() -> None:
    service = DefaultAnalyticsService()
    activities = [
        _activity(id=1, sport_type="Run", distance_km=10.0),
        _activity(id=2, sport_type="Ride", distance_km=40.0),
    ]

    metrics = service.summarize_period(activities)

    assert metrics.total_distance_km == 10.0
    assert metrics.runs_count == 1


def test_summarize_period_bounds_match_activity_dates() -> None:
    service = DefaultAnalyticsService()
    activities = [
        _activity(id=1, start_date=datetime(2026, 7, 13, 8, 0, tzinfo=UTC)),
        _activity(id=2, start_date=datetime(2026, 7, 19, 8, 0, tzinfo=UTC)),
    ]

    metrics = service.summarize_period(activities)

    assert metrics.period_start == date(2026, 7, 13)
    assert metrics.period_end == date(2026, 7, 19)


def test_personal_records_returns_zeroes_when_no_runs() -> None:
    service = DefaultAnalyticsService()

    records = service.personal_records([_activity(sport_type="Ride")])

    assert records.longest_run_km == 0.0
    assert records.fastest_pace == "0:00"


def test_personal_records_picks_extremes_across_runs() -> None:
    service = DefaultAnalyticsService()
    activities = [
        _activity(id=1, distance_km=10.0, moving_time_s=3000, total_elevation_gain_m=100.0),
        _activity(id=2, distance_km=21.0, moving_time_s=7200, total_elevation_gain_m=50.0),
    ]

    records = service.personal_records(activities)

    assert records.longest_run_km == 21.0
    assert records.highest_elevation_gain_m == 100.0
    assert records.longest_moving_time_s == 7200
    assert records.fastest_pace == "5:00"


def test_evolution_reports_direction_and_change_pct() -> None:
    service = DefaultAnalyticsService()
    previous = _metrics(total_distance_km=40.0, average_pace="5:30")
    current = _metrics(total_distance_km=50.0, average_pace="5:15")

    trends = {trend.metric: trend for trend in service.evolution(current, previous)}

    assert trends["distance_km"].direction == "up"
    assert trends["distance_km"].change_pct == 25.0
    assert trends["pace_seconds_per_km"].direction == "down"
    assert trends["pace_seconds_per_km"].current_value == 315.0
    assert trends["pace_seconds_per_km"].previous_value == 330.0


def test_fatigue_score_is_neutral_without_previous_period() -> None:
    service = DefaultAnalyticsService()

    assert service.fatigue_score(_metrics(), None) == 50.0


def test_fatigue_score_rises_with_volume_spike() -> None:
    service = DefaultAnalyticsService()
    previous = _metrics(total_distance_km=40.0)
    current = _metrics(total_distance_km=60.0)  # +50%

    assert service.fatigue_score(current, previous) == 100.0


def test_fatigue_score_falls_with_volume_cutback() -> None:
    service = DefaultAnalyticsService()
    previous = _metrics(total_distance_km=40.0)
    current = _metrics(total_distance_km=20.0)  # -50%

    assert service.fatigue_score(current, previous) == 0.0


def test_fatigue_score_stays_near_baseline_for_stable_volume() -> None:
    service = DefaultAnalyticsService()
    previous = _metrics(total_distance_km=40.0)
    current = _metrics(total_distance_km=40.0)

    assert service.fatigue_score(current, previous) == 50.0
