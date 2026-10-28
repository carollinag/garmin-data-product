"""Caso de uso: montar o resumo estruturado (`TrainingSummary`) a partir da gold.

É o que a Nexa recebe, e também o que a API (`/summary`), o MCP e o dashboard mostram — sem
nunca tocar no LLM. Semana atual, semana anterior, recomendações das duas e a última atividade.
"""

from src.models.domain import TrainingSummary
from src.warehouse.interfaces import TrainingReader, WarehouseNotReadyError


class BuildTrainingSummaryUseCase:
    def __init__(self, training_reader: TrainingReader) -> None:
        self._training_reader = training_reader

    def run(self) -> TrainingSummary:
        weeks = self._training_reader.weeks(limit=2)
        if not weeks:
            raise WarehouseNotReadyError("A gold ainda não tem nenhuma semana.")
        recent = self._training_reader.recent_activities(limit=1)
        return TrainingSummary(
            current_week=weeks[0],
            previous_week=weeks[1] if len(weeks) > 1 else None,
            recommendations=self._training_reader.recommendations([w.week_start for w in weeks]),
            last_activity=recent[0] if recent else None,
        )
