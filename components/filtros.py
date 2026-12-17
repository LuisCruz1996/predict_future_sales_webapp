"""Fila de filtros del dashboard."""

import pandas as pd
import streamlit as st

from core.config import FIRST_BLOCK, FIRST_YEAR, LAST_BLOCK
from services.data import Filters, month_label, year_to_blocks

PERIOD_MONTH = "Mes"
PERIOD_YEAR = "Año"
YEARS = list(range(FIRST_YEAR, FIRST_YEAR + LAST_BLOCK // 12 + 1))
BLOCKS = list(range(FIRST_BLOCK, LAST_BLOCK + 1))

DEFAULTS = {
    "f_tiendas": [],
    "f_categorias": [],
    "f_subcategorias": [],
    "f_periodo": PERIOD_MONTH,
    "f_meses": (FIRST_BLOCK, LAST_BLOCK),
    "f_anios": (YEARS[0], YEARS[-1]),
}


def reset_filters() -> None:
    """Restablece todos los filtros a su valor inicial (el total).

    Borra el estado de cada widget para que vuelva a su valor por
    defecto en la siguiente ejecución.
    """
    for key in DEFAULTS:
        st.session_state.pop(key, None)


def _prune_subcategories(subcategories: pd.DataFrame) -> None:
    """Quita las subcategorías que ya no pertenecen a las categorías
    elegidas.

    Args:
        subcategories: Catálogo de subcategorías.
    """
    chosen = st.session_state.get("f_categorias") or []
    if not chosen:
        return
    allowed = set(subcategories.loc[
        subcategories["categoria_es"].isin(chosen), "item_category_id"])
    st.session_state["f_subcategorias"] = [
        s for s in st.session_state.get("f_subcategorias", [])
        if s in allowed]


def render_filters(shops: pd.DataFrame, categories: pd.DataFrame,
                   subcategories: pd.DataFrame) -> Filters:
    """Dibuja los filtros en una fila horizontal y devuelve la selección.

    Args:
        shops: Catálogo de tiendas (``ID – nombre`` en ruso).
        categories: Catálogo de categorías principales.
        subcategories: Catálogo de subcategorías.

    Returns:
        Filtros elegidos (selección vacía = todas).
    """
    shop_labels = shops.set_index("shop_id")["etiqueta"].to_dict()
    sub_labels = subcategories.set_index("item_category_id")[
        "etiqueta_es"].to_dict()
    category_options = sorted(categories["nombre_es"])

    columns = st.columns([3.0, 2.2, 2.6, 1.8, 3.4],
                         vertical_alignment="bottom")
    with columns[0]:
        chosen_shops = st.multiselect(
            "Tienda", list(shop_labels), default=DEFAULTS["f_tiendas"],
            key="f_tiendas",
            format_func=lambda s: shop_labels[s], placeholder="Todas")
    with columns[1]:
        chosen_categories = st.multiselect(
            "Categoría", category_options,
            default=DEFAULTS["f_categorias"], key="f_categorias",
            placeholder="Todas", on_change=_prune_subcategories,
            args=(subcategories,))
    with columns[2]:
        visible = subcategories
        if chosen_categories:
            visible = subcategories[
                subcategories["categoria_es"].isin(chosen_categories)]
        chosen_subcategories = st.multiselect(
            "Subcategoría", visible["item_category_id"].tolist(),
            default=DEFAULTS["f_subcategorias"], key="f_subcategorias",
            format_func=lambda s: sub_labels[s],
            placeholder="Todas")
    with columns[3]:
        period = st.segmented_control(
            "Periodo por", [PERIOD_MONTH, PERIOD_YEAR],
            default=DEFAULTS["f_periodo"], key="f_periodo", required=True)
    with columns[4]:
        if period == PERIOD_YEAR:
            first, last = st.select_slider(
                "Rango de años", YEARS, value=DEFAULTS["f_anios"],
                key="f_anios")
            start, end = year_to_blocks(first, last)
        else:
            start, end = st.select_slider(
                "Rango de meses", BLOCKS, value=DEFAULTS["f_meses"],
                key="f_meses", format_func=month_label)

    return Filters(shops=tuple(sorted(chosen_shops)),
                   categories=tuple(sorted(chosen_categories)),
                   subcategories=tuple(sorted(chosen_subcategories)),
                   start_block=start, end_block=end)


def describe_filters(filters: Filters, shops: pd.DataFrame) -> str:
    """Resumen en una línea de los filtros activos.

    Args:
        filters: Filtros elegidos.
        shops: Catálogo de tiendas.

    Returns:
        Texto para mostrar bajo los filtros.
    """
    period = (f"{month_label(filters.start_block)} a "
              f"{month_label(filters.end_block)}")
    if not filters.is_active:
        return f"Sin filtros: total de todas las tiendas, {period}."
    parts = []
    if filters.shops:
        labels = shops.set_index("shop_id")["etiqueta_ciudad"]
        names = [labels[s] for s in filters.shops[:3]]
        extra = len(filters.shops) - len(names)
        parts.append("Tiendas " + ", ".join(names)
                     + (f" y {extra} más" if extra else ""))
    if filters.categories:
        parts.append(", ".join(filters.categories))
    if filters.subcategories:
        parts.append(f"{len(filters.subcategories)} subcategoría(s)")
    parts.append(period)
    return "Filtros activos: " + " · ".join(parts) + "."
