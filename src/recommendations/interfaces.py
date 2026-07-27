"""Contrato do Recommendation Engine. Ver docs/architecture.md — seção 5.

Cada Rule é uma estratégia isolada e independente (Strategy pattern). O engine
só agrega o que as regras decidem — nunca decide nada sozinho.
"""

from typing import Protocol

from src.models.domain import PeriodMetrics, Recommendation


class Rule(Protocol):
    def evaluate(self, metrics: PeriodMetrics) -> Recommendation | None: ...


class RecommendationEngine(Protocol):
    def evaluate_all(self, metrics: PeriodMetrics) -> list[Recommendation]: ...
