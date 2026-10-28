from datetime import date

from src.mcp import server
from tests.domain_factories import activity, recommendation, training_summary, week


class _FakeTrainingReader:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def weeks(self, limit: int = 2):
        self.calls.append(("weeks", limit))
        return [week()]

    def recommendations(self, week_starts):
        self.calls.append(("recommendations", tuple(week_starts)))
        return [recommendation()]

    def exercises(self, rule_code: str):
        self.calls.append(("exercises", rule_code))
        return []

    def recent_activities(self, limit: int = 10):
        self.calls.append(("recent_activities", limit))
        return [activity()]

    def activity(self, activity_id: str):
        self.calls.append(("activity", activity_id))
        return None

    def hr_zones(self, activity_id: str):
        self.calls.append(("hr_zones", activity_id))
        return []


class _FakeTrainingSummary:
    def run(self):
        return training_summary()


def test_tools_delegate_to_the_training_reader() -> None:
    fake = _FakeTrainingReader()
    server._container.__dict__["training_reader"] = fake
    try:
        assert server.get_weeks(limit=4)[0].runs == 2
        assert server.get_recommendations([date(2026, 10, 19)])[0].code == "VOLUME_SPIKE"
        assert server.get_exercises("RETURN_AFTER_BREAK") == []
        assert server.get_recent_activities(limit=3)[0].activity_id == "abc"
        assert server.get_activity("abc") is None
        assert server.get_activity_hr_zones("abc") == []
    finally:
        del server._container.__dict__["training_reader"]

    assert fake.calls == [
        ("weeks", 4),
        ("recommendations", (date(2026, 10, 19),)),
        ("exercises", "RETURN_AFTER_BREAK"),
        ("recent_activities", 3),
        ("activity", "abc"),
        ("hr_zones", "abc"),
    ]


def test_training_summary_tool_is_the_same_summary_nexa_receives() -> None:
    server._container.__dict__["training_summary"] = _FakeTrainingSummary()
    try:
        summary = server.get_training_summary()
    finally:
        del server._container.__dict__["training_summary"]

    assert summary.current_week.run_pace == "5:25"
