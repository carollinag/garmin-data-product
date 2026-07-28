from unittest.mock import patch

from src.mcp import server


class _FakeDataSource:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def get_last_activity(self, athlete_id: int):
        self.calls.append(("get_last_activity", athlete_id))
        return None

    def get_activities(self, athlete_id: int, page: int = 1, per_page: int = 30):
        self.calls.append(("get_activities", athlete_id, page, per_page))
        return []

    def get_activity(self, athlete_id: int, activity_id: int):
        self.calls.append(("get_activity", athlete_id, activity_id))
        return None

    def get_activity_stream(self, athlete_id: int, activity_id: int, keys: list[str]):
        self.calls.append(("get_activity_stream", athlete_id, activity_id, tuple(keys)))
        return []

    def get_week_activities(self, athlete_id: int):
        self.calls.append(("get_week_activities", athlete_id))
        return []

    def get_month_activities(self, athlete_id: int):
        self.calls.append(("get_month_activities", athlete_id))
        return []

    def get_personal_records(self, athlete_id: int):
        self.calls.append(("get_personal_records", athlete_id))
        return None


def test_tools_delegate_to_the_configured_data_source() -> None:
    fake = _FakeDataSource()

    with patch.object(server, "_data_source", fake):
        assert server.get_last_activity(athlete_id=7) is None
        assert server.get_activities(athlete_id=7, page=2, per_page=5) == []
        assert server.get_activity(athlete_id=7, activity_id=99) is None
        assert server.get_activity_stream(athlete_id=7, activity_id=99, keys=["heartrate"]) == []
        assert server.get_week_activities(athlete_id=7) == []
        assert server.get_month_activities(athlete_id=7) == []
        assert server.get_personal_records(athlete_id=7) is None

    assert fake.calls == [
        ("get_last_activity", 7),
        ("get_activities", 7, 2, 5),
        ("get_activity", 7, 99),
        ("get_activity_stream", 7, 99, ("heartrate",)),
        ("get_week_activities", 7),
        ("get_month_activities", 7),
        ("get_personal_records", 7),
    ]
