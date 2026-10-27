"""Visão geral: volume e intensidade por semana, evolução do pace e últimas atividades."""

import pandas as pd
import streamlit as st

from src.dashboard import charts, data
from src.dashboard import formatting as fmt
from src.dashboard.metrics import PeriodSummary, compare_periods
from src.dashboard.theme import palette_for


def _delta(current: float | None, previous: float | None, format_value) -> str | None:
    if current is None or previous is None:
        return None
    diff = current - previous
    sign = "+" if diff >= 0 else "-"
    return f"{sign}{format_value(abs(diff))}"


def _tiles(current: PeriodSummary, previous: PeriodSummary | None, weeks: int) -> None:
    prev = previous or PeriodSummary(0, 0.0, 0.0, None)
    has_previous = previous is not None
    pace_delta_s = (
        (current.run_pace_min_km - prev.run_pace_min_km) * 60
        if has_previous and current.run_pace_min_km and prev.run_pace_min_km
        else None
    )
    cols = st.columns(4)
    cols[0].metric(
        "Distância corrida",
        fmt.number(current.run_distance_km, 1, " km"),
        _delta(
            current.run_distance_km,
            prev.run_distance_km if has_previous else None,
            lambda v: fmt.number(v, 1, " km"),
        ),
        border=True,
    )
    cols[1].metric(
        "Corridas",
        str(current.runs),
        _delta(current.runs, prev.runs if has_previous else None, lambda v: f"{v:.0f}"),
        border=True,
    )
    cols[2].metric(
        "Pace médio das corridas",
        fmt.pace(current.run_pace_min_km),
        None
        if pace_delta_s is None
        else f"{'+' if pace_delta_s >= 0 else '-'}{abs(pace_delta_s):.0f} s/km",
        delta_color="inverse",
        border=True,
    )
    cols[3].metric(
        "Minutos em Z4 ou acima",
        fmt.number(current.high_intensity_min, 0, " min"),
        _delta(
            current.high_intensity_min,
            prev.high_intensity_min if has_previous else None,
            lambda v: fmt.number(v, 0, " min"),
        ),
        delta_color="off",
        border=True,
    )
    st.caption(
        f"Últimas {weeks} semanas (inclui a semana atual), comparadas com as {weeks} anteriores."
        if has_previous
        else f"Últimas {weeks} semanas. Ainda não há histórico para comparar."
    )


def _recent_table(activities: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Data": activities["start_local"].dt.strftime("%d/%m/%Y %H:%M"),
            "Esporte": activities["sport"].map(fmt.sport_label),
            "Distância (km)": activities["distance_km"].round(2),
            "Tempo em movimento": activities["moving_time_s"].map(fmt.duration),
            "Pace (min/km)": activities["avg_pace_label"],
            "FC média": activities["avg_hr"],
        }
    )


def render() -> None:
    st.title("Visão geral")
    weekly = data.guarded(data.weekly_load)
    activities = data.guarded(data.activities)
    if activities.empty:
        st.info("Nenhuma atividade na gold ainda.", icon=":material/info:")
        return
    palette = palette_for(st.context.theme.type)

    comparison = compare_periods(weekly, activities)
    _tiles(comparison.current, comparison.previous, comparison.weeks)

    left, right = st.columns(2)
    with left:
        st.subheader("Distância corrida por semana")
        st.altair_chart(
            charts.weekly_bars(weekly, "run_distance_km", "Distância (km)", palette),
            use_container_width=True,
        )
    with right:
        st.subheader("Minutos em Z4 ou acima por semana")
        st.altair_chart(
            charts.weekly_bars(weekly, "high_intensity_min", "Minutos", palette),
            use_container_width=True,
        )
    with st.expander("Ver dados por semana"):
        st.dataframe(weekly, hide_index=True, use_container_width=True)

    runs = activities[activities["sport"] == "running"]
    st.subheader("Pace das corridas")
    if runs.empty:
        st.caption("Nenhuma corrida ainda.")
    else:
        st.caption("Eixo invertido: quanto mais alto o ponto, mais rápida a corrida.")
        st.altair_chart(charts.pace_trend(runs, palette), use_container_width=True)

    st.subheader("Últimas atividades")
    st.dataframe(_recent_table(activities.head(10)), hide_index=True, use_container_width=True)
