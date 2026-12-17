"""Gráficas de Plotly del dashboard, adaptadas al tema activo.

Cómo se adaptan al tema claro u oscuro:

- Fondo, texto, rejilla y tipografía: ``st.plotly_chart`` usa
  ``theme="streamlit"``, que aplica los colores del tema activo en el
  navegador (también justo después de cambiar de tema en Settings).
- Paleta: los colores de las series salen de ``st.context.theme.type``
  (:data:`core.config.PALETTES`), y el heatmap usa la rampa secuencial
  de cada modo definida en ``.streamlit/config.toml``.
"""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from core.config import CHART_HEIGHT, PALETTES, Palette
from services.data import month_label

PLOTLY_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d"],
}
MILLION = 1e6
ROW_HEIGHT = 22


def active_palette() -> Palette:
    """Paleta del tema activo (claro si aún no se conoce).

    Returns:
        Colores de las gráficas para el modo activo.
    """
    theme_type = st.context.theme.type
    return PALETTES.get(theme_type or "light", PALETTES["light"])


def show_chart(fig: go.Figure, key: str, alt: str) -> None:
    """Muestra una figura a todo el ancho con el tema de Streamlit.

    Args:
        fig: Figura de Plotly.
        key: Clave única del elemento.
        alt: Descripción accesible con la conclusión de la gráfica.
    """
    st.plotly_chart(fig, theme="streamlit", key=key, alt=alt,
                    config=PLOTLY_CONFIG)


def _layout(fig: go.Figure, height: int, legend: bool = False) -> None:
    fig.update_layout(
        height=height, showlegend=legend, bargap=0.25,
        margin={"l": 8, "r": 8, "t": 48, "b": 8},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.06,
                "x": 0, "title": None},
        hoverlabel={"namelength": -1},
    )


def evolution_chart(totals: pd.DataFrame, palette: Palette) -> go.Figure:
    """Evolución mensual de unidades e ingresos en dos paneles.

    Los diciembres se resaltan con marcadores del color de acento.

    Args:
        totals: Totales mensuales (``services.data.monthly_totals``).
        palette: Colores del tema activo.

    Returns:
        Figura con un panel por medida (sin doble eje Y).
    """
    labels = totals["date_block_num"].map(month_label)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        vertical_spacing=0.12,
                        subplot_titles=("Unidades vendidas por mes",
                                        "Ingresos por mes"))
    measures = [
        (1, totals["unidades"], "Unidades", "%{y:,.0f} unidades"),
        (2, totals["ingresos"] / MILLION, "Ingresos",
         "%{y:,.1f} M RUB"),
    ]
    december = totals["es_diciembre"].to_numpy()
    for row, values, name, value_fmt in measures:
        fig.add_trace(go.Scatter(
            x=labels, y=values, name=name, mode="lines+markers",
            line={"color": palette.series, "width": 2},
            marker={"size": 5, "color": palette.series},
            hovertemplate=f"%{{x}}<br>{value_fmt}<extra></extra>",
            showlegend=False), row=row, col=1)
        fig.add_trace(go.Scatter(
            x=labels[december], y=values[december], name="Diciembre",
            mode="markers", legendgroup="diciembre", showlegend=row == 1,
            marker={"size": 11, "color": palette.accent, "symbol": "circle"},
            hovertemplate=f"%{{x}} (diciembre)<br>{value_fmt}<extra></extra>"),
            row=row, col=1)
    fig.update_yaxes(title_text="Unidades", row=1, col=1, tickformat=",")
    fig.update_yaxes(title_text="Millones de RUB", row=2, col=1)
    fig.update_xaxes(title_text="Mes", row=2, col=1, tickangle=-45)
    _layout(fig, CHART_HEIGHT + 180, legend=True)
    return fig


def shop_chart(by_shop: pd.DataFrame, palette: Palette) -> go.Figure:
    """Unidades por tienda en barras horizontales ordenadas.

    Args:
        by_shop: Ventas por tienda (``services.data.sales_by_shop``).
        palette: Colores del tema activo.

    Returns:
        Figura con la tienda de más unidades arriba.
    """
    fig = go.Figure(go.Bar(
        x=by_shop["unidades"], y=by_shop["etiqueta_ciudad"], orientation="h",
        marker_color=palette.series,
        customdata=by_shop[["nombre_tienda", "ingresos"]],
        hovertemplate=("%{y} · %{customdata[0]}<br>%{x:,.0f} unidades"
                       "<br>%{customdata[1]:,.0f} RUB<extra></extra>")))
    fig.update_yaxes(title_text="Tienda (ID – ciudad)", autorange="reversed",
                     type="category")
    fig.update_xaxes(title_text="Unidades vendidas", tickformat=",")
    _layout(fig, max(CHART_HEIGHT, 90 + ROW_HEIGHT * len(by_shop)))
    return fig


def category_chart(by_category: pd.DataFrame,
                   palette: Palette) -> go.Figure:
    """Unidades e ingresos por categoría en dos paneles de barras.

    Args:
        by_category: Ventas por categoría
            (``services.data.sales_by_category``).
        palette: Colores del tema activo.

    Returns:
        Figura con unidades (izquierda) e ingresos (derecha).
    """
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True,
                        horizontal_spacing=0.06,
                        subplot_titles=("Unidades vendidas",
                                        "Ingresos (millones de RUB)"))
    fig.add_trace(go.Bar(
        x=by_category["unidades"], y=by_category["categoria"],
        orientation="h", marker_color=palette.series, name="Unidades",
        hovertemplate="%{y}<br>%{x:,.0f} unidades<extra></extra>"),
        row=1, col=1)
    fig.add_trace(go.Bar(
        x=by_category["ingresos"] / MILLION, y=by_category["categoria"],
        orientation="h", marker_color=palette.series, name="Ingresos",
        hovertemplate="%{y}<br>%{x:,.1f} M RUB<extra></extra>"),
        row=1, col=2)
    fig.update_yaxes(autorange="reversed", type="category")
    fig.update_yaxes(title_text="Categoría", row=1, col=1)
    fig.update_xaxes(title_text="Unidades", tickformat=",", row=1, col=1)
    fig.update_xaxes(title_text="Millones de RUB", row=1, col=2)
    _layout(fig, max(CHART_HEIGHT - 60, 110 + 30 * len(by_category)))
    return fig


