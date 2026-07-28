"""Contrato do Analytics Engine. Ver docs/architecture.md — seção 4.

Toda a matemática do sistema mora atrás destas interfaces. MetricCalculator é a
unidade de responsabilidade única: um calculator por família de métrica
(pace, distância, elevação, consistência, recordes, ...).
"""

from typing import Protocol

from src.models.domain import Activity, MetricTrend, PeriodMetrics, PersonalRecords


class MetricCalculator(Protocol):
    def calculate(self, activities: list[Activity]) -> dict[str, float | int | str]: ...


class AnalyticsService(Protocol):
    def summarize_period(self, activities: list[Activity]) -> PeriodMetrics: ...

    def personal_records(self, activities: list[Activity]) -> PersonalRecords: ...

    def evolution(self, current: PeriodMetrics, previous: PeriodMetrics) -> list[MetricTrend]: ...

    def fatigue_score(
        self, current: PeriodMetrics, previous: PeriodMetrics | None
    ) -> float: ...
