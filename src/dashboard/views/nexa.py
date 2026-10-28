"""Nexa: perguntas em linguagem natural sobre o resumo da gold (o LLM só interpreta)."""

import streamlit as st

from src.warehouse.interfaces import WarehouseLockedError, WarehouseNotReadyError

_HISTORY_KEY = "nexa_history"


@st.cache_resource
def _container():
    # Import tardio: o app (SDKs de LLM) só é carregado quando alguém abre esta página.
    from src.services.container import build_container

    return build_container()


def _summary_expander(container) -> None:
    with st.expander("Ver o resumo que a Nexa recebe"):
        try:
            st.json(container.training_summary.run().model_dump(mode="json"))
        except (WarehouseLockedError, WarehouseNotReadyError):
            st.caption("O resumo não está disponível agora (warehouse ocupado ou sem gold).")


def render() -> None:
    from src.llm.factory import is_llm_configured

    st.title("Nexa")
    st.caption(
        "Assistente que explica seus números. Ela não calcula nem decide nada: recebe o resumo "
        "da gold (semana atual, anterior e recomendações) e coloca em palavras."
    )
    container = _container()
    _summary_expander(container)

    if not is_llm_configured(container.settings):
        st.info(
            "Para conversar com a Nexa, configure `LLM_PROVIDER` e a chave do provedor no `.env` "
            "(ver `.env.example`) e reinicie o dashboard.",
            icon=":material/key:",
        )
        return

    history: list[tuple[str, str]] = st.session_state.setdefault(_HISTORY_KEY, [])
    for role, text in history:
        st.chat_message(role).markdown(text)

    question = st.chat_input("Pergunte sobre seus treinos")
    if not question:
        return
    st.chat_message("user").markdown(question)
    try:
        with st.spinner("Nexa pensando..."):
            answer = container.chat_service.ask(question)
    except WarehouseLockedError:
        st.warning("O warehouse está sendo escrito agora. Tente de novo em instantes.")
        return
    except WarehouseNotReadyError:
        st.info("Ainda não há dados na gold. Rode a ingestão e o dbt.")
        return
    except Exception as error:  # erro do provedor de LLM (chave, cota, rede) vira mensagem
        st.error(f"O provedor de LLM respondeu com erro: {type(error).__name__}.")
        return
    st.chat_message("assistant").markdown(answer)
    history.extend([("user", question), ("assistant", answer)])