def product_chart(top: pd.DataFrame, palette: Palette) -> go.Figure:
    """Productos más vendidos en barras horizontales (``ID – nombre``).

    Args:
        top: Top de productos (``services.data.top_products``).
        palette: Colores del tema activo.

    Returns:
        Figura con el producto de más unidades arriba.
    """
    fig = go.Figure(go.Bar(
        x=top["unidades"], y=top["etiqueta"], orientation="h",
        marker_color=palette.series,
        customdata=top[["item_name", "categoria", "ingresos"]],
        hovertemplate=("%{customdata[0]}<br>%{customdata[1]}"
                       "<br>%{x:,.0f} unidades<br>%{customdata[2]:,.0f} RUB"
                       "<extra></extra>")))
    fig.update_yaxes(title_text="Producto (ID – nombre)",
                     autorange="reversed", type="category")
    fig.update_xaxes(title_text="Unidades vendidas", tickformat=",")
    _layout(fig, max(CHART_HEIGHT - 40, 90 + 34 * len(top)))
    return fig


def heatmap_chart(matrix: pd.DataFrame, row_title: str) -> go.Figure:
    """Heatmap de unidades por fila (tienda o categoría) y mes.

    Sin escala de color explícita: usa la rampa secuencial de un solo
    tono del tema activo (``chartSequentialColors``).

    Args:
        matrix: Salida de ``services.data.heatmap_matrix``.
        row_title: Nombre de las filas (``Tienda`` o ``Categoría``).

    Returns:
        Figura del heatmap.
    """
    fig = go.Figure(go.Heatmap(
        z=matrix.to_numpy(), x=list(matrix.columns), y=list(matrix.index),
        xgap=1, ygap=1, colorbar={"title": {"text": "Unidades"}},
        hovertemplate=(f"{row_title}: %{{y}}<br>Mes: %{{x}}"
                       "<br>%{z:,.0f} unidades<extra></extra>")))
    fig.update_yaxes(title_text=row_title, autorange="reversed",
                     type="category")
    fig.update_xaxes(title_text="Mes", tickangle=-45, type="category")
    _layout(fig, max(CHART_HEIGHT, 150 + 18 * len(matrix)))
    return fig


def seasonality_chart(season: pd.DataFrame, palette: Palette) -> go.Figure:
    """Promedio por mes del año en dos paneles (unidades e ingresos).

    Args:
        season: Salida de ``services.data.seasonality``.
        palette: Colores del tema activo.

    Returns:
        Figura con diciembre en el color de acento.
    """
    colors = [palette.accent if december else palette.series
              for december in season["es_diciembre"]]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        vertical_spacing=0.12,
                        subplot_titles=("Unidades promedio por mes del año",
                                        "Ingresos promedio por mes del año"))
    fig.add_trace(go.Bar(
        x=season["nombre_mes"], y=season["unidades"], marker_color=colors,
        customdata=season["meses"], name="Unidades",
        hovertemplate=("%{x}<br>%{y:,.0f} unidades promedio"
                       "<br>Promedio de %{customdata} mes(es)"
                       "<extra></extra>")), row=1, col=1)
    fig.add_trace(go.Bar(
        x=season["nombre_mes"], y=season["ingresos"] / MILLION,
        marker_color=colors, customdata=season["meses"], name="Ingresos",
        hovertemplate=("%{x}<br>%{y:,.1f} M RUB promedio"
                       "<br>Promedio de %{customdata} mes(es)"
                       "<extra></extra>")), row=2, col=1)
    fig.update_yaxes(title_text="Unidades", tickformat=",", row=1, col=1)
    fig.update_yaxes(title_text="Millones de RUB", row=2, col=1)
    fig.update_xaxes(title_text="Mes del año", type="category", row=2,
                     col=1)
    _layout(fig, CHART_HEIGHT + 160)
    return fig


def pair_history_chart(history: pd.DataFrame, prediction: float,
                       prediction_label: str, palette: Palette) -> go.Figure:
    """Ventas recientes del par y la predicción del mes siguiente.

    Args:
        history: Salida de ``services.data.pair_history``.
        prediction: Unidades estimadas.
        prediction_label: Mes de la predicción (``nov 2015``).
        palette: Colores del tema activo.

    Returns:
        Barras de los meses reales y la predicción en color de acento.
    """
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=history["mes"], y=history["unidades"], name="Ventas reales",
        marker_color=palette.series,
        hovertemplate="%{x}<br>%{y:,.0f} unidades<extra></extra>"))
    fig.add_trace(go.Bar(
        x=[prediction_label], y=[prediction], name="Predicción",
        marker_color=palette.accent,
        hovertemplate="%{x} (predicción)<br>%{y:,.2f} unidades"
                      "<extra></extra>"))
    fig.update_xaxes(title_text="Mes", type="category", tickangle=-45)
    fig.update_yaxes(title_text="Unidades", rangemode="tozero")
    _layout(fig, 300, legend=True)
    return fig
