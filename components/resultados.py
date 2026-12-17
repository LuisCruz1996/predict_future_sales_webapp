"""Resultados de la vista Predicción: modales y mensajes de error."""

from typing import Any

import pandas as pd
import streamlit as st

from components.graficas import (
    active_palette,
    pair_history_chart,
    show_chart,
)
from core.config import HISTORY_MONTHS, PREDICTION_BLOCK
from services.api import (
    ApiError,
    ApiServerError,
    ApiTimeoutError,
    ApiUnavailableError,
    ApiValidationError,
    Prediction,
)
from services.data import load_product_sales, month_label, pair_history

PREDICTION_LABEL = month_label(PREDICTION_BLOCK)


def show_api_error(error: ApiError) -> None:
    """Muestra una falla del API con un mensaje claro, sin romper la app.

    Args:
        error: Excepción de ``services.api``.
    """
    if isinstance(error, ApiUnavailableError):
        st.error(error.message, icon=":material/cloud_off:")
    elif isinstance(error, ApiTimeoutError):
        st.warning(error.message, icon=":material/timer_off:")
    elif isinstance(error, ApiValidationError):
        reasons = "\n".join(f"- {reason}" for reason in error.reasons)
        st.error("El API rechazó los datos (HTTP 422):\n\n" + reasons,
                 icon=":material/block:")
    elif isinstance(error, ApiServerError):
        st.error(error.message, icon=":material/error:")
    else:
        st.error(error.message, icon=":material/error:")


@st.dialog("Predicción de ventas", width="medium")
def show_one_result(result: Prediction, pair: dict[str, Any]) -> None:
    """Modal con la predicción de un par.

    Args:
        result: Respuesta del API.
        pair: ``shop_label``, ``item_label``, ``shop_id`` e ``item_id``
            (``None`` sin producto).
    """
    st.metric(f"Unidades estimadas para {PREDICTION_LABEL}",
              f"{result.value:,.2f}", border=True,
              help="Predicción de item_cnt_month del modelo, en el rango "
                   "[0, 20].")
    st.markdown(f"**Tienda:** {pair['shop_label']}  \n"
                f"**Producto:** {pair['item_label']}  \n"
                f"**Fecha y hora:** {result.timestamp}  \n"
                f"**UUID:** `{result.uuid}`")
    if pair.get("item_id") is None:
        st.caption("Combinación típica sin producto: no hay historial "
                   "que graficar.")
        return
    first = PREDICTION_BLOCK - HISTORY_MONTHS
    history = pair_history(load_product_sales(), pair["shop_id"],
                           pair["item_id"], first, PREDICTION_BLOCK - 1)
    show_chart(pair_history_chart(history, result.value, PREDICTION_LABEL,
                                  active_palette()),
               "g_historial_par",
               f"Ventas del par en los últimos {HISTORY_MONTHS} meses y la "
               "predicción de noviembre de 2015.")
    st.caption(f"Ventas del par en los últimos {HISTORY_MONTHS} meses "
               "(sin recortar) y la predicción en naranja.")


@st.dialog("Predicción de varios pares", width="large")
def show_many_results(results: list[Prediction],
                      pairs: list[dict[str, Any]]) -> None:
    """Modal con la tabla de predicciones de varios pares.

    Args:
        results: Respuestas del API, en el orden de los pares.
        pairs: ``shop_label`` e ``item_label`` de cada par.
    """
    table = pd.DataFrame({
        "Par": [f"Par {i + 1}" for i in range(len(results))],
        "Tienda": [pair["shop_label"] for pair in pairs],
        "Producto": [pair["item_label"] for pair in pairs],
        "Predicción (unidades)": [r.value for r in results],
        "Fecha y hora": [r.timestamp for r in results],
        "UUID": [r.uuid for r in results],
        "Error": [r.error or "" for r in results],
    })
    failed = sum(r.value is None for r in results)
    if failed:
        st.warning(f"{failed} par(es) no se predijeron; revisa la columna "
                   "Error.", icon=":material/warning:")
    st.dataframe(
        table, hide_index=True, width="stretch",
        column_config={"Predicción (unidades)": st.column_config.NumberColumn(
            format="%.2f")},
        alt="Tabla con la predicción, fecha, UUID y error de cada par.")
