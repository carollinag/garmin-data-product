"""O app e cada página rodando de verdade (AppTest do Streamlit) sobre o warehouse sintético."""

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from src.config.settings import get_settings

_APP = Path(__file__).resolve().parents[2] / "src" / "dashboard" / "app.py"


@pytest.fixture
def warehouse_env(monkeypatch: pytest.MonkeyPatch):
    def use(path: Path) -> None:
        monkeypatch.setenv("WAREHOUSE_PATH", str(path))
        get_settings.cache_clear()
        st.cache_data.clear()
        st.cache_resource.clear()

    yield use
    get_settings.cache_clear()
    st.cache_data.clear()
    st.cache_resource.clear()


def _overview() -> None:
    from src.dashboard.views import overview

    overview.render()


def _activity() -> None:
    from src.dashboard.views import activity

    activity.render()


def _data_quality() -> None:
    from src.dashboard.views import data_quality

    data_quality.render()


def test_app_opens_on_overview(gold_warehouse: Path, warehouse_env) -> None:
    warehouse_env(gold_warehouse)

    at = AppTest.from_file(str(_APP), default_timeout=30).run()

    assert not at.exception
    assert at.title[0].value == "Visão geral"
    assert len(at.metric) == 4


@pytest.mark.parametrize("page", [_overview, _activity, _data_quality])
def test_each_page_renders_without_errors(gold_warehouse: Path, warehouse_env, page) -> None:
    warehouse_env(gold_warehouse)

    at = AppTest.from_function(page, default_timeout=30).run()

    assert not at.exception
    assert not at.warning


def test_activity_page_switches_activity(gold_warehouse: Path, warehouse_env) -> None:
    warehouse_env(gold_warehouse)
    at = AppTest.from_function(_activity, default_timeout=30).run()

    at.selectbox[0].select_index(1).run()

    assert not at.exception
    assert at.metric[0].value.endswith(" km")


def test_without_warehouse_explains_what_to_do(tmp_path: Path, warehouse_env) -> None:
    warehouse_env(tmp_path / "missing.duckdb")

    at = AppTest.from_function(_overview, default_timeout=30).run()

    assert not at.exception
    assert "data/landing/" in at.info[0].value
