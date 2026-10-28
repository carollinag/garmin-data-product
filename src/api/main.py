"""Camada de transporte HTTP (FastAPI). Sem lógica de negócio — delega para services/.

Rodar com: uv run uvicorn src.api.main:app --reload
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from src.models.domain import TrainingSummary
from src.services.container import build_container
from src.warehouse.interfaces import WarehouseLockedError, WarehouseNotReadyError

_container = build_container()

app = FastAPI(
    title="Treinos Garmin",
    description="Dados de treino do Garmin (warehouse DuckDB + dbt) explicados pela Nexa.",
    version="0.2.0",
)


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str


def _warehouse_unavailable(error: Exception) -> HTTPException:
    if isinstance(error, WarehouseLockedError):
        return HTTPException(503, "Warehouse sendo escrito (ingestão/dbt). Tente em instantes.")
    return HTTPException(503, "A gold ainda não foi construída. Rode a ingestão e o dbt.")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/summary", response_model=TrainingSummary)
def summary() -> TrainingSummary:
    """O resumo que a Nexa recebe, sem chamar o LLM."""
    try:
        return _container.training_summary.run()
    except (WarehouseLockedError, WarehouseNotReadyError) as error:
        raise _warehouse_unavailable(error) from error


@app.post("/chat/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    try:
        answer = _container.chat_service.ask(request.question)
    except (WarehouseLockedError, WarehouseNotReadyError) as error:
        raise _warehouse_unavailable(error) from error
    return AskResponse(answer=answer)
