from datetime import date

import pandas as pd

from src.dashboard.metrics import compare_periods


def _weekly(run_km: list[float]) -> pd.DataFrame:
    weeks = pd.date_range("2026-09-07", periods=len(run_km), freq="7D")
    return pd.DataFrame(
        {
            "week_start": weeks.date,
            "runs_count": [1 if km else 0 for km in run_km],
            "run_distance_km": run_km,
            "high_intensity_min": [10.0 if km else 0.0 for km in run_km],
        }
    )


def _runs(*rows: tuple[date, float, float]) -> pd.DataFrame:
    return pd.DataFrame(
        [{"activity_date": d, "sport": "running", "distance_km": km, "moving_time_s": s}
         for d, km, s in rows]
        + [{"activity_date": rows[-1][0], "sport": "walking", "distance_km": 3.0,
            "moving_time_s": 3600.0}]
    )


def test_compares_last_weeks_with_previous_weeks() -> None:
    weekly = _weekly([5, 0, 0, 0, 10, 0, 0, 6])
    activities = _runs(
        (date(2026, 9, 7), 5, 1800), (date(2026, 10, 5), 10, 3000), (date(2026, 10, 26), 6, 1800)
    )

    result = compare_periods(weekly, activities)

    assert (result.current.runs, result.current.run_distance_km) == (2, 16.0)
    assert result.current.run_pace_min_km == 4800 / 60 / 16
    assert result.previous.run_distance_km == 5.0
    assert result.previous.run_pace_min_km == 6.0


def test_without_enough_history_there_is_no_comparison() -> None:
    result = compare_periods(_weekly([5, 0]), _runs((date(2026, 9, 7), 5, 1500)))

    assert result.previous is None
    assert result.current.run_pace_min_km == 5.0


def test_period_without_runs_has_no_pace() -> None:
    result = compare_periods(_weekly([5, 0, 0, 0, 0]), _runs((date(2026, 9, 7), 5, 1500)))

    assert result.current.run_pace_min_km is None
