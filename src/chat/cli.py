"""CLI para conversar com a Nexa sobre os treinos que estão na gold.

Rodar com: uv run python -m src.chat.cli [--summary]

`--summary` imprime o resumo estruturado (o mesmo JSON que a Nexa receberia) e sai, sem nunca
acessar `container.llm_provider` — não exige nenhuma credencial de IA. Útil para conferir o que
o dbt entregou, ou para colar o JSON em outro lugar e pedir a interpretação manualmente.
"""

import sys

from src.services.container import build_container
from src.warehouse.interfaces import WarehouseLockedError, WarehouseNotReadyError


def main() -> None:
    container = build_container()
    try:
        if "--summary" in sys.argv[1:]:
            print(container.training_summary.run().model_dump_json(indent=2))
            return
        _chat(container)
    except WarehouseLockedError:
        print("O warehouse está sendo escrito (ingestão/dbt/DAG). Tente de novo em instantes.")
        raise SystemExit(1) from None
    except WarehouseNotReadyError:
        print("A gold ainda não foi construída. Rode a ingestão e o dbt (docs/data_sources.md).")
        raise SystemExit(1) from None


def _chat(container) -> None:
    print("Nexa pronta. Digite sua pergunta (Ctrl+C para sair).")
    while True:
        try:
            question = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question:
            print(container.chat_service.ask(question))


if __name__ == "__main__":
    main()
