from datetime import UTC, datetime

from src.analytics.calculators import (
    ConsistencyCalculator,
    DistanceCalculator,
    ElevationCalculator,
    FrequencyCalculator,
    PaceCalculator,
    TimeCalculator,
)
from src.models.domain import Activity


def _activity(**overrides: object) -> Activity:
    defaults = dict(
        id=1,
        athlete_id=42,
        name="Corrida",
        sport_type="Run",
        distance_km=10.0,
        moving_time_s=3000,
        elapsed_time_s=3100,
        total_elevation_gain_m=50.0,
        start_date=datetime(2026, 7, 20, 8, 0, tzinfo=UTC),
        average_speed_kmh=12.0,
        max_speed_kmh=15.0,
    )
    return Activity(**{**defaults, **overrides})


def test_distance_calculator_totals_and_longest_run() -> None:
    activities = [_activity(distance_km=10.0), _activity(distance_km=5.0)]

    result = DistanceCalculator().calculate(activities)

    assert result == {"total_distance_km": 15.0, "longest_run_km": 10.0}


def test_distance_calculator_handles_empty_list() -> None:
    assert DistanceCalculator().calculate([]) == {"total_distance_km": 0.0, "longest_run_km": 0.0}


def test_pace_calculator_computes_weighted_average_and_extremes() -> None:
    activities = [
        _activity(distance_km=10.0, moving_time_s=3000),  # 5:00/km
        _activity(distance_km=5.0, moving_time_s=1400),  # 4:40/km
    ]

    result = PaceCalculator().calculate(activities)

    assert result == {
        "average_pace": "4:53",
        "max_pace": "5:00",
        "min_pace": "4:40",
        "fastest_run_pace": "4:40",
    }


def test_pace_calculator_ignores_zero_distance_activities() -> None:
    activities = [_activity(distance_km=0.0, moving_time_s=100)]

    result = PaceCalculator().calculate(activities)

    assert result["average_pace"] == "0:00"


def test_time_calculator_totals_and_average() -> None:
    activities = [_activity(moving_time_s=3000), _activity(moving_time_s=1000)]

    result = TimeCalculator().calculate(activities)

    assert result == {"total_moving_time_s": 4000, "average_moving_time_s": 2000}


def test_elevation_calculator_sums_gain() -> None:
    activities = [_activity(total_elevation_gain_m=50.0), _activity(total_elevation_gain_m=30.5)]

    assert ElevationCalculator().calculate(activities) == {"total_elevation_gain_m": 80.5}


def test_frequency_calculator_counts_and_most_active_weekday() -> None:
    activities = [
        _activity(start_date=datetime(2026, 7, 20, 8, 0, tzinfo=UTC)),  # Monday
        _activity(start_date=datetime(2026, 7, 27, 8, 0, tzinfo=UTC)),  # Monday
        _activity(start_date=datetime(2026, 7, 22, 8, 0, tzinfo=UTC)),  # Wednesday
    ]

    result = FrequencyCalculator().calculate(activities)

    assert result == {"runs_count": 3, "most_active_weekday": "Monday"}


def test_consistency_calculator_empty_and_single_activity() -> None:
    assert ConsistencyCalculator().calculate([]) == {"consistency_score": 0.0}
    assert ConsistencyCalculator().calculate([_activity()]) == {"consistency_score": 1.0}


def test_consistency_calculator_scores_evenly_spaced_runs_higher() -> None:
    even = [
        _activity(start_date=datetime(2026, 7, 6, 8, 0, tzinfo=UTC)),
        _activity(start_date=datetime(2026, 7, 8, 8, 0, tzinfo=UTC)),
        _activity(start_date=datetime(2026, 7, 10, 8, 0, tzinfo=UTC)),
    ]
    irregular = [
        _activity(start_date=datetime(2026, 7, 6, 8, 0, tzinfo=UTC)),
        _activity(start_date=datetime(2026, 7, 7, 8, 0, tzinfo=UTC)),
        _activity(start_date=datetime(2026, 7, 12, 8, 0, tzinfo=UTC)),
    ]

    even_score = ConsistencyCalculator().calculate(even)["consistency_score"]
    irregular_score = ConsistencyCalculator().calculate(irregular)["consistency_score"]

    assert even_score == 1.0
    assert irregular_score < even_score
