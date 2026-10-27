import pandas as pd

from src.dashboard import charts
from src.dashboard.theme import palette_for


def _layers(spec: dict) -> list[dict]:
    return spec.get("layer", [spec])


def test_pace_axis_is_reversed_so_faster_is_up() -> None:
    runs = pd.DataFrame(
        {
            "start_local": pd.to_datetime(["2026-09-01 18:00", "2026-09-15 18:00"]),
            "avg_pace_min_km": [5.5, 5.2],
            "avg_pace_label": ["5:30", "5:12"],
            "distance_km": [5.0, 6.0],
            "avg_hr": [150, 152],
        }
    )

    spec = charts.pace_trend(runs, palette_for("light")).to_dict()

    layers = _layers(spec)
    line = next(layer for layer in layers if layer["mark"]["type"] == "line")
    assert line["encoding"]["y"]["scale"]["reverse"] is True


def test_weekly_bars_cap_thickness_and_keep_empty_weeks() -> None:
    weekly = pd.DataFrame(
        {"week_start": pd.to_datetime(["2026-08-31", "2026-09-07"]), "run_distance_km": [5, 0]}
    )

    spec = charts.weekly_bars(weekly, "run_distance_km", "km", palette_for("dark")).to_dict()

    assert spec["mark"]["size"] == 24
    assert spec["mark"]["color"] == palette_for("dark").series
    assert len(next(iter(spec["datasets"].values()))) == 2


def test_hr_zones_use_ordinal_ramp_per_theme_and_neutral_outside_zones() -> None:
    zones = pd.DataFrame(
        {
            "zone_number": [0, 1, 5, 6],
            "zone_label": ["Abaixo da Z1", "Z1 Aquecimento", "Z5 Máximo", "Acima da FC máxima"],
            "lower_bpm": [0, 100, 180, 199],
            "upper_bpm": [99, 119, 198, None],
            "seconds_calculated": [10.0, 60.0, 30.0, 0.0],
        }
    )

    for theme in ("light", "dark"):
        palette = palette_for(theme)
        spec = charts.hr_zones(zones, palette).to_dict()
        rows = next(iter(spec["datasets"].values()))
        colors = {row["zone_number"]: row["color"] for row in rows}

        assert colors == {
            0: palette.muted, 1: palette.zones[0], 5: palette.zones[4], 6: palette.muted
        }
        assert [row["zone_name"] for row in rows][0] == "Acima da FC máxima (≥ 199 bpm)"
        assert rows[-1]["zone_name"] == "Abaixo da Z1 (< 100 bpm)"
