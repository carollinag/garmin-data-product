"""Resumo do período para os cartões da visão geral, a partir de tabelas já prontas da gold.

Período = as últimas N semanas do calendário (inclui a semana atual, mesmo incompleta),
comparado com as N semanas anteriores.
"""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class PeriodSummary:
    runs: int
    run_distance_km: float
    high_intensity_min: float
    run_pace_min_km: float | None


@dataclass(frozen=True)
class PeriodComparison:
    weeks: int
    current: PeriodSummary
    previous: PeriodSummary | None


def _summarize(weeks: pd.DataFrame, activities: pd.DataFrame) -> PeriodSummary:
    start, end = weeks["week_start"].min(), weeks["week_start"].max() + pd.Timedelta(days=7)
    dates = pd.to_datetime(activities["activity_date"])
    runs = activities[(activities["sport"] == "running") & (dates >= start) & (dates < end)]
    distance = runs["distance_km"].sum()
    return PeriodSummary(
        runs=int(weeks["runs_count"].sum()),
        run_distance_km=float(weeks["run_distance_km"].sum()),
        high_intensity_min=float(weeks["high_intensity_min"].sum()),
        # Pace do período ponderado pela distância: tempo total / distância total.
        run_pace_min_km=float(runs["moving_time_s"].sum() / 60 / distance) if distance else None,
    )


def compare_periods(
    weekly: pd.DataFrame, activities: pd.DataFrame, weeks: int = 4
) -> PeriodComparison:
    weekly = weekly.assign(week_start=pd.to_datetime(weekly["week_start"])).sort_values(
        "week_start"
    )
    current = weekly.tail(weeks)
    previous = weekly.iloc[-2 * weeks : -weeks]
    return PeriodComparison(
        weeks=weeks,
        current=_summarize(current, activities),
        previous=_summarize(previous, activities) if len(previous) == weeks else None,
    )
