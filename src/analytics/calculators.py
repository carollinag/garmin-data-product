"""Calculators — um por família de métrica, cada um com responsabilidade única.

Toda a matemática do projeto vive aqui. Nenhum deles decide recomendações nem
gera texto — só números.
"""

from collections import Counter

from src.analytics.pace import format_pace
from src.models.domain import Activity


class DistanceCalculator:
    def calculate(self, activities: list[Activity]) -> dict[str, float]:
        if not activities:
            return {"total_distance_km": 0.0, "longest_run_km": 0.0}

        return {
            "total_distance_km": round(sum(a.distance_km for a in activities), 2),
            "longest_run_km": round(max(a.distance_km for a in activities), 2),
        }


class PaceCalculator:
    """Pace em "mm:ss" por km. `min_pace`/`max_pace` são o mínimo/máximo numérico

    entre as atividades — ou seja, min_pace é a corrida mais rápida (menos
    minutos por km) e max_pace é a mais lenta.
    """

    def calculate(self, activities: list[Activity]) -> dict[str, str]:
        paced = [a for a in activities if a.distance_km > 0]
        if not paced:
            zero = "0:00"
            return {
                "average_pace": zero,
                "max_pace": zero,
                "min_pace": zero,
                "fastest_run_pace": zero,
            }

        total_time_s = sum(a.moving_time_s for a in paced)
        total_distance_km = sum(a.distance_km for a in paced)
        per_activity_pace_s = [a.moving_time_s / a.distance_km for a in paced]

        return {
            "average_pace": format_pace(total_time_s / total_distance_km),
            "max_pace": format_pace(max(per_activity_pace_s)),
            "min_pace": format_pace(min(per_activity_pace_s)),
            "fastest_run_pace": format_pace(min(per_activity_pace_s)),
        }


class TimeCalculator:
    def calculate(self, activities: list[Activity]) -> dict[str, int]:
        if not activities:
            return {"total_moving_time_s": 0, "average_moving_time_s": 0}

        total = sum(a.moving_time_s for a in activities)
        return {
            "total_moving_time_s": total,
            "average_moving_time_s": round(total / len(activities)),
        }


class ElevationCalculator:
    def calculate(self, activities: list[Activity]) -> dict[str, float]:
        return {
            "total_elevation_gain_m": round(sum(a.total_elevation_gain_m for a in activities), 1)
        }


class FrequencyCalculator:
    def calculate(self, activities: list[Activity]) -> dict[str, int | str | None]:
        weekday_counts = Counter(a.start_date.strftime("%A") for a in activities)
        most_active = weekday_counts.most_common(1)[0][0] if weekday_counts else None
        return {"runs_count": len(activities), "most_active_weekday": most_active}


class ConsistencyCalculator:
    """Quanto mais regular o intervalo entre dias com corrida, mais perto de 1.0."""

    def calculate(self, activities: list[Activity]) -> dict[str, float]:
        if len(activities) < 2:
            return {"consistency_score": 1.0 if activities else 0.0}

        days = sorted({a.start_date.date() for a in activities})
        if len(days) < 2:
            return {"consistency_score": 1.0}

        gaps = [(days[i + 1] - days[i]).days for i in range(len(days) - 1)]
        mean_gap = sum(gaps) / len(gaps)
        variance = sum((gap - mean_gap) ** 2 for gap in gaps) / len(gaps)
        coefficient_of_variation = (variance**0.5 / mean_gap) if mean_gap else 0.0

        return {"consistency_score": round(max(0.0, 1 - coefficient_of_variation), 2)}
