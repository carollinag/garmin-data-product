"""Servidor MCP — expõe a gold do warehouse como ferramentas pequenas e reutilizáveis.

Cada tool é fina: lê o que o dbt já calculou (via TrainingReader), nunca calcula métricas e
nunca decide recomendações. Serve para conversar com os próprios dados num cliente MCP
(Claude Desktop, por exemplo). Rodar com: uv run python -m src.mcp.server
"""

from datetime import date

from mcp.server.fastmcp import FastMCP

from src.models.domain import (
    ActivitySummary,
    Exercise,
    HrZoneTime,
    Recommendation,
    TrainingSummary,
    WeekSummary,
)
from src.services.container import build_container

mcp = FastMCP("garmin-training")

_container = build_container()


@mcp.tool()
def get_training_summary() -> TrainingSummary:
    """Resumo da semana atual e da anterior, com recomendações e a última atividade."""
    return _container.training_summary.run()


@mcp.tool()
def get_weeks(limit: int = 8) -> list[WeekSummary]:
    """Volume, pace e intensidade por semana (segunda a domingo), da mais recente para trás."""
    return _container.training_reader.weeks(limit=limit)


@mcp.tool()
def get_recommendations(week_starts: list[date]) -> list[Recommendation]:
    """Recomendações disparadas nas semanas pedidas (datas de segunda-feira), com exercícios."""
    return _container.training_reader.recommendations(week_starts)


@mcp.tool()
def get_exercises(rule_code: str) -> list[Exercise]:
    """Exercícios aprovados no catálogo para uma regra (ex.: RETURN_AFTER_BREAK)."""
    return _container.training_reader.exercises(rule_code)


@mcp.tool()
def get_recent_activities(limit: int = 10) -> list[ActivitySummary]:
    """Últimas atividades, da mais recente para trás."""
    return _container.training_reader.recent_activities(limit=limit)


@mcp.tool()
def get_activity(activity_id: str) -> ActivitySummary | None:
    """Detalhes de uma atividade."""
    return _container.training_reader.activity(activity_id)


@mcp.tool()
def get_activity_hr_zones(activity_id: str) -> list[HrZoneTime]:
    """Tempo em cada zona de FC de uma atividade (zonas vigentes na data)."""
    return _container.training_reader.hr_zones(activity_id)


if __name__ == "__main__":
    mcp.run()
