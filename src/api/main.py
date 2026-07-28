"""Camada de transporte HTTP (FastAPI). Sem lógica de negócio — delega para services/.

Rodar com: uv run uvicorn src.api.main:app --reload
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel

from src.database.base import init_db
from src.services.container import build_container

_container = build_container()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(
    title="Strava Insight",
    description="Análise de dados do Strava com MCP + IA.",
    version="0.1.0",
    lifespan=lifespan,
)


class AskRequest(BaseModel):
    athlete_id: int
    question: str


class AskResponse(BaseModel):
    answer: str


class SyncResponse(BaseModel):
    synced: int


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    answer = _container.chat_service.ask(request.athlete_id, request.question)
    return AskResponse(answer=answer)


@app.post("/sync/{athlete_id}", response_model=SyncResponse)
def sync(athlete_id: int) -> SyncResponse:
    synced = _container.sync_activities.run(athlete_id)
    return SyncResponse(synced=synced)
