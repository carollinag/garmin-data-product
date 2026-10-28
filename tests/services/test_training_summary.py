from datetime import date

import pytest

from src.models.domain import ActivitySummary, Recommendation, WeekSummary
from src.services.training_summary import BuildTrainingSummaryUseCase
from src.warehouse.interfaces import WarehouseNotReadyError
from tests.domain_factories import activity, recommendation, week


class _FakeTrainingReader:
    def __init__(self, weeks: list[WeekSummary], activities: list[ActivitySummary]) -> None:
        self._weeks = weeks
        self._activities = activities
        self.recommendation_weeks: list[date] | None = None

    def weeks(self, limit: int = 2) -> list[WeekSummary]:
        return self._weeks[:limit]

    def recommendations(self, week_starts: list[date]) -> list[Recommendation]:
        self.recommendation_weeks = week_starts
        return [recommendation()]

    def recent_activities(self, limit: int = 10) -> list[ActivitySummary]:
        return self._activities[:limit]


def _weeks() -> list[WeekSummary]:
    return [week(), week(week_start=date(2026, 10, 19), is_complete_week=True)]


def test_summary_has_current_and_previous_week_with_their_recommendations() -> None:
    reader = _FakeTrainingReader(_weeks(), [activity()])

    summary = BuildTrainingSummaryUseCase(reader).run()

    assert summary.current_week.week_start == date(2026, 10, 26)
    assert summary.previous_week.week_start == date(2026, 10, 19)
    assert reader.recommendation_weeks == [date(2026, 10, 26), date(2026, 10, 19)]
    assert [r.code for r in summary.recommendations] == ["VOLUME_SPIKE"]
    assert summary.last_activity.activity_id == "abc"


def test_first_week_ever_has_no_previous_week() -> None:
    summary = BuildTrainingSummaryUseCase(_FakeTrainingReader(_weeks()[:1], [])).run()

    assert summary.previous_week is None
    assert summary.last_activity is None


def test_empty_gold_is_not_ready() -> None:
    with pytest.raises(WarehouseNotReadyError):
        BuildTrainingSummaryUseCase(_FakeTrainingReader([], [])).run()
