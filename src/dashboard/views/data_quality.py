"""Qualidade dos dados: histórico de cargas e conciliação dos números com o relógio.

As tolerâncias são as dos testes de conciliação do dbt (transform/tests/): se uma atividade
passasse delas, o `dbt build` falharia e a gold não seria atualizada.
"""

import pandas as pd
import streamlit as st

from src.dashboard import data
from src.dashboard import formatting as fmt

_STATUS_LABELS = {
    "loaded": "Carregado",
    "skipped": "Já carregado",
    "ignored": "Ignorado",
    "failed": "Falhou",
}


def _runs_table(runs: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Execução": runs["run_id"],
            "Início (UTC)": runs["started_at"].dt.strftime("%d/%m/%Y %H:%M:%S"),
            "Duração": (runs["finished_at"] - runs["started_at"])
            .dt.total_seconds()
            .map(fmt.duration),
            "Arquivos vistos": runs["files_seen"],
            "Carregados": runs["files_loaded"],
            "Já carregados": runs["files_skipped"],
            "Ignorados": runs["files_ignored"],
            "Falharam": runs["files_failed"],
            "Linhas": runs["rows_loaded"],
        }
    )


def _reconciliation_table(activities: pd.DataFrame, zones: pd.DataFrame) -> pd.DataFrame:
    merged = activities.merge(zones, on="activity_id", how="left")
    distance_diff_pct = (
        100 * (merged["records_distance_km"] - merged["distance_km"]) / merged["distance_km"]
    )
    return pd.DataFrame(
        {
            "Data": merged["start_local"].dt.strftime("%d/%m/%Y %H:%M"),
            "Esporte": merged["sport"].map(fmt.sport_label),
            "Distância relógio (km)": merged["distance_km"],
            "Distância pontos (km)": merged["records_distance_km"],
            "Diferença distância (%)": distance_diff_pct.round(2),
            "Tempo relógio (s)": merged["moving_time_s"],
            "Tempo pontos (s)": merged["records_moving_time_s"],
            "Diferença tempo (s)": (
                merged["records_moving_time_s"] - merged["moving_time_s"]
            ).round(1),
            "FC média relógio": merged["avg_hr"],
            "FC média pontos": merged["records_avg_hr"],
            "Zonas: maior diferença (s)": merged["max_zone_diff"],
        }
    )


def render() -> None:
    st.title("Qualidade dos dados")

    st.subheader("Conciliação com o relógio")
    st.caption(
        "Os totais da gold vêm do resumo que o relógio grava. Aqui eles são comparados com os "
        "mesmos números recalculados ponto a ponto. Os testes do dbt barram a carga se a "
        "distância divergir mais de 1%, o tempo mais de 5 s (ou 1%) ou o tempo em alguma zona "
        "de FC mais de 5 s (ou 2%)."
    )
    activities = data.guarded(data.activities)
    zones = data.guarded(data.hr_zone_reconciliation)
    st.dataframe(
        _reconciliation_table(activities, zones), hide_index=True, use_container_width=True
    )

    st.subheader("Arquivos na bronze")
    manifest = data.guarded(data.manifest_summary)
    st.dataframe(
        pd.DataFrame(
            {
                "Tipo": manifest["file_kind"],
                "Situação": manifest["status"].map(lambda s: _STATUS_LABELS.get(s, s)),
                "Arquivos": manifest["files"],
                "Linhas": manifest["rows_loaded"],
            }
        ),
        hide_index=True,
        use_container_width=True,
    )
    failed = manifest.loc[manifest["status"] == "failed", "files"].sum()
    if failed:
        st.warning(
            f"{failed} arquivo(s) falharam na ingestão. Detalhes: "
            "`select source_path, error from bronze.ingestion_manifest where status = 'failed'`.",
            icon=":material/error:",
        )

    st.subheader("Execuções da ingestão")
    st.dataframe(
        _runs_table(data.guarded(data.ingestion_runs)), hide_index=True, use_container_width=True
    )
