from datetime import UTC, datetime

from src.models.domain import MetricTrend
from src.recommendations.rules import (
    ConsecutiveTrainingDaysRule,
    LowVolumeRule,
    PaceImprovingRule,
    WeeklyVolumeSpikeRule,
)
from tests.recommendations.factories import activity as _activity
from tests.recommendations.factories import context as _context
from tests.recommendations.factories import metrics as _metrics


def test_volume_spike_rule_triggers_above_threshold() -> None:
    context = _context(
        current=_metrics(total_distance_km=50.0),
        previous=_metrics(total_distance_km=40.0),
    )

    result = WeeklyVolumeSpikeRule().evaluate(context)

    assert result is not None
    assert result.code == "VOLUME_SPIKE"
    assert result.context["increase_pct"] == 25.0


def test_volume_spike_rule_does_not_trigger_at_or_below_threshold() -> None:
    context = _context(
        current=_metrics(total_distance_km=48.0),
        previous=_metrics(total_distance_km=40.0),
    )

    assert WeeklyVolumeSpikeRule().evaluate(context) is None


def test_volume_spike_rule_does_not_trigger_without_previous_period() -> None:
    context = _context(current=_metrics(total_distance_km=50.0), previous=None)

    assert WeeklyVolumeSpikeRule().evaluate(context) is None


def test_consecutive_training_days_rule_triggers_at_threshold() -> None:
    activities = [
        _activity(id=i, start_date=datetime(2026, 7, 13 + i, 8, 0, tzinfo=UTC)) for i in range(4)
    ]
    context = _context(activities=activities)

    result = ConsecutiveTrainingDaysRule().evaluate(context)

    assert result is not None
    assert result.code == "CONSECUTIVE_TRAINING_DAYS"
    assert result.context["consecutive_days"] == 4


def test_consecutive_training_days_rule_does_not_trigger_below_threshold() -> None:
    activities = [
        _activity(id=i, start_date=datetime(2026, 7, 13 + i, 8, 0, tzinfo=UTC)) for i in range(3)
    ]
    context = _context(activities=activities)

    assert ConsecutiveTrainingDaysRule().evaluate(context) is None


def test_consecutive_training_days_rule_ignores_gaps() -> None:
    activities = [
        _activity(id=1, start_date=datetime(2026, 7, 13, 8, 0, tzinfo=UTC)),
        _activity(id=2, start_date=datetime(2026, 7, 14, 8, 0, tzinfo=UTC)),
        _activity(id=3, start_date=datetime(2026, 7, 17, 8, 0, tzinfo=UTC)),
        _activity(id=4, start_date=datetime(2026, 7, 18, 8, 0, tzinfo=UTC)),
    ]
    context = _context(activities=activities)

    assert ConsecutiveTrainingDaysRule().evaluate(context) is None


def test_pace_improving_rule_triggers_when_pace_drops_meaningfully() -> None:
    context = _context(
        trends=[
            MetricTrend(
                metric="pace_seconds_per_km",
                current_value=300.0,
                previous_value=330.0,
                change_pct=-9.1,
                direction="down",
            )
        ]
    )

    result = PaceImprovingRule().evaluate(context)

    assert result is not None
    assert result.code == "PACE_IMPROVING"


def test_pace_improving_rule_does_not_trigger_for_small_change() -> None:
    context = _context(
        trends=[
            MetricTrend(
                metric="pace_seconds_per_km",
                current_value=328.0,
                previous_value=330.0,
                change_pct=-0.6,
                direction="down",
            )
        ]
    )

    assert PaceImprovingRule().evaluate(context) is None


def test_pace_improving_rule_does_not_trigger_when_pace_worsened() -> None:
    context = _context(
        trends=[
            MetricTrend(
                metric="pace_seconds_per_km",
                current_value=340.0,
                previous_value=330.0,
                change_pct=3.0,
                direction="up",
            )
        ]
    )

    assert PaceImprovingRule().evaluate(context) is None


def test_pace_improving_rule_does_not_trigger_without_trend() -> None:
    assert PaceImprovingRule().evaluate(_context()) is None


def test_low_volume_rule_triggers_below_threshold() -> None:
    context = _context(current=_metrics(total_distance_km=0.48, runs_count=1))

    result = LowVolumeRule().evaluate(context)

    assert result is not None
    assert result.code == "LOW_VOLUME"
    assert result.context["period_distance_km"] == 0.48
    assert result.context["period_runs"] == 1


def test_low_volume_rule_does_not_trigger_at_or_above_threshold() -> None:
    context = _context(current=_metrics(total_distance_km=5.0))

    assert LowVolumeRule().evaluate(context) is None
