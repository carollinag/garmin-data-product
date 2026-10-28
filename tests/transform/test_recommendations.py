"""Regras de recomendação do dbt (fct_recommendation) sobre um histórico sintético de 7 semanas.

Zonas padrão da factory: Z2 = 119–138 bpm (leve), Z4 = 159–178 bpm (forte).
"""

from datetime import UTC, date, datetime, timedelta

import duckdb
import pytest

from tests.ingestion.factories import fit_run_bytes
from tests.transform.test_dbt_build import _dbt_build, _failed_nodes, _ingest

_EASY_HR = (130, 135)
_HARD_HR = (150, 170)


def _run(day: date, seconds: int, speed_ms: float = 3.0, hr=_EASY_HR) -> bytes:
    start = datetime(day.year, day.month, day.day, 12, 0, tzinfo=UTC)
    return fit_run_bytes(
        start=start, segments_s=(seconds,), speed_ms=speed_ms, heart_rates=hr, serial_number=7
    )


@pytest.fixture(scope="module")
def fired_rows(tmp_path_factory: pytest.TempPathFactory) -> dict[tuple[date, str], float]:
    """(semana, regra) → valor observado, para as semanas do cenário."""
    tmp_path = tmp_path_factory.mktemp("recommendations")
    landing, warehouse = tmp_path / "landing", tmp_path / "warehouse.duckdb"
    landing.mkdir()
    runs = [
        _run(date(2026, 8, 4), 600),
        _run(date(2026, 8, 11), 600),
        _run(date(2026, 8, 18), 1200),  # volume dobra
        # semanas de 24/08 e 31/08 sem corrida
        _run(date(2026, 9, 8), 600, speed_ms=3.5),  # volta da pausa, mais rápida
        *(_run(date(2026, 9, 14) + timedelta(days=d), 300, hr=_HARD_HR) for d in range(4)),
    ]
    for index, content in enumerate(runs):
        (landing / f"{index}_ACTIVITY.fit").write_bytes(content)
    _ingest(landing, warehouse)

    with pytest.MonkeyPatch.context() as monkeypatch:
        result = _dbt_build(tmp_path, warehouse, monkeypatch)
    assert result.success, f"dbt build falhou em: {_failed_nodes(result)}"

    with duckdb.connect(str(warehouse)) as con:
        rows = con.execute(
            "select week_start, rule_code, observed_value from gold.fct_recommendation "
            "where week_start <= date '2026-09-14'"
        ).fetchall()
    return {(week_start, rule_code): observed for week_start, rule_code, observed in rows}


@pytest.fixture(scope="module")
def recommendations(fired_rows) -> dict[date, set[str]]:
    fired: dict[date, set[str]] = {}
    for week_start, rule_code in fired_rows:
        fired.setdefault(week_start, set()).add(rule_code)
    return fired


def test_volume_spike_compares_with_previous_week(recommendations) -> None:
    assert "VOLUME_SPIKE" in recommendations[date(2026, 8, 17)]
    assert "VOLUME_SPIKE" not in recommendations[date(2026, 8, 10)]


def test_return_after_break_and_pace_against_previous_four_weeks(recommendations) -> None:
    assert {"RETURN_AFTER_BREAK", "PACE_IMPROVING"} <= recommendations[date(2026, 9, 7)]
    assert "VOLUME_SPIKE" not in recommendations[date(2026, 9, 7)]


def test_consecutive_days_and_high_intensity(recommendations) -> None:
    assert {"CONSECUTIVE_TRAINING_DAYS", "HIGH_INTENSITY_SHARE", "VOLUME_SPIKE"} <= (
        recommendations[date(2026, 9, 14)]
    )
    assert "HIGH_INTENSITY_SHARE" not in recommendations[date(2026, 9, 7)]


def test_low_volume_also_flags_weeks_without_runs(recommendations) -> None:
    assert all(
        "LOW_VOLUME" in recommendations[week]
        for week in (date(2026, 8, 3), date(2026, 8, 24), date(2026, 8, 31))
    )


def test_easy_weeks_only_get_low_volume(recommendations) -> None:
    assert recommendations[date(2026, 8, 3)] == {"LOW_VOLUME"}
    assert recommendations[date(2026, 8, 10)] == {"LOW_VOLUME"}



def test_pace_improvement_is_stored_as_positive_percentage(fired_rows) -> None:
    # 3,0 → 3,5 m/s: pace 5:33 → 4:46 por km, ~14,3% mais rápido que a referência.
    assert fired_rows[(date(2026, 9, 7), "PACE_IMPROVING")] == pytest.approx(14.3, abs=0.2)
