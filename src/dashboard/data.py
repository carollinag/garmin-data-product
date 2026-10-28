"""Acesso aos dados pelo dashboard: cache curto por cima do `GoldReader` + erros amigáveis.

O cache (60 s) evita abrir o arquivo do warehouse a cada clique; "Atualizar dados" limpa.
"""

from collections.abc import Callable

import pandas as pd
import streamlit as st

from src.services.pipeline_container import build_pipeline_container
from src.warehouse.interfaces import GoldReader, WarehouseLockedError, WarehouseNotReadyError

_TTL_S = 60


@st.cache_resource
def _reader() -> GoldReader:
    return build_pipeline_container().gold_reader


@st.cache_data(ttl=_TTL_S, show_spinner=False)
def weekly_load() -> pd.DataFrame:
    return _reader().weekly_load()


@st.cache_data(ttl=_TTL_S, show_spinner=False)
def activities() -> pd.DataFrame:
    return _reader().activities()


@st.cache_data(ttl=_TTL_S, show_spinner=False)
def laps(activity_id: str) -> pd.DataFrame:
    return _reader().laps(activity_id)


@st.cache_data(ttl=_TTL_S, show_spinner=False)
def hr_zones(activity_id: str) -> pd.DataFrame:
    return _reader().hr_zones(activity_id)


@st.cache_data(ttl=_TTL_S, show_spinner=False)
def hr_zone_reconciliation() -> pd.DataFrame:
    return _reader().hr_zone_reconciliation()


@st.cache_data(ttl=_TTL_S, show_spinner=False)
def recommendations() -> pd.DataFrame:
    return _reader().recommendations()


@st.cache_data(ttl=_TTL_S, show_spinner=False)
def rule_exercises() -> pd.DataFrame:
    return _reader().rule_exercises()


@st.cache_data(ttl=_TTL_S, show_spinner=False)
def ingestion_runs() -> pd.DataFrame:
    return _reader().ingestion_runs()


@st.cache_data(ttl=_TTL_S, show_spinner=False)
def manifest_summary() -> pd.DataFrame:
    return _reader().manifest_summary()


def refresh() -> None:
    st.cache_data.clear()


def guarded[T](load: Callable[..., T], *args) -> T:
    """Carrega ou para a página com uma mensagem que diz o que fazer."""
    try:
        return load(*args)
    except WarehouseLockedError:
        st.warning(
            "O warehouse está sendo escrito agora (ingestão, dbt ou a DAG do Airflow). "
            "Espere terminar e clique em **Atualizar dados**.",
            icon=":material/hourglass_top:",
        )
    except WarehouseNotReadyError:
        st.info(
            "Ainda não há dados na gold. Salve os arquivos do Garmin em `data/landing/` e rode "
            "a ingestão e o dbt (ou a DAG `garmin_pipeline`). Passo a passo em "
            "`docs/data_sources.md`.",
            icon=":material/info:",
        )
    st.stop()
