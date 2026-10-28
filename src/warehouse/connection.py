"""Conexão somente leitura e de vida curta com o warehouse, para quem só consulta a gold.

O DuckDB aceita um processo escrevendo ou vários lendo, nunca os dois juntos. Abrir, consultar
e fechar a cada leitura faz o dashboard, a Nexa e o MCP nunca segurarem o arquivo: a ingestão,
o dbt e a DAG continuam podendo escrever.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import duckdb

from src.warehouse.interfaces import WarehouseLockedError, WarehouseNotReadyError


@contextmanager
def read_only_connection(path: Path) -> Iterator[duckdb.DuckDBPyConnection]:
    if not path.exists():
        raise WarehouseNotReadyError(f"Warehouse não encontrado em {path}.")
    try:
        con = duckdb.connect(str(path), read_only=True, config={"TimeZone": "UTC"})
    except duckdb.IOException as error:
        if "lock" in str(error).lower():
            raise WarehouseLockedError(str(error)) from error
        raise
    try:
        yield con
    except duckdb.CatalogException as error:
        raise WarehouseNotReadyError(str(error)) from error
    finally:
        con.close()
