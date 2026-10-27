"""Leitura da gold em DuckDB para o dashboard.

O DuckDB aceita um processo escrevendo ou vários lendo, nunca os dois juntos. Por isso cada
consulta abre uma conexão somente leitura e fecha em seguida: o dashboard aberto no navegador
não segura o arquivo, e a ingestão, o dbt e a DAG continuam podendo escrever.
"""

from pathlib import Path
from typing import TYPE_CHECKING

import duckdb

from src.warehouse.interfaces import WarehouseLockedError, WarehouseNotReadyError

if TYPE_CHECKING:
    # Só o dashboard lê a gold; o ambiente do pipeline (Airflow) não tem pandas.
    import pandas as pd

_ACTIVITY_COLUMNS = """
    activity_id, activity_date, start_local, sport, sub_sport, distance_km, moving_time_s,
    elapsed_time_s, paused_time_s, avg_pace_min_km, avg_pace_label, avg_hr, max_hr,
    avg_cadence_spm, ascent_m, calories_kcal, aerobic_training_effect,
    anaerobic_training_effect, num_laps, has_heart_rate, records_distance_km,
    records_moving_time_s, records_avg_hr
"""


class DuckDbGoldReader:
    def __init__(self, warehouse_path: str | Path) -> None:
        self._path = Path(warehouse_path)

    def weekly_load(self) -> "pd.DataFrame":
        return self._fetch("select * from gold.fct_weekly_load order by week_start")

    def activities(self) -> "pd.DataFrame":
        return self._fetch(
            f"select {_ACTIVITY_COLUMNS} from gold.fct_activity order by start_utc desc"
        )

    def laps(self, activity_id: str) -> "pd.DataFrame":
        return self._fetch(
            "select * exclude (activity_id, start_utc) from gold.fct_lap "
            "where activity_id = ? order by lap_index",
            [activity_id],
        )

    def hr_zones(self, activity_id: str) -> "pd.DataFrame":
        return self._fetch(
            "select z.zone_number, z.zone_label, d.lower_bpm, d.upper_bpm, "
            "z.seconds_calculated, z.seconds_device, z.seconds_diff "
            "from gold.fct_activity_hr_zone as z "
            "inner join gold.dim_hr_zones as d using (hr_zone_version_id, zone_number) "
            "where z.activity_id = ? order by z.zone_number",
            [activity_id],
        )

    def hr_zone_reconciliation(self) -> "pd.DataFrame":
        return self._fetch(
            "select activity_id, sum(seconds_device) as seconds_device, "
            "sum(abs(seconds_diff)) as seconds_abs_diff, max(abs(seconds_diff)) as max_zone_diff "
            "from gold.fct_activity_hr_zone group by activity_id"
        )

    def ingestion_runs(self, limit: int = 20) -> "pd.DataFrame":
        return self._fetch(
            "select * from bronze.ingestion_runs order by run_id desc limit ?", [limit]
        )

    def manifest_summary(self) -> "pd.DataFrame":
        return self._fetch(
            "select file_kind, status, count(*) as files, sum(rows_loaded) as rows_loaded "
            "from bronze.ingestion_manifest group by all order by file_kind, status"
        )

    def _fetch(self, sql: str, params: list | None = None) -> "pd.DataFrame":
        if not self._path.exists():
            raise WarehouseNotReadyError(f"Warehouse não encontrado em {self._path}.")
        try:
            con = duckdb.connect(str(self._path), read_only=True, config={"TimeZone": "UTC"})
        except duckdb.IOException as error:
            if "lock" in str(error).lower():
                raise WarehouseLockedError(str(error)) from error
            raise
        try:
            return con.execute(sql, params or []).df()
        except duckdb.CatalogException as error:
            raise WarehouseNotReadyError(str(error)) from error
        finally:
            con.close()
