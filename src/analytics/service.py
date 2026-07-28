"""Orquestra os calculators em um resumo único. Satisfaz o Protocol AnalyticsService."""

from datetime import UTC, date, datetime

from src.analytics.calculators import (
    ConsistencyCalculator,
    DistanceCalculator,
    ElevationCalculator,
    FrequencyCalculator,
    PaceCalculator,
    TimeCalculator,
)
from src.analytics.interfaces import MetricCalculator
from src.analytics.pace import format_pace, pace_to_seconds
from src.models.domain import Activity, MetricTrend, PeriodMetrics, PersonalRecords

_RUN_SPORT_TYPES = {"Run", "TrailRun", "VirtualRun"}


class DefaultAnalyticsService:
    def __init__(self, calculators: list[MetricCalculator] | None = None) -> None:
        self._calculators = calculators or [
            DistanceCalculator(),
            PaceCalculator(),
            TimeCalculator(),
            ElevationCalculator(),
            FrequencyCalculator(),
            ConsistencyCalculator(),
        ]

    def summarize_period(self, activities: list[Activity]) -> PeriodMetrics:
        runs = _only_runs(activities)

        merged: dict = {}
        for calculator in self._calculators:
            merged.update(calculator.calculate(runs))

        period_start, period_end = _period_bounds(runs)
        return PeriodMetrics(period_start=period_start, period_end=period_end, **merged)

    def personal_records(self, activities: list[Activity]) -> PersonalRecords:
        runs = _only_runs(activities)
        if not runs:
            return PersonalRecords(
                longest_run_km=0.0,
                fastest_pace="0:00",
                highest_elevation_gain_m=0.0,
                longest_moving_time_s=0,
            )

        paced = [a for a in runs if a.distance_km > 0]
        fastest_pace = (
            format_pace(min(a.moving_time_s / a.distance_km for a in paced)) if paced else "0:00"
        )

        return PersonalRecords(
            longest_run_km=round(max(a.distance_km for a in runs), 2),
            fastest_pace=fastest_pace,
            highest_elevation_gain_m=round(max(a.total_elevation_gain_m for a in runs), 1),
            longest_moving_time_s=max(a.moving_time_s for a in runs),
        )

    def evolution(self, current: PeriodMetrics, previous: PeriodMetrics) -> list[MetricTrend]:
        return [
            _trend("distance_km", current.total_distance_km, previous.total_distance_km),
            _trend(
                "pace_seconds_per_km",
                pace_to_seconds(current.average_pace),
                pace_to_seconds(previous.average_pace),
            ),
        ]

    def fatigue_score(self, current: PeriodMetrics, previous: PeriodMetrics | None) -> float:
        """Heurística simplificada (não é um índice fisiológico real de fadiga):

        baseline 50, ajustado por quanto o volume desta semana variou em relação
        à anterior. Sem período anterior para comparar, fica no baseline neutro.
        """
        if previous is None or previous.total_distance_km <= 0:
            return 50.0

        volume_change_pct = (
            (current.total_distance_km - previous.total_distance_km)
            / previous.total_distance_km
            * 100
        )
        return round(min(100.0, max(0.0, 50 + volume_change_pct)), 1)


def _only_runs(activities: list[Activity]) -> list[Activity]:
    return [a for a in activities if a.sport_type in _RUN_SPORT_TYPES]


def _period_bounds(activities: list[Activity]) -> tuple[date, date]:
    if not activities:
        today = datetime.now(UTC).date()
        return today, today

    dates = [a.start_date.date() for a in activities]
    return min(dates), max(dates)


def _trend(metric: str, current: float, previous: float) -> MetricTrend:
    if previous == 0:
        change_pct = 0.0 if current == 0 else 100.0
    else:
        change_pct = round((current - previous) / previous * 100, 1)

    if current > previous:
        direction = "up"
    elif current < previous:
        direction = "down"
    else:
        direction = "stable"

    return MetricTrend(
        metric=metric,
        current_value=current,
        previous_value=previous,
        change_pct=change_pct,
        direction=direction,
    )
