import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from src.warehouse.bronze import DuckDbBronzeStore
from src.warehouse.gold import DuckDbGoldReader
from src.warehouse.interfaces import WarehouseLockedError, WarehouseNotReadyError


def test_reads_gold_newest_activity_first(gold_warehouse: Path) -> None:
    activities = DuckDbGoldReader(gold_warehouse).activities()

    assert list(activities["sport"]) == ["running", "running"]
    assert activities["start_local"].is_monotonic_decreasing


def test_reads_laps_and_zones_of_one_activity(gold_warehouse: Path) -> None:
    reader = DuckDbGoldReader(gold_warehouse)
    activity_id = reader.activities()["activity_id"].iloc[-1]

    laps = reader.laps(activity_id)
    zones = reader.hr_zones(activity_id)

    assert len(laps) >= 1 and "activity_id" not in laps.columns
    assert list(zones["zone_number"]) == list(range(7))
    assert zones.loc[zones["zone_number"] == 6, "upper_bpm"].isna().all()


def test_reads_reconciliation_and_load_control(gold_warehouse: Path) -> None:
    reader = DuckDbGoldReader(gold_warehouse)

    assert len(reader.hr_zone_reconciliation()) == 2
    assert reader.ingestion_runs()["files_loaded"].tolist() == [2]
    assert reader.manifest_summary()[["status", "files"]].values.tolist() == [["loaded", 2]]
    assert reader.weekly_load()["week_start"].is_monotonic_increasing


def test_does_not_hold_the_file_after_reading(gold_warehouse: Path, tmp_path: Path) -> None:
    copy = tmp_path / "warehouse.duckdb"
    copy.write_bytes(gold_warehouse.read_bytes())
    DuckDbGoldReader(copy).activities()

    with duckdb.connect(str(copy)) as writer:
        writer.execute("create table gold.write_check (x int)")


def test_missing_warehouse_is_not_ready(tmp_path: Path) -> None:
    with pytest.raises(WarehouseNotReadyError):
        DuckDbGoldReader(tmp_path / "nope.duckdb").activities()


def test_bronze_without_dbt_is_not_ready(tmp_path: Path) -> None:
    warehouse = tmp_path / "warehouse.duckdb"
    DuckDbBronzeStore(warehouse).close()

    with pytest.raises(WarehouseNotReadyError):
        DuckDbGoldReader(warehouse).weekly_load()


def test_warehouse_being_written_raises_locked(gold_warehouse: Path, tmp_path: Path) -> None:
    copy = tmp_path / "warehouse.duckdb"
    copy.write_bytes(gold_warehouse.read_bytes())
    # Outro processo escrevendo (como a ingestão ou o dbt): segura o lock até o stdin fechar.
    writer = subprocess.Popen(
        [
            sys.executable,
            "-c",
            f"import duckdb, sys; c = duckdb.connect({str(copy)!r}); print('ok', flush=True); "
            "sys.stdin.read()",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert writer.stdout.readline().strip() == "ok"
        with pytest.raises(WarehouseLockedError):
            DuckDbGoldReader(copy).activities()
    finally:
        writer.communicate(timeout=10)
