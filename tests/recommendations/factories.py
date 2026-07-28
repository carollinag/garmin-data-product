"""Helpers de teste compartilhados entre os testes de recommendations/."""

from datetime import UTC, date, datetime

from src.models.domain import Activity, PeriodMetrics, RecommendationContext


def activity(**overrides: object) -> Activity:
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


def metrics(**overrides: object) -> PeriodMetrics:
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


def context(**overrides: object) -> RecommendationContext:
    defaults = dict(current=metrics())
    return RecommendationContext(**{**defaults, **overrides})
