"""Gráficos do dashboard (Altair). Funções puras: recebem DataFrame + paleta, devolvem o gráfico.

Convenções: um eixo y por gráfico (medidas de escala diferente viram gráficos separados), barras
finas com ponta arredondada, linhas de 2px, tooltip em toda marca. Pace é "quanto menor,
melhor", então o eixo de pace é invertido (mais rápido fica em cima).
"""

import altair as alt
import pandas as pd

from src.dashboard.formatting import duration
from src.dashboard.theme import ChartPalette

_PLOT_WIDTH_PX = 640
_PACE_LABEL = (
    "floor(datum.value) + ':' + "
    "(round(datum.value * 60) % 60 < 10 ? '0' : '') + round(datum.value * 60) % 60"
)


def _bar_size(count: int) -> int:
    """Barra com no máximo 24px e 60% do espaço de cada categoria; o resto é respiro."""
    return max(2, min(24, int(_PLOT_WIDTH_PX / max(count, 1) * 0.6)))


def _pace_axis(paces: pd.Series, title: str) -> alt.Y:
    """Eixo invertido, com folga em cima e embaixo para os pontos não encostarem na borda."""
    low, high = paces.min(), paces.max()
    margin = max((high - low) * 0.15, 0.1)
    return alt.Y(
        "avg_pace_min_km:Q",
        title=title,
        scale=alt.Scale(reverse=True, domain=[low - margin, high + margin], nice=False),
        axis=alt.Axis(labelExpr=_PACE_LABEL, tickCount=5),
    )


def weekly_bars(
    weekly: pd.DataFrame, field: str, value_title: str, palette: ChartPalette
) -> alt.Chart:
    """Uma barra por semana (semanas sem treino aparecem como zero, não somem)."""
    data = weekly[["week_start", field]].copy()
    # Eixo ordinal (uma posição por semana): no eixo de tempo as marcas caem no domingo e as
    # barras (segunda) ficam desalinhadas dos rótulos.
    data["week_label"] = pd.to_datetime(data["week_start"]).dt.strftime("%d/%m")
    return (
        alt.Chart(data)
        .mark_bar(color=palette.series, cornerRadiusEnd=4, size=_bar_size(len(data)))
        .encode(
            x=alt.X(
                "week_label:O",
                title=None,
                sort=None,
                axis=alt.Axis(labelAngle=0, labelOverlap=True),
            ),
            y=alt.Y(f"{field}:Q", title=value_title),
            tooltip=[
                alt.Tooltip("week_start:T", title="Semana de", format="%d/%m/%Y"),
                alt.Tooltip(f"{field}:Q", title=value_title, format=".1f"),
            ],
        )
    )


def _line_with_hover(base: alt.Chart, x_field: str, palette: ChartPalette) -> alt.LayerChart:
    """Linha + pontos, com régua vertical e ponto destacado no item mais próximo do mouse."""
    hover = alt.selection_point(on="pointerover", nearest=True, fields=[x_field], empty=False)
    line = base.mark_line(color=palette.series, strokeWidth=2, strokeCap="round")
    points = base.mark_point(
        filled=True, color=palette.series, stroke=palette.surface, strokeWidth=2
    ).encode(size=alt.condition(hover, alt.value(140), alt.value(70)))
    rule = (
        base.mark_rule(color=palette.muted, strokeWidth=1)
        .encode(opacity=alt.condition(hover, alt.value(1), alt.value(0)))
        .add_params(hover)
    )
    return alt.layer(rule, line, points)


def pace_trend(activities: pd.DataFrame, palette: ChartPalette) -> alt.LayerChart:
    """Pace médio de cada corrida ao longo do tempo."""
    data = activities[
        ["start_local", "avg_pace_min_km", "avg_pace_label", "distance_km", "avg_hr"]
    ].copy()
    base = alt.Chart(data).encode(
        x=alt.X("start_local:T", title=None, axis=alt.Axis(format="%d/%m", labelAngle=0)),
        y=_pace_axis(data["avg_pace_min_km"], "Pace médio (min/km)"),
        tooltip=[
            alt.Tooltip("start_local:T", title="Data", format="%d/%m/%Y %H:%M"),
            alt.Tooltip("avg_pace_label:N", title="Pace (min/km)"),
            alt.Tooltip("distance_km:Q", title="Distância (km)", format=".2f"),
            alt.Tooltip("avg_hr:Q", title="FC média (bpm)", format=".0f"),
        ],
    )
    return _line_with_hover(base, "start_local", palette)


def lap_pace(laps: pd.DataFrame, palette: ChartPalette) -> alt.LayerChart:
    """Pace de cada volta da atividade."""
    data = laps[["lap_index", "avg_pace_min_km", "avg_pace_label", "distance_km", "avg_hr"]].copy()
    data["lap_number"] = data["lap_index"] + 1
    base = alt.Chart(data).encode(
        x=alt.X("lap_number:O", title="Volta", axis=alt.Axis(labelAngle=0)),
        y=_pace_axis(data["avg_pace_min_km"], "Pace (min/km)"),
        tooltip=[
            alt.Tooltip("lap_number:O", title="Volta"),
            alt.Tooltip("avg_pace_label:N", title="Pace (min/km)"),
            alt.Tooltip("distance_km:Q", title="Distância (km)", format=".2f"),
            alt.Tooltip("avg_hr:Q", title="FC média (bpm)", format=".0f"),
        ],
    )
    return _line_with_hover(base, "lap_number", palette)


def _zone_name(row: pd.Series) -> str:
    if pd.isna(row["upper_bpm"]):
        bpm = f"≥ {row['lower_bpm']:.0f} bpm"
    elif row["zone_number"] == 0:
        bpm = f"< {row['upper_bpm'] + 1:.0f} bpm"
    else:
        bpm = f"{row['lower_bpm']:.0f}–{row['upper_bpm']:.0f} bpm"
    return f"{row['zone_label']} ({bpm})"


def hr_zones(zones: pd.DataFrame, palette: ChartPalette) -> alt.LayerChart:
    """Tempo em cada zona de FC (calculado pelos pontos), zona mais intensa em cima."""
    data = zones.sort_values("zone_number", ascending=False).copy()
    data["zone_name"] = data.apply(_zone_name, axis=1)
    data["minutes"] = data["seconds_calculated"] / 60
    data["time_label"] = data["seconds_calculated"].map(duration)
    data["color"] = data["zone_number"].map(palette.zone_color)
    base = alt.Chart(data, height=36 * len(data)).encode(
        y=alt.Y(
            "zone_name:N",
            title=None,
            sort=list(data["zone_name"]),
            axis=alt.Axis(labelLimit=260, ticks=False, domain=False),
        ),
        x=alt.X("minutes:Q", title="Minutos", axis=alt.Axis(tickCount=6)),
        tooltip=[
            alt.Tooltip("zone_name:N", title="Zona"),
            alt.Tooltip("time_label:N", title="Tempo"),
        ],
    )
    bars = base.mark_bar(cornerRadiusEnd=4, size=18).encode(
        color=alt.Color("color:N", scale=None, legend=None)
    )
    labels = (
        base.mark_text(align="left", dx=6, color=palette.text)
        .encode(text="time_label:N")
        .transform_filter("datum.minutes > 0")
    )
    return alt.layer(bars, labels)
