"""CLI para sincronizar atividades e conversar com a Nexa.

Rodar com: uv run python -m src.chat.cli <athlete_id> [--sync] [--summary] [--days N]

`--summary` imprime o resumo estruturado (o mesmo JSON que a Nexa receberia)
e sai, sem nunca acessar `container.llm_provider` — não exige nenhuma
credencial de IA configurada, só Strava. Útil para testar o pipeline
Strava -> Persistence -> Analytics -> Recommendations sem custo de LLM, ou
para colar o JSON em outro lugar e pedir a interpretação manualmente.

`--days N` troca a janela padrão de 7 dias (semana) por N dias — ex: 30 para
"o mês". Vale tanto para --summary quanto para o chat interativo.
"""

import sys

from src.database.base import init_db
from src.services.container import build_container

_DEFAULT_PERIOD_DAYS = 7


def main() -> None:
    args = sys.argv[1:]
    if not args:
        print("Uso: uv run python -m src.chat.cli <athlete_id> [--sync] [--summary] [--days N]")
        raise SystemExit(1)

    athlete_id = int(args[0])
    should_sync = "--sync" in args
    summary_only = "--summary" in args
    period_days = int(args[args.index("--days") + 1]) if "--days" in args else _DEFAULT_PERIOD_DAYS

    init_db()
    container = build_container()

    if should_sync:
        synced = container.sync_activities.run(athlete_id)
        print(f"{synced} atividades sincronizadas.")

    if summary_only:
        summary = container.chat_service.build_summary(athlete_id, period_days=period_days)
        print(summary.model_dump_json(indent=2))
        return

    print("Nexa pronta. Digite sua pergunta (Ctrl+C para sair).")
    while True:
        try:
            question = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not question:
            continue

        print(container.chat_service.ask(athlete_id, question, period_days=period_days))


if __name__ == "__main__":
    main()
