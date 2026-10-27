"""Regras de negócio concretas. Cada uma satisfaz o Protocol `Rule` — nenhuma

gera texto livre, só decide se dispara e com que contexto estruturado.
"""

from src.models.domain import Activity, Recommendation, RecommendationContext

_VOLUME_SPIKE_THRESHOLD_PCT = 20.0
_CONSECUTIVE_DAYS_THRESHOLD = 4
_PACE_IMPROVEMENT_THRESHOLD_PCT = -3.0
_LOW_VOLUME_DISTANCE_KM = 5.0


class WeeklyVolumeSpikeRule:
    """Volume da semana subiu mais que o limite em relação à semana anterior."""

    def evaluate(self, context: RecommendationContext) -> Recommendation | None:
        previous = context.previous
        if previous is None or previous.total_distance_km <= 0:
            return None

        increase_pct = (
            (context.current.total_distance_km - previous.total_distance_km)
            / previous.total_distance_km
            * 100
        )
        if increase_pct <= _VOLUME_SPIKE_THRESHOLD_PCT:
            return None

        return Recommendation(
            code="VOLUME_SPIKE",
            label="Priorize recuperação nos próximos dias",
            severity="medium",
            context={
                "increase_pct": round(increase_pct, 1),
                "current_distance_km": context.current.total_distance_km,
                "previous_distance_km": previous.total_distance_km,
            },
        )


class ConsecutiveTrainingDaysRule:
    """Sequência de dias consecutivos treinando acima do limite saudável."""

    def evaluate(self, context: RecommendationContext) -> Recommendation | None:
        streak = _longest_consecutive_day_streak(context.activities)
        if streak < _CONSECUTIVE_DAYS_THRESHOLD:
            return None

        return Recommendation(
            code="CONSECUTIVE_TRAINING_DAYS",
            label="Inclua um dia de descanso",
            severity="medium",
            context={"consecutive_days": streak},
        )


class PaceImprovingRule:
    """Pace médio melhorou (ficou mais rápido) de forma consistente vs o período anterior."""

    def evaluate(self, context: RecommendationContext) -> Recommendation | None:
        pace_trend = next(
            (trend for trend in context.trends if trend.metric == "pace_seconds_per_km"), None
        )
        if pace_trend is None or pace_trend.change_pct > _PACE_IMPROVEMENT_THRESHOLD_PCT:
            return None

        return Recommendation(
            code="PACE_IMPROVING",
            label="Seu pace está evoluindo",
            severity="low",
            context={
                "change_pct": pace_trend.change_pct,
                "current_pace_seconds_per_km": pace_trend.current_value,
            },
        )


class LowVolumeRule:
    """Volume do período muito baixo — sugerir retomar com uma corrida leve."""

    def evaluate(self, context: RecommendationContext) -> Recommendation | None:
        if context.current.total_distance_km >= _LOW_VOLUME_DISTANCE_KM:
            return None

        return Recommendation(
            code="LOW_VOLUME",
            label="Retome com uma corrida leve",
            severity="low",
            context={
                "period_distance_km": context.current.total_distance_km,
                "period_runs": context.current.runs_count,
            },
        )


def _longest_consecutive_day_streak(activities: list[Activity]) -> int:
    days = sorted({activity.start_date.date() for activity in activities})
    if not days:
        return 0

    longest = current = 1
    for previous_day, day in zip(days, days[1:], strict=False):
        if (day - previous_day).days == 1:
            current += 1
            longest = max(longest, current)
        else:
            current = 1
    return longest
