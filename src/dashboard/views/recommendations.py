"""Recomendações: regras disparadas (calculadas no dbt) e exercícios sugeridos para cada uma."""

import pandas as pd
import streamlit as st

from src.dashboard import data
from src.dashboard import formatting as fmt

_SEVERITY = {
    "high": (":material/error:", "Alta"),
    "medium": (":material/warning:", "Média"),
    "low": (":material/info:", "Baixa"),
}
_REVIEW = {"aprovado": "Aprovado", "revisar": "Em revisão", "descartado": "Descartado"}


def _value(value, unit: str) -> str:
    decimals = 0 if unit in ("dias", "semanas") else 1
    return fmt.number(value, decimals, f" {unit}" if unit != "%" else "%")


def _evidence(row: pd.Series) -> str:
    unit = row["unit"]
    return (
        f"Valor: **{_value(row['observed_value'], unit)}** · "
        f"limite: {_value(row['threshold_value'], unit)}"
    )


def _week_title(week_start, is_complete: bool) -> str:
    title = f"Semana de {week_start:%d/%m/%Y}"
    return title if is_complete else f"{title} (em andamento)"


def _recommendation_card(row: pd.Series, exercises: pd.DataFrame) -> None:
    icon, severity = _SEVERITY.get(row["severity"], (":material/info:", row["severity"]))
    with st.container(border=True):
        st.markdown(f"{icon} **{row['label']}** · prioridade {severity.lower()}")
        st.caption(_evidence(row))
        suggested = exercises[exercises["rule_code"] == row["rule_code"]]
        for _, exercise in suggested.iterrows():
            status = _REVIEW.get(exercise["review_status"], exercise["review_status"])
            st.markdown(
                f"- **{exercise['name']}** ({exercise['prescription']}) — {exercise['how_to']} "
                f"· _{status}_"
            )


def render() -> None:
    st.title("Recomendações")
    st.caption(
        "Regras determinísticas calculadas no dbt (`gold.fct_recommendation`), com limites em "
        "`transform/seeds/recommendation_rules.csv`. A Nexa só explica o que está aqui e só "
        "recebe exercícios **aprovados** no catálogo."
    )
    recommendations = data.guarded(data.recommendations)
    exercises = data.guarded(data.rule_exercises)
    weekly = data.guarded(data.weekly_load)
    if weekly.empty:
        st.info("Nenhuma semana na gold ainda.", icon=":material/info:")
        return

    recent_weeks = weekly.sort_values("week_start", ascending=False).head(2)
    columns = st.columns(len(recent_weeks))
    for column, (_, week) in zip(columns, recent_weeks.iterrows(), strict=True):
        with column:
            st.subheader(_week_title(week["week_start"], week["is_complete_week"]))
            fired = recommendations[recommendations["week_start"] == week["week_start"]]
            if fired.empty:
                st.caption("Nenhuma regra disparou nesta semana.")
            for _, row in fired.iterrows():
                _recommendation_card(row, exercises)

    st.subheader("Histórico")
    if recommendations.empty:
        st.caption("Nenhuma regra disparou ainda.")
    else:
        st.dataframe(
            pd.DataFrame(
                {
                    "Semana": pd.to_datetime(recommendations["week_start"]).dt.strftime("%d/%m/%Y"),
                    "Recomendação": recommendations["label"],
                    "Prioridade": recommendations["severity"].map(
                        lambda s: _SEVERITY.get(s, ("", s))[1]
                    ),
                    "Valor": [
                        _value(v, u)
                        for v, u in zip(
                            recommendations["observed_value"], recommendations["unit"], strict=True
                        )
                    ],
                    "Limite": [
                        _value(v, u)
                        for v, u in zip(
                            recommendations["threshold_value"], recommendations["unit"], strict=True
                        )
                    ],
                }
            ),
            hide_index=True,
            use_container_width=True,
        )

    st.subheader("Catálogo de exercícios")
    st.caption(
        "Para aprovar um exercício, mude `review_status` para `aprovado` em "
        "`transform/seeds/exercises.csv` e rode o dbt (ou a DAG)."
    )
    catalog = exercises.drop_duplicates("exercise_id")
    st.dataframe(
        pd.DataFrame(
            {
                "Exercício": catalog["name"],
                "Tipo": catalog["category"],
                "Alvo": catalog["target"],
                "Prescrição": catalog["prescription"],
                "Situação": catalog["review_status"].map(lambda s: _REVIEW.get(s, s)),
            }
        ),
        hide_index=True,
        use_container_width=True,
    )
