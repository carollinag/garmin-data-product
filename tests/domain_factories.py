"""Objetos de domínio prontos para os testes do app (chat, LLM, API, MCP)."""

from datetime import date, datetime

from src.models.domain import (
    ActivitySummary,
    Exercise,
    Recommendation,
    TrainingSummary,
    WeekSummary,
)


def week(**overrides: object) -> WeekSummary:
    defaults = dict(
        week_start=date(2026, 10, 26),
        is_complete_week=False,
        runs=2,
        run_distance_km=9.4,
        moving_time_min=51.0,
        run_pace="5:25",
        run_distance_change_pct=-38.2,
        high_intensity_min=6.5,
        high_intensity_share_pct=12.7,
        longest_streak_days=2,
    )
    return WeekSummary(**{**defaults, **overrides})


def recommendation(**overrides: object) -> Recommendation:
    defaults = dict(
        week_start=date(2026, 10, 19),
        code="VOLUME_SPIKE",
        label="Priorize recuperação nos próximos dias",
        severity="medium",
        observed_value=31.5,
        threshold_value=20.0,
        reference_value=11.6,
        unit="%",
        exercises=[
            Exercise(
                exercise_id="mobilidade_tornozelo",
                name="Mobilidade de tornozelo na parede",
                category="mobilidade",
                target="tornozelo",
                prescription="2 × 10 por perna",
                how_to="Joelho até a parede sem tirar o calcanhar do chão",
            )
        ],
    )
    return Recommendation(**{**defaults, **overrides})


def activity(**overrides: object) -> ActivitySummary:
    defaults = dict(
        activity_id="abc",
        start_local=datetime(2026, 10, 27, 18, 10),
        sport="running",
        distance_km=5.02,
        moving_time_s=1690.0,
        avg_pace="5:37",
        avg_hr=154.0,
        max_hr=171.0,
        avg_cadence_spm=164.0,
        ascent_m=22.0,
    )
    return ActivitySummary(**{**defaults, **overrides})


def training_summary(**overrides: object) -> TrainingSummary:
    defaults = dict(
        current_week=week(),
        previous_week=week(week_start=date(2026, 10, 19), is_complete_week=True),
        recommendations=[recommendation()],
        last_activity=activity(),
    )
    return TrainingSummary(**{**defaults, **overrides})
