"""Leitura tipada da gold (modelos de domínio) para a Nexa, a API e o MCP.

Não usa pandas: o ambiente do app não precisa do dashboard instalado.
"""

from datetime import date
from pathlib import Path

from src.models.domain import ActivitySummary, Exercise, HrZoneTime, Recommendation, WeekSummary
from src.warehouse.connection import read_only_connection

_ACTIVITY_SQL = """
    select activity_id, start_local, sport, distance_km, moving_time_s,
        avg_pace_label as avg_pace, avg_hr, max_hr, avg_cadence_spm, ascent_m
    from gold.fct_activity
"""


def pace_label(minutes_per_km: float | None) -> str | None:
    """5.5 → '5:30' (mesma convenção da macro `pace_label` do dbt: arredonda os segundos)."""
    if minutes_per_km is None:
        return None
    minutes, seconds = divmod(round(minutes_per_km * 60), 60)
    return f"{minutes}:{seconds:02d}"


class DuckDbTrainingReader:
    def __init__(self, warehouse_path: str | Path) -> None:
        self._path = Path(warehouse_path)

    def weeks(self, limit: int = 2) -> list[WeekSummary]:
        rows = self._rows(
            "select week_start, is_complete_week, runs_count as runs, run_distance_km, "
            "moving_time_min, run_pace_min_km, run_distance_change_pct, high_intensity_min, "
            "high_intensity_share_pct, longest_streak_days "
            "from gold.fct_weekly_load order by week_start desc limit ?",
            [limit],
        )
        return [WeekSummary(**row, run_pace=pace_label(row.pop("run_pace_min_km"))) for row in rows]

    def recommendations(self, week_starts: list[date]) -> list[Recommendation]:
        if not week_starts:
            return []
        rows = self._rows(
            "select week_start, rule_code as code, label, severity, observed_value, "
            "threshold_value, reference_value, unit from gold.fct_recommendation "
            "where list_contains(?, week_start) order by week_start desc, rule_code",
            [week_starts],
        )
        exercises = self._approved_exercises_by_rule()
        return [Recommendation(**row, exercises=exercises.get(row["code"], [])) for row in rows]

    def exercises(self, rule_code: str) -> list[Exercise]:
        return self._approved_exercises_by_rule().get(rule_code, [])

    def recent_activities(self, limit: int = 10) -> list[ActivitySummary]:
        rows = self._rows(f"{_ACTIVITY_SQL} order by start_utc desc limit ?", [limit])
        return [ActivitySummary(**row) for row in rows]

    def activity(self, activity_id: str) -> ActivitySummary | None:
        rows = self._rows(f"{_ACTIVITY_SQL} where activity_id = ?", [activity_id])
        return ActivitySummary(**rows[0]) if rows else None

    def hr_zones(self, activity_id: str) -> list[HrZoneTime]:
        rows = self._rows(
            "select z.zone_number, z.zone_label, d.lower_bpm, d.upper_bpm, "
            "z.seconds_calculated as seconds "
            "from gold.fct_activity_hr_zone as z "
            "inner join gold.dim_hr_zones as d using (hr_zone_version_id, zone_number) "
            "where z.activity_id = ? order by z.zone_number",
            [activity_id],
        )
        return [HrZoneTime(**row) for row in rows]

    def _approved_exercises_by_rule(self) -> dict[str, list[Exercise]]:
        rows = self._rows(
            "select b.rule_code, e.exercise_id, e.name, e.category, e.target, e.prescription, "
            "e.how_to from gold.bridge_rule_exercise as b "
            "inner join gold.dim_exercise as e using (exercise_id) "
            "where e.is_approved order by b.rule_code, b.priority"
        )
        by_rule: dict[str, list[Exercise]] = {}
        for row in rows:
            by_rule.setdefault(row.pop("rule_code"), []).append(Exercise(**row))
        return by_rule

    def _rows(self, sql: str, params: list | None = None) -> list[dict]:
        with read_only_connection(self._path) as con:
            cursor = con.execute(sql, params or [])
            columns = [column[0] for column in cursor.description]
            return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
