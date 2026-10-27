"""Ingestão + `dbt build` de ponta a ponta sobre corridas sintéticas, num warehouse temporário.

Roda o projeto dbt de verdade (modelos + testes de dado + conciliações) — é o que a CI vai
executar, já que ela não tem acesso aos dados reais.
"""

import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb
import pytest

from src.ingestion.fit_parser import GarminFitParser
from src.ingestion.landing import LocalLandingSource
from src.services.ingest_landing import IngestLandingUseCase
from src.warehouse.bronze import DuckDbBronzeStore
from tests.ingestion.factories import fit_run_bytes

_PROJECT_DIR = Path(__file__).resolve().parents[2] / "transform"
_FIRST_RUN = datetime(2026, 9, 1, 21, 0, tzinfo=UTC)
_SECOND_RUN = _FIRST_RUN + timedelta(days=14)


def _ingest(landing: Path, warehouse: Path) -> None:
    store = DuckDbBronzeStore(warehouse)
    try:
        IngestLandingUseCase(LocalLandingSource(landing), GarminFitParser(), store).run()
    finally:
        store.close()


def _dbt_build(tmp_path: Path, warehouse: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("WAREHOUSE_PATH", str(warehouse))
    # O dbt carrega o .env do diretório atual em os.environ (no import e a cada invoke);
    # sem restaurar, as variáveis do .env local vazariam para os outros testes.
    saved_environ = dict(os.environ)
    try:
        from dbt.cli.main import dbtRunner

        return dbtRunner().invoke(
            [
                "build",
                "--project-dir", str(_PROJECT_DIR),
                "--profiles-dir", str(_PROJECT_DIR),
                "--target-path", str(tmp_path / "dbt_target"),
                "--log-path", str(tmp_path / "dbt_logs"),
                "--quiet",
            ]
        )
    finally:
        os.environ.clear()
        os.environ.update(saved_environ)


def _failed_nodes(result) -> set[str]:
    return {r.node.name for r in result.result if r.status in ("fail", "error")}


@pytest.fixture
def built_warehouse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    landing, warehouse = tmp_path / "landing", tmp_path / "warehouse.duckdb"
    landing.mkdir()
    (landing / "1_ACTIVITY.fit").write_bytes(
        fit_run_bytes(start=_FIRST_RUN, segments_s=(60, 60), pause_s=30, serial_number=1)
    )
    (landing / "2_ACTIVITY.fit").write_bytes(
        fit_run_bytes(
            start=_SECOND_RUN,
            segments_s=(90,),
            serial_number=1,
            max_hr=195,
            zone_boundaries=[98, 117, 136, 156, 175, 195],
        )
    )
    _ingest(landing, warehouse)

    result = _dbt_build(tmp_path, warehouse, monkeypatch)

    assert result.success, f"dbt build falhou em: {_failed_nodes(result)}"
    return warehouse


def _query(warehouse: Path, sql: str) -> list[tuple]:
    with duckdb.connect(str(warehouse)) as con:
        return con.execute(sql).fetchall()


def test_activity_excludes_pause_and_converts_units(built_warehouse: Path) -> None:
    rows = _query(
        built_warehouse,
        "select moving_time_s, records_moving_time_s, paused_time_s, avg_cadence_spm, "
        "start_local, utc_offset_hours, avg_pace_label from gold.fct_activity "
        "order by start_utc limit 1",
    )

    assert rows == [(120.0, 120.0, 30.0, 161.0, datetime(2026, 9, 1, 18, 0), -3.0, "5:33")]


def test_hr_zone_boundary_belongs_to_upper_zone(built_warehouse: Path) -> None:
    rows = _query(
        built_warehouse,
        "select z.zone_number, z.seconds_calculated, z.seconds_device "
        "from gold.fct_activity_hr_zone z join gold.fct_activity a using (activity_id) "
        "where a.start_utc = (select min(start_utc) from gold.fct_activity) "
        "and z.seconds_device > 0 order by 1",
    )

    assert rows == [(3, 60.0, 60.0), (5, 60.0, 60.0)]


def test_hr_zone_history_is_scd2(built_warehouse: Path) -> None:
    versions = _query(
        built_warehouse,
        "select max_hr, is_current from silver.int_hr_zone_versions order by valid_from_utc",
    )
    activity_versions = _query(
        built_warehouse,
        "select v.max_hr from gold.fct_activity a "
        "join silver.int_hr_zone_versions v using (hr_zone_version_id) order by a.start_utc",
    )

    assert versions == [(199, False), (195, True)]
    assert activity_versions == [(199,), (195,)]


def test_weekly_load_keeps_weeks_without_activity(built_warehouse: Path) -> None:
    rows = _query(
        built_warehouse,
        "select week_start, runs_count from gold.fct_weekly_load "
        "where week_start <= date '2026-09-14' order by week_start",
    )

    assert rows == [(date(2026, 8, 31), 1), (date(2026, 9, 7), 0), (date(2026, 9, 14), 1)]


def test_reconciliation_fails_when_device_total_disagrees_with_points(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    landing, warehouse = tmp_path / "landing", tmp_path / "warehouse.duckdb"
    landing.mkdir()
    (landing / "1_ACTIVITY.fit").write_bytes(
        fit_run_bytes(start=_FIRST_RUN, segments_s=(100,), session_distance_m=330.0)
    )
    _ingest(landing, warehouse)

    result = _dbt_build(tmp_path, warehouse, monkeypatch)

    assert not result.success
    assert _failed_nodes(result) == {"assert_activity_totals_reconcile"}
