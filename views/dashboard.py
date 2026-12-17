"""Vista Dashboard: analítica de las ventas históricas.

Funciona sin el API: solo usa los archivos agregados de ``data/``.
"""

import streamlit as st

from components.filtros import describe_filters, render_filters, reset_filters
from components.graficas import (
    active_palette,
    category_chart,
    evolution_chart,
    heatmap_chart,
    product_chart,
    seasonality_chart,
    shop_chart,
    show_chart,
)
from components.kpis import render_kpis
from core.config import FINDINGS, TOP_PRODUCTS
from services.data import (
    Filters,
    apply_filters,
    filtered_table,
    heatmap_matrix,
    load_categories,
    load_monthly_sales,
    load_products,
    load_shops,
    load_subcategories,
    monthly_totals,
    product_summary,
    sales_by_category,
    sales_by_shop,
    seasonality,
    summarize,
)

HEATMAP_SHOP = "Tienda"
HEATMAP_CATEGORY = "Categoría"


def _finding(key: str) -> None:
    """Línea breve con el hallazgo del EDA que respalda la gráfica."""
    st.caption(f":material/lightbulb: **Hallazgo del EDA:** {FINDINGS[key]}")


with st.spinner("Cargando datos..."):
    shops = load_shops()
    categories = load_categories()
    subcategories = load_subcategories()
    products = load_products()
    sales = load_monthly_sales()

with st.container(horizontal=True, vertical_alignment="bottom"):
    st.title("Dashboard de ventas", anchor=False, width="stretch")
    st.button("Restablecer filtros", icon=":material/restart_alt:",
              on_click=reset_filters, type="tertiary")
st.caption("Ventas históricas de enero de 2013 a octubre de 2015. Los "
           "nombres de tiendas y productos están en ruso junto a su ID.")

filters = render_filters(shops, categories, subcategories)
st.caption(describe_filters(filters, shops))

filtered = apply_filters(sales, filters)
total_filters = Filters()
_, total_item, total_item_units = product_summary(total_filters, 1)
total = summarize(sales, total_filters.n_months,
                  (total_item, total_item_units))
top, top_item, top_item_units = product_summary(filters, TOP_PRODUCTS)
current = summarize(filtered, filters.n_months, (top_item, top_item_units))
render_kpis(current, total, filters.is_active, shops, products)

if filtered.empty or current.unidades == 0:
    st.info("No hay ventas con estos filtros. Prueba con otra combinación "
            "o restablece los filtros.", icon=":material/filter_alt_off:")
    st.stop()

palette = active_palette()
totals = monthly_totals(filtered, filters)

st.subheader("1. Evolución mensual de unidades e ingresos", anchor=False)
show_chart(evolution_chart(totals, palette), "g_evolucion",
           "Unidades e ingresos por mes, con los diciembres resaltados.")
_finding("evolucion")

st.subheader("2. Ventas por tienda", anchor=False)
by_shop = sales_by_shop(filtered, shops)
show_chart(shop_chart(by_shop, palette), "g_tiendas",
           f"Unidades por tienda; lidera {by_shop.loc[0, 'etiqueta_ciudad']}.")
_finding("tiendas")

st.subheader("3. Ventas por categoría y productos más vendidos",
             anchor=False)
by_category = sales_by_category(filtered)
show_chart(category_chart(by_category, palette), "g_categorias",
           "Unidades e ingresos por categoría; lidera "
           f"{by_category.loc[0, 'categoria']}.")
_finding("categorias")
st.markdown(f"**Top {len(top)} productos por unidades vendidas**")
show_chart(product_chart(top, palette), "g_productos",
           f"Productos más vendidos; lidera {top.loc[0, 'etiqueta']}.")
_finding("productos")

st.subheader("4. Unidades por mes y tienda o categoría", anchor=False)
heat_by = st.segmented_control(
    "Filas del heatmap", [HEATMAP_SHOP, HEATMAP_CATEGORY],
    default=HEATMAP_SHOP, required=True, key="heatmap_por")
matrix = heatmap_matrix(filtered,
                        "tienda" if heat_by == HEATMAP_SHOP else "categoria",
                        shops, filters)
show_chart(heatmap_chart(matrix, heat_by), "g_heatmap",
           f"Mapa de calor de unidades por {heat_by.lower()} y mes.")
_finding("heatmap")

st.subheader("5. Estacionalidad: promedio por mes del año", anchor=False)
show_chart(seasonality_chart(seasonality(totals), palette),
           "g_estacionalidad",
           "Promedio de unidades e ingresos por mes del año; diciembre "
           "resaltado.")
_finding("estacionalidad")

with st.expander("Datos filtrados", icon=":material/table_view:"):
    table = filtered_table(filtered, shops, subcategories)
    st.caption(f"{len(table):,} filas: una por mes, tienda y subcategoría.")
    st.dataframe(table, hide_index=True, width="stretch",
                 alt="Tabla de ventas filtradas por mes, tienda y "
                     "subcategoría.")
    st.download_button(
        "Descargar CSV", table.to_csv(index=False).encode("utf-8-sig"),
        file_name="ventas_filtradas.csv", mime="text/csv",
        icon=":material/download:")
