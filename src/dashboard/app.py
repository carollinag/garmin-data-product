"""Dashboard dos treinos do Garmin. Lê só a camada gold do warehouse, em modo somente leitura.

Rodar com: uv run streamlit run src/dashboard/app.py
"""

import streamlit as st

from src.dashboard import data
from src.dashboard.views import activity, data_quality, nexa, overview, recommendations

st.set_page_config(
    page_title="Treinos Garmin", page_icon=":material/directions_run:", layout="wide"
)

with st.sidebar:
    if st.button("Atualizar dados", icon=":material/refresh:", use_container_width=True):
        data.refresh()
    st.caption(
        "Os dados vêm da camada gold (dbt) e ficam em cache por 1 minuto. Depois de rodar a "
        "ingestão e o dbt, clique em **Atualizar dados**."
    )

st.navigation(
    [
        st.Page(
            overview.render,
            title="Visão geral",
            icon=":material/insights:",
            url_path="visao-geral",
            default=True,
        ),
        st.Page(
            activity.render,
            title="Atividade",
            icon=":material/directions_run:",
            url_path="atividade",
        ),
        st.Page(
            recommendations.render,
            title="Recomendações",
            icon=":material/tips_and_updates:",
            url_path="recomendacoes",
        ),
        st.Page(nexa.render, title="Nexa", icon=":material/chat:", url_path="nexa"),
        st.Page(
            data_quality.render,
            title="Qualidade dos dados",
            icon=":material/fact_check:",
            url_path="qualidade",
        ),
    ]
).run()
