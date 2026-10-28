from pathlib import Path

import duckdb
import pytest

from src.warehouse.training import DuckDbTrainingReader, pace_label


@pytest.mark.parametrize(("pace", "label"), [(5.5, "5:30"), (5.999, "6:00"), (None, None)])
def test_pace_label_matches_dbt_macro(pace, label) -> None:
    assert pace_label(pace) == label


def test_weeks_newest_first_with_formatted_pace(gold_warehouse: Path) -> None:
    weeks = DuckDbTrainingReader(gold_warehouse).weeks(limit=10)

    assert [w.week_start for w in weeks] == sorted((w.week_start for w in weeks), reverse=True)
    with_runs = [w for w in weeks if w.runs]
    assert with_runs and all(w.run_pace and ":" in w.run_pace for w in with_runs)


def test_recommendations_of_the_requested_weeks(gold_warehouse: Path) -> None:
    reader = DuckDbTrainingReader(gold_warehouse)
    week_with_run = next(w for w in reader.weeks(limit=10) if w.runs)

    recommendations = reader.recommendations([week_with_run.week_start])

    # Corrida sintética alterna 150/179 bpm: metade do tempo em Z5.
    assert "HIGH_INTENSITY_SHARE" in {r.code for r in recommendations}
    assert {r.week_start for r in recommendations} == {week_with_run.week_start}
    assert reader.recommendations([]) == []


def test_only_approved_exercises_reach_the_app(gold_warehouse: Path, tmp_path: Path) -> None:
    assert DuckDbTrainingReader(gold_warehouse).exercises("RETURN_AFTER_BREAK") == []

    approved = tmp_path / "approved.duckdb"
    approved.write_bytes(gold_warehouse.read_bytes())
    with duckdb.connect(str(approved)) as con:
        con.execute(
            "update gold.dim_exercise set review_status = 'aprovado', is_approved = true "
            "where exercise_id = 'caminhada_corrida'"
        )

    exercises = DuckDbTrainingReader(approved).exercises("RETURN_AFTER_BREAK")
    assert [e.exercise_id for e in exercises] == ["caminhada_corrida"]


def test_activities_and_hr_zones(gold_warehouse: Path) -> None:
    reader = DuckDbTrainingReader(gold_warehouse)

    recent = reader.recent_activities(limit=5)
    zones = reader.hr_zones(recent[0].activity_id)

    assert len(recent) == 2 and recent[0].start_local > recent[1].start_local
    assert reader.activity(recent[0].activity_id) == recent[0]
    assert reader.activity("nope") is None
    assert [z.zone_number for z in zones] == list(range(7))
