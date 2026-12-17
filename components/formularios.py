"""Formularios de la vista Predicción.

Cada par tienda-producto guarda sus valores en ``st.session_state`` con
un prefijo (``p1_`` en el formulario de un par, ``pm0_``, ``pm1_``... en
la matriz de varios pares). Las variables del historial se calculan al
elegir tienda y producto (``services.features``) y el usuario puede
ajustarlas; "Restablecer desde el historial" las vuelve a calcular.

Los valores faltantes se manejan con el código ``"NA"`` (casilla "No
disponible") y el cliente del API los envía como ``null``.
"""

from collections.abc import Mapping
from typing import Any

import pandas as pd
import streamlit as st

from core.config import (
    FEATURE_SECTIONS,
    FEATURE_SPECS,
    HISTORY_FEATURES,
    INTEGER_FEATURES,
    NA_CODE,
    PREDICTION_BLOCK,
    PREDICTION_MONTH_LABEL,
)
from services.data import (
    load_shops,
    load_subcategories,
    product_labels,
    product_options,
)
from services.features import (
    Issue,
    check_coherence,
    control_ranges,
    fix_coherence,
    is_missing,
    load_typical_values,
    pair_features,
    typical_row,
)

ALL_CATEGORIES = "Todas"
PAIR_SECTION = "Tienda y producto"
MONTH_SECTION = "Mes a predecir"
CONTINUOUS_STEPS = {"item_price_mean": 0.01}
CONTINUOUS_STEP = 0.001
NA_LABEL = "No disponible"
SHOW_CLOSED_HELP = ("Por defecto solo se ofrecen las tiendas con ventas en "
                    "octubre de 2015.")


# ------------------------------------------------------------- claves
def key(prefix: str, name: str) -> str:
    """Clave de ``st.session_state`` de una variable de un par."""
    return f"{prefix}{name}"


def na_key(prefix: str, name: str) -> str:
    """Clave de la casilla "No disponible" de una variable."""
    return f"{prefix}{name}__na"


def _is_count(name: str) -> bool:
    return FEATURE_SPECS[name].kind == "conteo"


def _widget_value(name: str, value: Any) -> int | float:
    """Valor de una variable con el tipo de su control."""
    if _is_count(name):
        return round(float(value))
    return float(value)


# -------------------------------------------------------------- estado
def put_values(prefix: str, values: Mapping[str, Any]) -> None:
    """Escribe valores de las variables en el estado de los controles.

    Se usa antes de dibujar los controles o dentro de un callback. Un
    valor faltante marca "No disponible" y conserva el número anterior
    del control (o la mediana típica).

    Args:
        prefix: Prefijo del par.
        values: Columna → valor (``"NA"`` si falta).
    """
    typical = typical_row(load_typical_values())
    ranges = control_ranges()
    for name in HISTORY_FEATURES:
        if name not in values:
            continue
        value = values[name]
        nullable = FEATURE_SPECS[name].nullable
        if is_missing(value):
            if nullable:
                st.session_state[na_key(prefix, name)] = True
            st.session_state.setdefault(key(prefix, name),
                                        _widget_value(name, typical[name]))
            continue
        low, high = ranges[name]
        st.session_state[key(prefix, name)] = _widget_value(
            name, min(max(float(value), low), high))
        if nullable:
            st.session_state[na_key(prefix, name)] = False


def init_pair(prefix: str) -> None:
    """Crea el estado de un par con la combinación típica, si no existe.

    La combinación típica (``valores_tipicos.json``) usa la tienda más
    frecuente, las medianas de las numéricas y la subcategoría más
    frecuente, sin producto elegido.

    Args:
        prefix: Prefijo del par.
    """
    if key(prefix, "tienda") in st.session_state:
        return
    typical = typical_row(load_typical_values())
    st.session_state[key(prefix, "tienda")] = typical["shop_id"]
    st.session_state[key(prefix, "categoria")] = ALL_CATEGORIES
    st.session_state[key(prefix, "producto")] = None
    put_values(prefix, typical)


