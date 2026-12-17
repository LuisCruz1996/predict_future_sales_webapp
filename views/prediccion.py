"""Vista Predicción: estimación con el API para uno o varios pares.

La web app nunca carga el modelo: arma las 21 variables de cada par con
el feature store local y llama al API.
"""

from typing import Any

import streamlit as st

from components.formularios import (
    apply_fixes,
    drop_pair,
    init_pair,
    key,
    matrix_prefix,
    render_issues,
    render_matrix,
    render_single_form,
)
from components.resultados import (
    show_api_error,
    show_many_results,
    show_one_result,
)
from core.config import (
    API_START_COMMAND,
    MAX_PAIRS,
    MIN_PAIRS,
    PREDICTION_MONTH_LABEL,
    SALES_API_URL,
)
from services.api import ApiError, cached_health, predict_many, predict_one
from services.data import load_shops, load_subcategories, product_labels

SINGLE_PREFIX = "p1_"
PAIRS_KEY = "pm_n"
DEFAULT_PAIRS = 2


def pair_labels(prefix: str, row: dict[str, Any]) -> dict[str, Any]:
    """Etiquetas de tienda y producto de un par para los resultados.

    Args:
        prefix: Prefijo del par.
        row: Fila enviada al API.

    Returns:
        shop_id, item_id, shop_label e item_label.
    """
    shops = load_shops().set_index("shop_id")
    item_id = st.session_state.get(key(prefix, "producto"))
    if item_id is None:
        subcategory = load_subcategories().set_index(
            "item_category_id").loc[row["item_category_id"], "etiqueta_es"]
        item_label = f"Combinación típica (subcategoría {subcategory})"
    else:
        item_label = product_labels()[int(item_id)]
    return {"shop_id": row["shop_id"],
            "item_id": None if item_id is None else int(item_id),
            "shop_label": shops.loc[row["shop_id"], "etiqueta"],
            "item_label": item_label}


def add_pair() -> None:
    """Agrega un par típico al final de la matriz (callback)."""
    n = st.session_state[PAIRS_KEY]
    if n < MAX_PAIRS:
        drop_pair(matrix_prefix(n))
        init_pair(matrix_prefix(n))
        st.session_state[PAIRS_KEY] = n + 1


def remove_pair() -> None:
    """Quita el último par de la matriz (callback)."""
    n = st.session_state[PAIRS_KEY]
    if n > MIN_PAIRS:
        drop_pair(matrix_prefix(n - 1))
        st.session_state[PAIRS_KEY] = n - 1


def fix_pairs(prefixes: list[str]) -> None:
    """Corrige las combinaciones imposibles de varios pares (callback).

    Args:
        prefixes: Prefijos de los pares.
    """
    for prefix in prefixes:
        apply_fixes(prefix)


# ----------------------------------------------------------------- vista
st.title("Predicción", anchor=False)
st.caption("Estimación con el API para una o varias combinaciones "
           "tienda-producto")
st.info(
    f"**Mes a predecir: {PREDICTION_MONTH_LABEL} (mes 34)**, fijo: es el "
    "mes de la competencia y el único que cubre el feature store. Al elegir "
    "tienda y producto, las variables del historial (ventas del par, "
    "medias, meses desde la última venta y antigüedad) se calculan "
    "automáticamente; puedes ajustarlas para simular escenarios y volver "
    "a los valores reales con **Restablecer desde el historial**. Sin "
    "producto, el formulario usa una combinación típica del "
    "entrenamiento.", icon=":material/info:")

status = cached_health(SALES_API_URL)
if not status.available:
    st.warning(
        f"{status.message} en {SALES_API_URL}. Para predecir, levántalo "
        f"desde la carpeta predict_future_sales_api con "
        f"`{API_START_COMMAND}`. Puedes llenar el formulario igual.",
        icon=":material/cloud_off:")

single_tab, matrix_tab = st.tabs(["Una combinación",
                                  "Varias combinaciones"])

# ------------------------------------------------------- una combinación
with single_tab:
    row, issues = render_single_form(SINGLE_PREFIX)
    if issues:
        render_issues(issues)
        st.button("Corregir automáticamente", icon=":material/auto_fix:",
                  key="p1_corregir", on_click=apply_fixes,
                  args=(SINGLE_PREFIX,))
    if st.button("Predecir", type="primary", icon=":material/query_stats:",
                 disabled=bool(issues), key="p1_predecir"):
        try:
            with st.spinner("Consultando el API..."):
                result = predict_one(row)
        except ApiError as error:
            show_api_error(error)
        else:
            show_one_result(result, pair_labels(SINGLE_PREFIX, row))

# --------------------------------------------------- varias combinaciones
with matrix_tab:
    st.session_state.setdefault(PAIRS_KEY, DEFAULT_PAIRS)
    n_pairs = st.session_state[PAIRS_KEY]
    with st.container(horizontal=True, vertical_alignment="center"):
        st.button("+", key="pm_agregar", on_click=add_pair,
                  disabled=n_pairs >= MAX_PAIRS,
                  help="Agrega un par típico al final")
        st.button("−", key="pm_quitar", on_click=remove_pair,
                  disabled=n_pairs <= MIN_PAIRS,
                  help="Quita el último par")
        st.caption(f"{n_pairs} de {MAX_PAIRS} pares. Cada columna es un "
                   "par; las casillas NA marcan un valor No disponible.")

    rows, matrix_issues = render_matrix(n_pairs)
    if matrix_issues:
        for index, found in matrix_issues.items():
            render_issues(found, prefix_label=f"Par {index + 1}: ")
        st.button("Corregir automáticamente", icon=":material/auto_fix:",
                  key="pm_corregir", on_click=fix_pairs,
                  args=([matrix_prefix(i) for i in matrix_issues],))
    label = f"Predecir {n_pairs} par{'es' if n_pairs > 1 else ''}"
    if st.button(label, type="primary", icon=":material/query_stats:",
                 disabled=bool(matrix_issues), key="pm_predecir"):
        try:
            with st.spinner("Consultando el API..."):
                results = predict_many(rows)
        except ApiError as error:
            show_api_error(error)
        else:
            show_many_results(results, [
                pair_labels(matrix_prefix(i), row)
                for i, row in enumerate(rows)])
