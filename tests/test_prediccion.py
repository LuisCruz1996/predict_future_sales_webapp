"""Prueba de humo de la vista Predicción con AppTest (API simulado
apagado)."""

from pathlib import Path
from typing import Any

import pytest
import requests
import streamlit as st
from streamlit.testing.v1 import AppTest

from core.config import MAX_PAIRS
from services import api
from services.features import pair_features

VIEW = Path(__file__).resolve().parents[1] / "views" / "prediccion.py"
TIMEOUT_S = 120
SHOP, ITEM = 55, 492


@pytest.fixture
def at(monkeypatch) -> AppTest:
    """Vista recién cargada con el API apagado."""

    def _refuse(*args: Any, **kwargs: Any) -> Any:
        raise requests.ConnectionError("conexión rechazada")

    monkeypatch.setattr(api.requests, "get", _refuse)
    monkeypatch.setattr(api.requests, "post", _refuse)
    st.cache_data.clear()
    return AppTest.from_file(str(VIEW), default_timeout=TIMEOUT_S).run()


def test_carga_con_valores_tipicos(at) -> None:
    assert not at.exception
    assert at.selectbox(key="p1_producto").value is None
    assert at.session_state["p1_item_price_mean"] > 0
    assert any("API no disponible" in w.value for w in at.warning)


def test_elegir_par_calcula_historial(at) -> None:
    at.selectbox(key="p1_tienda").set_value(SHOP).run()
    at.selectbox(key="p1_producto").set_value(ITEM).run()
    assert not at.exception
    expected = pair_features(SHOP, ITEM)
    assert at.session_state["p1_pair_lag_1"] == expected["pair_lag_1"]
    assert at.session_state["p1_item_lag_1"] == pytest.approx(
        expected["item_lag_1"], abs=0)
    assert at.session_state["p1_item_age"] == expected["item_age"]


def test_incoherencia_bloquea_y_se_corrige(at) -> None:
    at.selectbox(key="p1_tienda").set_value(SHOP).run()
    at.selectbox(key="p1_producto").set_value(ITEM).run()
    at.number_input(key="p1_months_since_last_sale").set_value(5).run()
    assert at.button(key="p1_predecir").disabled
    at.button(key="p1_corregir").click().run()
    assert at.session_state["p1_months_since_last_sale"] == 1
    assert not at.button(key="p1_predecir").disabled


def test_api_apagado_muestra_error(at) -> None:
    at.button(key="p1_predecir").click().run()
    assert not at.exception
    assert any("uvicorn" in e.value for e in at.error)


def test_agregar_y_quitar_pares(at) -> None:
    while not at.button(key="pm_agregar").disabled:
        at.button(key="pm_agregar").click().run()
    assert at.session_state["pm_n"] == MAX_PAIRS
    assert not at.exception
    while not at.button(key="pm_quitar").disabled:
        at.button(key="pm_quitar").click().run()
    assert at.session_state["pm_n"] == 1
    at.button(key="pm_predecir").click().run()
    assert not at.exception
    assert any("API no disponible" in e.value for e in at.error)