def drop_pair(prefix: str) -> None:
    """Borra todo el estado de un par.

    Args:
        prefix: Prefijo del par.
    """
    for name in list(st.session_state.keys()):
        if str(name).startswith(prefix):
            del st.session_state[name]


def reset_from_history(prefix: str) -> None:
    """Recalcula las variables del par desde el historial (callback).

    Con producto elegido usa el feature store; sin producto vuelve a la
    combinación típica.

    Args:
        prefix: Prefijo del par.
    """
    shop_id = st.session_state.get(key(prefix, "tienda"))
    item_id = st.session_state.get(key(prefix, "producto"))
    if shop_id is not None and item_id is not None:
        values = pair_features(int(shop_id), int(item_id))
    else:
        values = typical_row(load_typical_values())
    put_values(prefix, values)


def apply_fixes(prefix: str) -> None:
    """Corrige las combinaciones imposibles del par (callback).

    Args:
        prefix: Prefijo del par.
    """
    fixed, _ = fix_coherence(read_row(prefix))
    put_values(prefix, fixed)


def read_row(prefix: str) -> dict[str, Any]:
    """Arma la fila del par con los valores actuales de los controles.

    La categoría (subcategoría) sale del producto elegido y la tienda de
    su lista; el mes es siempre noviembre de 2015.

    Args:
        prefix: Prefijo del par.

    Returns:
        Las 21 columnas del modelo (``"NA"`` en las no disponibles).
    """
    typical = typical_row(load_typical_values())
    row: dict[str, Any] = {}
    for name in HISTORY_FEATURES:
        if FEATURE_SPECS[name].nullable and st.session_state.get(
                na_key(prefix, name), False):
            row[name] = NA_CODE
        else:
            value = st.session_state.get(key(prefix, name), typical[name])
            row[name] = (int(value) if name in INTEGER_FEATURES
                         else float(value))
    row["month"] = PREDICTION_BLOCK % 12 + 1
    row["shop_id"] = int(st.session_state.get(key(prefix, "tienda"),
                                              typical["shop_id"]))
    row["item_category_id"] = derived_subcategory(prefix)
    return row


def derived_subcategory(prefix: str) -> int:
    """Subcategoría del producto elegido (o la típica sin producto).

    Args:
        prefix: Prefijo del par.

    Returns:
        ID de la subcategoría.
    """
    item_id = st.session_state.get(key(prefix, "producto"))
    if item_id is None:
        return typical_row(load_typical_values())["item_category_id"]
    return int(pair_features(
        int(st.session_state[key(prefix, "tienda")]),
        int(item_id))["item_category_id"])


# ------------------------------------------------------ tienda y producto
def shop_info(shop_id: int) -> pd.Series:
    """Datos de una tienda del catálogo.

    Args:
        shop_id: ID de la tienda.

    Returns:
        Fila del catálogo (etiqueta, ciudad, tipo, activa en octubre).
    """
    return load_shops().set_index("shop_id").loc[shop_id]


def shop_choices(current: int | None, show_closed: bool) -> list[int]:
    """Tiendas que se ofrecen en la lista.

    Args:
        current: Tienda elegida (siempre se incluye).
        show_closed: Si se muestran también las cerradas.

    Returns:
        IDs de tienda.
    """
    shops = load_shops()
    if not show_closed:
        shops = shops[shops["activa_oct_2015"]]
    choices = shops["shop_id"].astype(int).tolist()
    if current is not None and current not in choices:
        choices = [current, *choices]
    return choices


def product_choices(category: str, current: int | None) -> list[int]:
    """Productos que se ofrecen según el filtro de categoría.

    Args:
        category: Categoría elegida o ``"Todas"``.
        current: Producto elegido (siempre se incluye).

    Returns:
        IDs de producto.
    """
    choices = product_options(None if category == ALL_CATEGORIES
                              else category)
    if current is not None and current not in choices:
        choices = [current, *choices]
    return choices


