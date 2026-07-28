"""CLI para sincronizar atividades e conversar com a Nexa.

Rodar com: uv run python -m src.chat.cli <athlete_id> [--sync]
"""

import sys

from src.database.base import init_db
from src.services.container import build_container


def main() -> None:
    args = sys.argv[1:]
    if not args:
        print("Uso: uv run python -m src.chat.cli <athlete_id> [--sync]")
        raise SystemExit(1)

    athlete_id = int(args[0])
    should_sync = "--sync" in args

    init_db()
    container = build_container()

    if should_sync:
        synced = container.sync_activities.run(athlete_id)
        print(f"{synced} atividades sincronizadas.")

    print("Nexa pronta. Digite sua pergunta (Ctrl+C para sair).")
    while True:
        try:
            question = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not question:
            continue

        print(container.chat_service.ask(athlete_id, question))


if __name__ == "__main__":
    main()
