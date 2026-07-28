from src.models.domain import Recommendation, RecommendationContext
from src.recommendations.engine import DefaultRecommendationEngine
from tests.recommendations.factories import context as _context
from tests.recommendations.factories import metrics as _metrics


class _AlwaysTriggerRule:
    def evaluate(self, context: RecommendationContext) -> Recommendation | None:
        return Recommendation(code="A", label="A", severity="low", context={})


class _NeverTriggerRule:
    def evaluate(self, context: RecommendationContext) -> Recommendation | None:
        return None


def test_engine_collects_only_triggered_rules() -> None:
    engine = DefaultRecommendationEngine(rules=[_AlwaysTriggerRule(), _NeverTriggerRule()])

    result = engine.evaluate_all(_context())

    assert [r.code for r in result] == ["A"]


def test_engine_returns_empty_list_when_no_rule_triggers() -> None:
    engine = DefaultRecommendationEngine(rules=[_NeverTriggerRule()])

    assert engine.evaluate_all(_context()) == []


def test_engine_uses_default_rules_when_none_provided() -> None:
    engine = DefaultRecommendationEngine()
    context = _context(
        current=_metrics(total_distance_km=50.0),
        previous=_metrics(total_distance_km=40.0),
    )

    result = engine.evaluate_all(context)

    assert any(r.code == "VOLUME_SPIKE" for r in result)
