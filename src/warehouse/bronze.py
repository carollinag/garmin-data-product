"""Camada bronze em DuckDB: o dado como chegou, mais o controle de carga.

Tabelas (schema `bronze`):
- `fit_messages`: uma linha por mensagem FIT, payload em JSON (schema-on-read).
- `json_documents`: um documento por arquivo JSON do export.
- `ingestion_manifest`: um registro por arquivo (por conteúdo), com status e erro.
- `ingestion_runs`: uma linha por execução, com as contagens.
"""

import json
from pathlib import Path

import duckdb

from src.ingestion.interfaces import FitMessages
from src.models.domain import FileStatus, IngestionReport, LandingFile
from src.warehouse.interfaces import WarehouseLockedError

_DDL = """
create schema if not exists bronze;
create sequence if not exists bronze.ingestion_run_seq;
create table if not exists bronze.ingestion_runs (
    run_id bigint primary key,
    started_at timestamptz not null,
    finished_at timestamptz,
    files_seen integer,
    files_loaded integer,
    files_skipped integer,
    files_ignored integer,
    files_failed integer,
    rows_loaded bigint
);
create table if not exists bronze.ingestion_manifest (
    file_sha256 varchar primary key,
    source_path varchar not null,
    file_kind varchar not null,
    size_bytes bigint not null,
    status varchar not null,
    rows_loaded bigint not null,
    error varchar,
    run_id bigint not null,
    processed_at timestamptz not null
);
create table if not exists bronze.fit_messages (
    file_sha256 varchar not null,
    message_type varchar not null,
    message_index integer not null,
    payload json not null,
    run_id bigint not null
);
create table if not exists bronze.json_documents (
    file_sha256 varchar not null,
    source_path varchar not null,
    payload json not null,
    run_id bigint not null
);
"""

_PROCESSED_STATUSES = ("loaded", "ignored")


class DuckDbBronzeStore:
    def __init__(self, warehouse_path: str | Path) -> None:
        path = Path(warehouse_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._con = duckdb.connect(str(path))
        except duckdb.IOException as error:
            if "lock" in str(error).lower():
                raise WarehouseLockedError(str(error)) from error
            raise
        self._con.execute(_DDL)

    def close(self) -> None:
        self._con.close()

    def start_run(self) -> int:
        run_id = self._con.execute("select nextval('bronze.ingestion_run_seq')").fetchone()[0]
        self._con.execute(
            "insert into bronze.ingestion_runs (run_id, started_at) values (?, now())", [run_id]
        )
        return run_id

    def is_processed(self, sha256: str) -> bool:
        row = self._con.execute(
            "select status from bronze.ingestion_manifest where file_sha256 = ?", [sha256]
        ).fetchone()
        return row is not None and row[0] in _PROCESSED_STATUSES

    def load_fit(self, run_id: int, file: LandingFile, messages: FitMessages) -> int:
        types, indexes, payloads = [], [], []
        for message_type, items in messages.items():
            for index, message in enumerate(items):
                types.append(message_type)
                indexes.append(index)
                payloads.append(json.dumps(message))

        with self._transaction():
            self._con.execute(
                "delete from bronze.fit_messages where file_sha256 = ?", [file.sha256]
            )
            if payloads:
                # Inserção colunar via unnest: ~150x mais rápida que executemany por linha.
                self._con.execute(
                    """
                    insert into bronze.fit_messages
                    select ?, unnest(?::varchar[]), unnest(?::integer[]),
                           unnest(?::varchar[])::json, ?
                    """,
                    [file.sha256, types, indexes, payloads, run_id],
                )
            self._upsert_manifest(run_id, file, "loaded", len(payloads), None)
        return len(payloads)

    def load_json(self, run_id: int, file: LandingFile) -> int:
        text = file.content.decode("utf-8-sig")
        json.loads(text)

        with self._transaction():
            self._con.execute(
                "delete from bronze.json_documents where file_sha256 = ?", [file.sha256]
            )
            self._con.execute(
                "insert into bronze.json_documents values (?, ?, ?::json, ?)",
                [file.sha256, file.source_path, text, run_id],
            )
            self._upsert_manifest(run_id, file, "loaded", 1, None)
        return 1

    def record_file(
        self, run_id: int, file: LandingFile, status: FileStatus, error: str | None = None
    ) -> None:
        with self._transaction():
            self._upsert_manifest(run_id, file, status, 0, error)

    def finish_run(self, report: IngestionReport) -> None:
        self._con.execute(
            """
            update bronze.ingestion_runs set
                finished_at = now(), files_seen = ?, files_loaded = ?, files_skipped = ?,
                files_ignored = ?, files_failed = ?, rows_loaded = ?
            where run_id = ?
            """,
            [
                report.files_seen,
                report.files_loaded,
                report.files_skipped,
                report.files_ignored,
                report.files_failed,
                report.rows_loaded,
                report.run_id,
            ],
        )

    def _upsert_manifest(
        self,
        run_id: int,
        file: LandingFile,
        status: FileStatus,
        rows_loaded: int,
        error: str | None,
    ) -> None:
        self._con.execute(
            """
            insert or replace into bronze.ingestion_manifest
            values (?, ?, ?, ?, ?, ?, ?, ?, now())
            """,
            [
                file.sha256,
                file.source_path,
                file.kind,
                len(file.content),
                status,
                rows_loaded,
                error,
                run_id,
            ],
        )

    def _transaction(self) -> "_Transaction":
        return _Transaction(self._con)


class _Transaction:
    def __init__(self, con: duckdb.DuckDBPyConnection) -> None:
        self._con = con

    def __enter__(self) -> None:
        self._con.begin()

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc_type is None:
            self._con.commit()
        else:
            self._con.rollback()
