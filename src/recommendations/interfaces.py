"""Contrato do Recommendation Engine. Ver docs/architecture.md — seção 5.

Cada Rule é uma estratégia isolada e independente (Strategy pattern). O engine
só agrega o que as regras decidem — nunca decide nada sozinho.

`evaluate` recebe um RecommendationContext (não só PeriodMetrics) porque
regras como "volume subiu 20%" e "pace vem melhorando" precisam comparar
períodos — um PeriodMetrics isolado não é suficiente.
"""

from typing import Protocol

from src.models.domain import Recommendation, RecommendationContext


class Rule(Protocol):
    def evaluate(self, context: RecommendationContext) -> Recommendation | None: ...


class RecommendationEngine(Protocol):
    def evaluate_all(self, context: RecommendationContext) -> list[Recommendation]: ...
