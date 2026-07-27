"""Camada de transporte HTTP (FastAPI). Sem lógica de negócio — delega para services/.

Rodar com: uv run uvicorn src.api.main:app --reload
"""

from fastapi import FastAPI

app = FastAPI(
    title="Strava Insight",
    description="Análise de dados do Strava com MCP + IA.",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
