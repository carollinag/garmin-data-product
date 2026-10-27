"""Uma atividade: totais, pace por volta, dinâmica de corrida e tempo em cada zona de FC."""

import pandas as pd
import streamlit as st

from src.dashboard import charts, data
from src.dashboard import formatting as fmt
from src.dashboard.theme import palette_for


def _option_label(row: pd.Series) -> str:
    return (
        f"{row['start_local']:%d/%m/%Y %H:%M} · {fmt.sport_label(row['sport'])} · "
        f"{fmt.number(row['distance_km'], 2, ' km')}"
    )


def _tiles(activity: pd.Series) -> None:
    first, second = st.columns(3), st.columns(3)
    first[0].metric("Distância", fmt.number(activity["distance_km"], 2, " km"), border=True)
    first[1].metric("Tempo em movimento", fmt.duration(activity["moving_time_s"]), border=True)
    first[2].metric("Pace médio", fmt.pace(activity["avg_pace_min_km"]), border=True)
    second[0].metric("FC média", fmt.number(activity["avg_hr"], 0, " bpm"), border=True)
    second[1].metric("Cadência", fmt.number(activity["avg_cadence_spm"], 0, " ppm"), border=True)
    second[2].metric("Subida", fmt.number(activity["ascent_m"], 0, " m"), border=True)
    if not fmt.is_missing(activity["paused_time_s"]) and activity["paused_time_s"] > 0:
        st.caption(f"Pausado por {fmt.duration(activity['paused_time_s'])} (fora do pace).")


def _laps_table(laps: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Volta": laps["lap_index"] + 1,
            "Distância (km)": laps["distance_km"].round(2),
            "Tempo": laps["moving_time_s"].map(fmt.duration),
            "Pace (min/km)": laps["avg_pace_label"],
            "FC média": laps["avg_hr"],
            "FC máx.": laps["max_hr"],
            "Cadência (ppm)": laps["avg_cadence_spm"],
            "Passada (m)": laps["avg_step_length_m"],
            "Oscilação vertical (cm)": laps["avg_vertical_oscillation_cm"],
            "Contato com o solo (ms)": laps["avg_stance_time_ms"],
        }
    )


def render() -> None:
    st.title("Atividade")
    activities = data.guarded(data.activities)
    if activities.empty:
        st.info("Nenhuma atividade na gold ainda.", icon=":material/info:")
        return
    palette = palette_for(st.context.theme.type)

    ids_by_label = dict(
        zip(activities.apply(_option_label, axis=1), activities["activity_id"], strict=True)
    )
    activity_id = ids_by_label[st.selectbox("Atividade", list(ids_by_label))]
    activity = activities.set_index("activity_id").loc[activity_id]
    _tiles(activity)

    laps = data.guarded(data.laps, activity_id)
    st.subheader("Pace por volta")
    if len(laps) > 1:
        st.caption("Eixo invertido: quanto mais alto o ponto, mais rápida a volta.")
        st.altair_chart(charts.lap_pace(laps, palette), use_container_width=True)
    st.dataframe(_laps_table(laps), hide_index=True, use_container_width=True)

    st.subheader("Tempo em cada zona de FC")
    if not activity["has_heart_rate"]:
        st.caption("Esta atividade não tem frequência cardíaca.")
        return
    zones = data.guarded(data.hr_zones, activity_id)
    st.altair_chart(charts.hr_zones(zones, palette), use_container_width=True)
    st.caption(
        "Tempo calculado a partir dos pontos da atividade, com as zonas vigentes na data "
        "(histórico SCD2). A comparação com o que o relógio registrou está em "
        "**Qualidade dos dados**."
    )
