"""Modelos específicos de autenticação — não compartilhados fora de auth/.

Camadas acima do MCP nunca devem ver AthleteCredentials.
"""

from pydantic import BaseModel


class AthleteCredentials(BaseModel):
    athlete_id: int
    access_token: str
    refresh_token: str
    expires_at: int