def category_choices() -> list[str]:
    """Opciones del filtro de categoría."""
    categories = sorted(load_subcategories()["categoria_es"].unique())
    return [ALL_CATEGORIES, *categories]


def describe_shop(shop_id: int) -> str:
    """Ciudad y tipo derivados de la tienda."""
    info = shop_info(shop_id)
    return f"{info['ciudad']} · {info['tipo_tienda']}"


def describe_subcategory(prefix: str) -> str:
    """Categoría y subcategoría derivadas del producto."""
    subcategories = load_subcategories().set_index("item_category_id")
    subcategory = derived_subcategory(prefix)
    info = subcategories.loc[subcategory]
    text = f"{info['categoria_es']} · {info['etiqueta_es']}"
    if st.session_state.get(key(prefix, "producto")) is None:
        return f"{text} (típica)"
    return text


def closed_shop_warning(prefix: str) -> str | None:
    """Aviso si la tienda elegida no tuvo ventas en octubre de 2015.

    Args:
        prefix: Prefijo del par.

    Returns:
        Texto del aviso o ``None``.
    """
    shop_id = st.session_state.get(key(prefix, "tienda"))
    if shop_id is None or bool(shop_info(shop_id)["activa_oct_2015"]):
        return None
    return (f"La tienda {shop_info(shop_id)['etiqueta']} no tuvo ventas en "
            "octubre de 2015 (cerrada o sin actividad): la predicción para "
            "noviembre puede no ser realista.")


def render_shop_select(prefix: str, show_closed: bool,
                       compact: bool = False) -> None:
    """Lista desplegable con búsqueda de tiendas (``ID – nombre``).

    Args:
        prefix: Prefijo del par.
        show_closed: Si se ofrecen también las tiendas cerradas.
        compact: Etiqueta oculta (celdas de la matriz).
    """
    labels = load_shops().set_index("shop_id")["etiqueta"].to_dict()
    current = st.session_state.get(key(prefix, "tienda"))
    st.selectbox(
        "Tienda", shop_choices(current, show_closed),
        key=key(prefix, "tienda"), format_func=lambda s: labels[s],
        on_change=reset_from_history, args=(prefix,),
        label_visibility="collapsed" if compact else "visible",
        help=None if compact else SHOW_CLOSED_HELP)


def render_category_select(prefix: str, compact: bool = False) -> None:
    """Filtro de categoría de la lista de productos.

    Solo reduce las opciones del producto: la categoría que se envía al
    API siempre sale del producto elegido.

    Args:
        prefix: Prefijo del par.
        compact: Etiqueta oculta (celdas de la matriz).
    """
    st.selectbox(
        "Categoría (filtro de productos)", category_choices(),
        key=key(prefix, "categoria"),
        label_visibility="collapsed" if compact else "visible",
        help=None if compact else (
            "Filtra la lista de productos. La categoría y la subcategoría "
            "del modelo salen del producto elegido."))


def render_product_select(prefix: str, compact: bool = False) -> None:
    """Lista desplegable con búsqueda de productos (``ID – nombre``).

    Args:
        prefix: Prefijo del par.
        compact: Etiqueta oculta (celdas de la matriz).
    """
    labels = product_labels()
    current = st.session_state.get(key(prefix, "producto"))
    category = st.session_state.get(key(prefix, "categoria"),
                                    ALL_CATEGORIES)
    st.selectbox(
        "Producto", product_choices(category, current),
        key=key(prefix, "producto"), format_func=lambda i: labels[i],
        placeholder="Combinación típica (elige un producto)",
        on_change=reset_from_history, args=(prefix,),
        label_visibility="collapsed" if compact else "visible",
        help=None if compact else (
            "Escribe el ID o parte del nombre (en ruso). Al elegirlo, el "
            "historial se calcula automáticamente."))


