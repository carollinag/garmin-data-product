import pytest

from src.dashboard import formatting as fmt


@pytest.mark.parametrize(
    ("seconds", "expected"), [(330, "5:30"), (3725, "1:02:05"), (59.6, "1:00"), (None, "—")]
)
def test_duration(seconds, expected) -> None:
    assert fmt.duration(seconds) == expected


def test_pace_and_number_use_brazilian_format() -> None:
    assert fmt.pace(5.5) == "5:30 /km"
    assert fmt.number(1234.567, 2, " km") == "1.234,57 km"
    assert fmt.number(float("nan")) == "—"


def test_sport_label_translates_known_sports() -> None:
    assert fmt.sport_label("running") == "Corrida"
    assert fmt.sport_label("open_water") == "Open water"
