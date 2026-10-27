"""Agrega as regras. Satisfaz o Protocol RecommendationEngine — não decide nada

sozinho, só coleta o que cada Rule já decidiu.
"""

from src.models.domain import Recommendation, RecommendationContext
from src.recommendations.interfaces import Rule
from src.recommendations.rules import (
    ConsecutiveTrainingDaysRule,
    LowVolumeRule,
    PaceImprovingRule,
    WeeklyVolumeSpikeRule,
)


class DefaultRecommendationEngine:
    def __init__(self, rules: list[Rule] | None = None) -> None:
        self._rules = rules or [
            WeeklyVolumeSpikeRule(),
            ConsecutiveTrainingDaysRule(),
            PaceImprovingRule(),
            LowVolumeRule(),
        ]

    def evaluate_all(self, context: RecommendationContext) -> list[Recommendation]:
        recommendations = [rule.evaluate(context) for rule in self._rules]
        return [r for r in recommendations if r is not None]
