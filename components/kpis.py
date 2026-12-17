"""Fila de KPIs del dashboard."""

import pandas as pd
import streamlit as st

from services.data import Summary, kpi_deltas, truncate

VALUE_MAX = 18

DELTA_TEXT = "vs. total"
DELTA_HELP = ("Variación porcentual contra el mismo KPI sin filtros: "
              "(valor con filtros − valor total) / valor total.")


def _number(value: float) -> str:
    return f"{value:,.0f}"


def _money(value: float) -> str:
    if abs(value) >= 1e6:
        return f"{value / 1e6:,.1f} M"
    return f"{value:,.0f}"


def _delta(value: float | None) -> str | int | None:
    """Delta para ``st.metric``: texto con signo, 0 gris o ``None``."""
    if value is None:
        return None
    if round(value, 1) == 0:
        return 0
    return f"{value:+.1f} %"


def render_kpis(current: Summary, total: Summary, active: bool,
                shops: pd.DataFrame, products: pd.DataFrame) -> None:
    """Dibuja los KPIs en una fila.

    Con filtros activos, cada KPI muestra su variación porcentual contra
    el total sin filtros (en gris: es una comparación, no un buen o mal
    resultado).

    Args:
        current: KPIs con los filtros activos.
        total: KPIs sin filtros.
        active: Si hay filtros activos.
        shops: Catálogo de tiendas.
        products: Catálogo de productos.
    """
    deltas = kpi_deltas(current, total) if active else {}
    shop_names = shops.set_index("shop_id")
    product_names = products.set_index("item_id")["item_name"]

    shop_value, shop_help = "—", "Sin ventas con estos filtros."
    if current.top_shop_id is not None:
        info = shop_names.loc[current.top_shop_id]
        shop_value = truncate(info["etiqueta"], VALUE_MAX)
        shop_help = (f"{info['etiqueta']} ({info['ciudad']}): "
                     f"{_number(current.top_shop_units)} unidades.")
    item_value, item_help = "—", "Sin ventas con estos filtros."
    if current.top_item_id is not None:
        item_label = (f"{current.top_item_id} – "
                      f"{product_names.get(current.top_item_id, '')}")
        item_value = truncate(item_label, VALUE_MAX)
        item_help = (f"{item_label}: {_number(current.top_item_units)} "
                     "unidades.")

    metrics = [
        ("Unidades vendidas", _number(current.unidades), "unidades",
         "Unidades netas de devoluciones. " + DELTA_HELP,
         ":material/inventory_2:"),
        ("Ingresos (RUB)", _money(current.ingresos), "ingresos",
         "Suma de precio × unidades, en rublos. " + DELTA_HELP,
         ":material/payments:"),
        ("Promedio mensual", _number(current.promedio_mensual),
         "promedio_mensual",
         "Unidades del periodo entre el número de meses. " + DELTA_HELP,
         ":material/calendar_month:"),
        ("Tienda líder", shop_value, "top_tienda",
         shop_help + " La variación compara sus unidades con las de la "
         "tienda líder sin filtros.", ":material/storefront:"),
        ("Producto líder", item_value, "top_producto",
         item_help + " La variación compara sus unidades con las del "
         "producto líder sin filtros.", ":material/star:"),
    ]
    columns = st.columns(len(metrics))
    for column, (label, value, key, help_text, icon) in zip(
            columns, metrics, strict=True):
        delta = _delta(deltas.get(key))
        with column:
            st.metric(label, value, delta=delta, delta_color="off",
                      delta_description=DELTA_TEXT if active else None,
                      help=help_text, icon=icon, border=True,
                      height="stretch")