# ------------------------------------------------------------- variables
def render_variable(prefix: str, name: str, compact: bool = False) -> None:
    """Control de una variable según su tipo.

    - Conteos (ventas del par, meses, antigüedades): campo numérico con
      flechas.
    - Continuas (medias, precio): slider en el rango observado; en la
      matriz (``compact``), campo numérico.
    - Las que admiten null tienen la casilla "No disponible".

    Args:
        prefix: Prefijo del par.
        name: Columna del modelo.
        compact: Versión de celda de la matriz.
    """
    spec = FEATURE_SPECS[name]
    low, high = control_ranges()[name]
    missing = spec.nullable and st.session_state.get(na_key(prefix, name),
                                                     False)
    visibility = "collapsed" if compact else "visible"
    if compact or not spec.nullable:
        container = st.container()
    else:
        control_col, na_col = st.columns([4, 1],
                                         vertical_alignment="bottom")
        container = control_col

    with container:
        if spec.kind == "conteo":
            st.number_input(spec.label, min_value=int(low),
                            max_value=int(high), step=1,
                            key=key(prefix, name), disabled=missing,
                            help=spec.help, label_visibility=visibility)
        elif compact:
            step = CONTINUOUS_STEPS.get(name, CONTINUOUS_STEP)
            st.number_input(spec.label, min_value=low, max_value=high,
                            step=step, format=_format(name),
                            key=key(prefix, name), disabled=missing,
                            help=spec.help, label_visibility=visibility)
        else:
            step = CONTINUOUS_STEPS.get(name, CONTINUOUS_STEP)
            st.slider(spec.label, min_value=low, max_value=high,
                      step=step, format=_format(name),
                      key=key(prefix, name), disabled=missing,
                      help=spec.help)
    if not spec.nullable:
        return
    target = st.container() if compact else na_col
    with target:
        st.checkbox("NA" if compact else NA_LABEL,
                    key=na_key(prefix, name),
                    help="No disponible: se envía como null y el modelo lo "
                         "imputa.")


def _format(name: str) -> str:
    return "%.2f" if name == "item_price_mean" else "%.4f"


def render_month(compact: bool = False) -> None:
    """Mes a predecir (fijo, solo lectura).

    Args:
        compact: Versión de celda de la matriz.
    """
    text = f"{PREDICTION_MONTH_LABEL.capitalize()} (mes {PREDICTION_BLOCK})"
    if compact:
        st.caption(text)
        return
    st.text_input("Mes a predecir", text, disabled=True,
                  help="Fijo: es el mes de la competencia y el único que "
                       "cubre el feature store.")


# ------------------------------------------------------------ coherencia
def render_issues(issues: list[Issue], prefix_label: str = "") -> None:
    """Muestra las combinaciones imposibles de un par.

    Args:
        issues: Problemas de :func:`services.features.check_coherence`.
        prefix_label: Texto antes de cada mensaje (por ejemplo ``Par 2``).
    """
    lines = "\n".join(f"- {prefix_label}{issue.message}" for issue in issues)
    st.warning("Hay combinaciones imposibles; corrígelas para predecir:\n\n"
               + lines, icon=":material/rule:")


# ------------------------------------------------------- un par (e)
def render_single_form(prefix: str = "p1_") -> tuple[dict[str, Any],
                                                      list[Issue]]:
    """Formulario de una combinación tienda-producto en secciones.

    Args:
        prefix: Prefijo del par.

    Returns:
        Fila armada con los valores actuales y sus problemas de
        coherencia.
    """
    init_pair(prefix)
    with st.expander(PAIR_SECTION, expanded=True,
                     icon=":material/storefront:"):
        left, right = st.columns(2)
        with left:
            show_closed = st.checkbox(
                "Mostrar también tiendas cerradas",
                key=key(prefix, "mostrar_cerradas"))
            render_shop_select(prefix, show_closed)
            st.caption("Ciudad y tipo: "
                       + describe_shop(st.session_state[key(prefix,
                                                            "tienda")]))
        with right:
            render_category_select(prefix)
            render_product_select(prefix)
            st.caption("Categoría y subcategoría: "
                       + describe_subcategory(prefix))
        warning = closed_shop_warning(prefix)
        if warning:
            st.warning(warning, icon=":material/store:")
        st.button("Restablecer desde el historial",
                  icon=":material/history:", key=key(prefix, "restablecer"),
                  on_click=reset_from_history, args=(prefix,),
                  help="Vuelve a calcular las variables del historial de "
                       "la tienda y el producto elegidos.")

    for section, specs in FEATURE_SECTIONS.items():
        expanded = section == MONTH_SECTION
        with st.expander(section, expanded=expanded):
            if section == MONTH_SECTION:
                render_month()
                continue
            for spec in specs:
                render_variable(prefix, spec.name)

    row = read_row(prefix)
    return row, check_coherence(row)


