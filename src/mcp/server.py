"""Servidor MCP — expõe ferramentas pequenas e reutilizáveis sobre dados do Strava.

Cada tool é fina: busca/normaliza dados via StravaDataSource, nunca calcula
métricas (isso é do Analytics Engine) e nunca decide recomendações.
Rodar com: uv run python -m src.mcp.server
"""

from mcp.server.fastmcp import FastMCP

from src.auth.oauth2_manager import OAuth2Manager
from src.config.settings import get_settings
from src.mcp.interfaces import StravaDataSource
from src.mcp.strava_client import StravaClient
from src.models.domain import Activity, AthleteStats, Stream

mcp = FastMCP("strava-insight")

_data_source: StravaDataSource = StravaClient(OAuth2Manager(get_settings()))


@mcp.tool()
def get_last_activity(athlete_id: int) -> Activity | None:
    """Retorna a atividade mais recente do atleta, ou None se não houver nenhuma."""
    return _data_source.get_last_activity(athlete_id)


@mcp.tool()
def get_activities(athlete_id: int, page: int = 1, per_page: int = 30) -> list[Activity]:
    """Lista atividades do atleta, paginadas."""
    return _data_source.get_activities(athlete_id, page=page, per_page=per_page)


@mcp.tool()
def get_activity(athlete_id: int, activity_id: int) -> Activity:
    """Retorna os detalhes de uma atividade específica."""
    return _data_source.get_activity(athlete_id, activity_id)


@mcp.tool()
def get_activity_stream(athlete_id: int, activity_id: int, keys: list[str]) -> list[Stream]:
    """Retorna streams (séries temporais) de uma atividade para as keys pedidas."""
    return _data_source.get_activity_stream(athlete_id, activity_id, keys)


@mcp.tool()
def get_week_activities(athlete_id: int) -> list[Activity]:
    """Lista as atividades da semana corrente (desde segunda-feira, UTC)."""
    return _data_source.get_week_activities(athlete_id)


@mcp.tool()
def get_month_activities(athlete_id: int) -> list[Activity]:
    """Lista as atividades do mês corrente."""
    return _data_source.get_month_activities(athlete_id)


@mcp.tool()
def get_personal_records(athlete_id: int) -> AthleteStats:
    """Retorna os totais/recordes nativos do Strava para o atleta."""
    return _data_source.get_personal_records(athlete_id)


if __name__ == "__main__":
    mcp.run()
