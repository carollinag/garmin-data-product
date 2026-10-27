import hashlib
from pathlib import Path

import duckdb
import pytest

from src.models.domain import IngestionReport, LandingFile
from src.warehouse.bronze import DuckDbBronzeStore
from src.warehouse.interfaces import WarehouseLockedError

_MESSAGES = {
    "session": [{"sport": "running", "total_distance": 6.0}],
    "record": [{"heart_rate": 140}, {"heart_rate": 141}, {"heart_rate": 142}],
}


def _file(content: bytes, kind: str = "fit", path: str = "a.fit") -> LandingFile:
    return LandingFile(
        source_path=path,
        sha256=hashlib.sha256(content).hexdigest(),
        kind=kind,
        content=content,
    )


@pytest.fixture
def warehouse_path(tmp_path: Path) -> Path:
    return tmp_path / "nested" / "warehouse.duckdb"


@pytest.fixture
def store(warehouse_path: Path):
    bronze_store = DuckDbBronzeStore(warehouse_path)
    yield bronze_store
    bronze_store.close()


def _query(store: DuckDbBronzeStore, sql: str) -> list[tuple]:
    return store._con.execute(sql).fetchall()


def test_load_fit_writes_messages_and_manifest(store: DuckDbBronzeStore) -> None:
    run_id = store.start_run()

    rows = store.load_fit(run_id, _file(b"fit-1"), _MESSAGES)

    assert rows == 4
    assert _query(
        store,
        "select message_type, message_index, payload->>'heart_rate' from bronze.fit_messages "
        "where message_type = 'record' order by message_index",
    ) == [("record", 0, "140"), ("record", 1, "141"), ("record", 2, "142")]
    assert _query(store, "select status, rows_loaded, error from bronze.ingestion_manifest") == [
        ("loaded", 4, None)
    ]
    assert store.is_processed(_file(b"fit-1").sha256)


def test_reloading_same_file_replaces_instead_of_duplicating(store: DuckDbBronzeStore) -> None:
    store.load_fit(store.start_run(), _file(b"fit-1"), _MESSAGES)
    store.load_fit(store.start_run(), _file(b"fit-1"), _MESSAGES)

    assert _query(store, "select count(*) from bronze.fit_messages") == [(4,)]
    assert _query(store, "select count(*) from bronze.ingestion_manifest") == [(1,)]


def test_failed_file_is_not_processed_and_can_be_loaded_later(store: DuckDbBronzeStore) -> None:
    file = _file(b"fit-1")
    store.record_file(store.start_run(), file, "failed", "FitParseError: truncado")

    assert not store.is_processed(file.sha256)

    store.load_fit(store.start_run(), file, _MESSAGES)

    assert _query(store, "select status, error from bronze.ingestion_manifest") == [
        ("loaded", None)
    ]


def test_ignored_file_counts_as_processed(store: DuckDbBronzeStore) -> None:
    file = _file(b"txt", kind="other", path="leia-me.txt")
    store.record_file(store.start_run(), file, "ignored")

    assert store.is_processed(file.sha256)


def test_load_json_stores_whole_document(store: DuckDbBronzeStore) -> None:
    content = '﻿[{"calendarDate": "2026-10-01", "deepSleepSeconds": 5400}]'.encode()

    store.load_json(store.start_run(), _file(content, kind="json", path="sleep.json"))

    assert _query(
        store, "select source_path, payload->0->>'deepSleepSeconds' from bronze.json_documents"
    ) == [("sleep.json", "5400")]


def test_load_json_rejects_invalid_json_without_writing(store: DuckDbBronzeStore) -> None:
    with pytest.raises(ValueError):
        store.load_json(store.start_run(), _file(b"{nope", kind="json", path="x.json"))

    assert _query(store, "select count(*) from bronze.json_documents") == [(0,)]
    assert _query(store, "select count(*) from bronze.ingestion_manifest") == [(0,)]


def test_finish_run_records_counts(store: DuckDbBronzeStore) -> None:
    run_id = store.start_run()

    store.finish_run(IngestionReport(run_id=run_id, files_seen=3, files_loaded=2, rows_loaded=10))

    assert _query(
        store,
        "select files_seen, files_loaded, rows_loaded, finished_at is not null "
        "from bronze.ingestion_runs",
    ) == [(3, 2, 10, True)]


def test_data_survives_reopening_the_warehouse(warehouse_path: Path) -> None:
    first = DuckDbBronzeStore(warehouse_path)
    first.load_fit(first.start_run(), _file(b"fit-1"), _MESSAGES)
    first.close()

    second = DuckDbBronzeStore(warehouse_path)
    try:
        assert second.is_processed(_file(b"fit-1").sha256)
        assert second.start_run() == 2
    finally:
        second.close()

    with duckdb.connect(str(warehouse_path), read_only=True) as con:
        assert con.execute("select count(*) from bronze.fit_messages").fetchone() == (4,)


def test_lock_held_by_another_process_raises_warehouse_locked(
    warehouse_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _locked(*args, **kwargs):
        raise duckdb.IOException('IO Error: Could not set lock on file "w.duckdb"')

    monkeypatch.setattr(duckdb, "connect", _locked)

    with pytest.raises(WarehouseLockedError):
        DuckDbBronzeStore(warehouse_path)