# ---------------------------------------------------- varios pares (f)
def matrix_prefix(index: int) -> str:
    """Prefijo de estado del par ``index`` (desde 0) de la matriz."""
    return f"pm{index}_"


def _matrix_row(label: str, n: int, draw, help_text: str | None = None,
                widths: list[float] | None = None) -> None:
    """Fila de la matriz: etiqueta y una celda por par."""
    columns = st.columns(widths or [2.4, *[1.0] * n],
                         vertical_alignment="center")
    with columns[0]:
        st.markdown(f"**{label}**", help=help_text)
    for index in range(n):
        with columns[index + 1]:
            draw(matrix_prefix(index), index)


def render_matrix(n: int) -> tuple[list[dict[str, Any]],
                                   dict[int, list[Issue]]]:
    """Matriz de variables (filas) por pares (columnas).

    Args:
        n: Número de pares.

    Returns:
        Una fila del modelo por par y los problemas de coherencia de cada
        par (por índice).
    """
    for index in range(n):
        init_pair(matrix_prefix(index))
    widths = [2.4, *[1.0] * n]

    header = st.columns(widths)
    header[0].markdown("**Variable**")
    for index in range(n):
        header[index + 1].markdown(f"**Par {index + 1}**")

    with st.expander(PAIR_SECTION, expanded=True,
                     icon=":material/storefront:"):
        show_closed = st.checkbox("Mostrar también tiendas cerradas",
                                  key="pm_mostrar_cerradas",
                                  help=SHOW_CLOSED_HELP)
        _matrix_row("Tienda", n, lambda p, i: render_shop_select(
            p, show_closed, compact=True), widths=widths)
        _matrix_row("Ciudad · tipo", n, lambda p, i: st.caption(
            describe_shop(st.session_state[key(p, "tienda")])),
            widths=widths)
        _matrix_row("Categoría (filtro)", n, lambda p, i: (
            render_category_select(p, compact=True)), widths=widths)
        _matrix_row("Producto", n, lambda p, i: render_product_select(
            p, compact=True), widths=widths)
        _matrix_row("Subcategoría", n, lambda p, i: st.caption(
            describe_subcategory(p)), widths=widths)
        _matrix_row("Historial", n, lambda p, i: st.button(
            "Restablecer", icon=":material/history:",
            key=key(p, "restablecer"), on_click=reset_from_history,
            args=(p,), width="stretch",
            help="Restablecer desde el historial"), widths=widths)
        for index in range(n):
            warning = closed_shop_warning(matrix_prefix(index))
            if warning:
                st.warning(f"Par {index + 1}: {warning}",
                           icon=":material/store:")

    for section, specs in FEATURE_SECTIONS.items():
        with st.expander(section, expanded=section == MONTH_SECTION):
            for spec in specs:
                if spec.kind == "fija":
                    _matrix_row(spec.label, n, lambda p, i: render_month(
                        compact=True), help_text=spec.help, widths=widths)
                    continue
                _matrix_row(spec.label, n, lambda p, i, name=spec.name: (
                    render_variable(p, name, compact=True)),
                    help_text=spec.help, widths=widths)

    rows = [read_row(matrix_prefix(index)) for index in range(n)]
    issues = {index: check_coherence(row)
              for index, row in enumerate(rows)}
    return rows, {i: found for i, found in issues.items() if found}
