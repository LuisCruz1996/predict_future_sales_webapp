"""Pruebas de services/data.py: filtros, agregaciones y KPIs."""

import pandas as pd
import pytest

from services import data as D


@pytest.fixture
def sales() -> pd.DataFrame:
    """Ventas mensuales sintéticas: 2 tiendas, 2 categorías, 3 meses."""
    rows = [
        # mes, tienda, subcategoría, categoría, unidades, ingresos, trans.
        (0, 2, 19, "Videojuegos", 10, 1000.0, 8),
        (0, 31, 40, "Cine", 30, 900.0, 20),
        (11, 31, 19, "Videojuegos", 50, 5000.0, 40),
        (11, 2, 40, "Cine", 5, 150.0, 5),
        (12, 31, 40, "Cine", 20, 600.0, 15),
    ]
    frame = pd.DataFrame(rows, columns=[
        "date_block_num", "shop_id", "item_category_id", "categoria",
        "unidades", "ingresos", "transacciones"])
    frame["fecha"] = pd.to_datetime({
        "year": 2013 + frame["date_block_num"] // 12,
        "month": frame["date_block_num"] % 12 + 1, "day": 1})
    return frame


@pytest.fixture
def shops() -> pd.DataFrame:
    """Catálogo mínimo de tiendas."""
    return pd.DataFrame({
        "shop_id": [2, 31],
        "nombre_tienda": ["Адыгея ТЦ \"Мега\"", "Москва ТЦ \"Семеновский\""],
        "ciudad": ["Adygeya", "Moskva"],
        "etiqueta": ["2 – Адыгея ТЦ \"Мега\"",
                     "31 – Москва ТЦ \"Семеновский\""],
        "etiqueta_ciudad": ["2 – Adygeya", "31 – Moskva"],
    })


@pytest.fixture
def product_sales() -> pd.DataFrame:
    """Ventas por mes, tienda y producto sintéticas."""
    return pd.DataFrame({
        "date_block_num": [0, 0, 11, 11],
        "shop_id": [2, 31, 31, 2],
        "item_id": [100, 200, 100, 300],
        "item_category_id": [19, 40, 19, 40],
        "categoria": ["Videojuegos", "Cine", "Videojuegos", "Cine"],
        "unidades": [10, 30, 50, 5],
        "ingresos": [1000.0, 900.0, 5000.0, 150.0],
    })


@pytest.fixture
def products() -> pd.DataFrame:
    """Catálogo mínimo de productos."""
    return pd.DataFrame({
        "item_id": [100, 200, 300],
        "item_name": ["Juego " + "x" * 80, "Película", "Serie"],
        "categoria": ["Videojuegos", "Cine", "Cine"],
    })


# ----------------------------------------------------------------- filtros
def test_filtros_vacios_no_estan_activos() -> None:
    assert not D.Filters().is_active
    assert D.Filters().n_months == 34
    assert D.Filters(shops=(31,)).is_active


def test_apply_filters_por_tienda_categoria_y_meses(
        sales: pd.DataFrame) -> None:
    filters = D.Filters(shops=(31,), categories=("Cine",), start_block=0,
                        end_block=11)
    result = D.apply_filters(sales, filters)
    assert result["unidades"].tolist() == [30]


def test_apply_filters_por_subcategoria(sales: pd.DataFrame) -> None:
    result = D.apply_filters(sales, D.Filters(subcategories=(19,)))
    assert set(result["item_category_id"]) == {19}
    assert result["unidades"].sum() == 60


def test_apply_filters_sin_filtros_devuelve_todo(
        sales: pd.DataFrame) -> None:
    assert len(D.apply_filters(sales, D.Filters())) == len(sales)


def test_year_to_blocks_limita_a_octubre_2015() -> None:
    assert D.year_to_blocks(2013, 2013) == (0, 11)
    assert D.year_to_blocks(2014, 2015) == (12, 33)


def test_month_label() -> None:
    assert D.month_label(0) == "ene 2013"
    assert D.month_label(33) == "oct 2015"


# ------------------------------------------------------------ agregaciones
def test_monthly_totals_rellena_meses_sin_ventas(
        sales: pd.DataFrame) -> None:
    filters = D.Filters(start_block=0, end_block=12)
    totals = D.monthly_totals(D.apply_filters(sales, filters), filters)
    assert len(totals) == 13
    assert totals.loc[totals["date_block_num"] == 5, "unidades"].item() == 0
    assert totals.loc[totals["date_block_num"] == 11,
                      "unidades"].item() == 55
    assert totals.loc[totals["date_block_num"] == 11, "es_diciembre"].item()
    assert totals["fecha"].iloc[12] == pd.Timestamp("2014-01-01")


def test_sales_by_shop_ordenado_con_etiqueta_ciudad(
        sales: pd.DataFrame, shops: pd.DataFrame) -> None:
    by_shop = D.sales_by_shop(sales, shops)
    assert by_shop["shop_id"].tolist() == [31, 2]
    assert by_shop["unidades"].tolist() == [100, 15]
    assert by_shop["etiqueta_ciudad"].iloc[0] == "31 – Moskva"


def test_sales_by_category(sales: pd.DataFrame) -> None:
    by_category = D.sales_by_category(sales)
    assert by_category["categoria"].tolist() == ["Videojuegos", "Cine"]
    assert by_category["ingresos"].tolist() == [6000.0, 1650.0]


def test_top_products_con_etiqueta_recortada(
        product_sales: pd.DataFrame, products: pd.DataFrame) -> None:
    top = D.top_products(product_sales, products, n=2)
    assert top["item_id"].tolist() == [100, 200]
    assert top["unidades"].tolist() == [60, 30]
    assert top["etiqueta"].iloc[0].startswith("100 – Juego")
    assert len(top["etiqueta"].iloc[0]) <= len("100 – ") + 48


def test_heatmap_por_tienda_y_por_categoria(
        sales: pd.DataFrame, shops: pd.DataFrame) -> None:
    filters = D.Filters(start_block=0, end_block=12)
    by_shop = D.heatmap_matrix(sales, "tienda", shops, filters)
    assert list(by_shop.index) == ["31 – Moskva", "2 – Adygeya"]
    assert by_shop.shape == (2, 13)
    assert by_shop.loc["31 – Moskva", "dic 2013"] == 50
    assert by_shop.loc["2 – Adygeya", "ene 2014"] == 0
    by_category = D.heatmap_matrix(sales, "categoria", shops, filters)
    assert list(by_category.index) == ["Videojuegos", "Cine"]


def test_seasonality_promedia_por_mes_del_anio(
        sales: pd.DataFrame) -> None:
    filters = D.Filters(start_block=0, end_block=12)
    season = D.seasonality(D.monthly_totals(sales, filters))
    enero = season[season["mes"] == 1].iloc[0]
    assert enero["meses"] == 2
    assert enero["unidades"] == (40 + 20) / 2
    assert season.loc[season["mes"] == 12, "es_diciembre"].item()
    assert enero["nombre_mes"] == "Enero"


# -------------------------------------------------------------------- KPIs
def test_summarize_y_variacion_contra_total(sales: pd.DataFrame) -> None:
    total = D.summarize(sales, 34, (100, 60.0))
    assert total.unidades == 115
    assert total.ingresos == 7650.0
    assert total.promedio_mensual == pytest.approx(115 / 34)
    assert (total.top_shop_id, total.top_shop_units) == (31, 100)

    filters = D.Filters(shops=(2,))
    current = D.summarize(D.apply_filters(sales, filters),
                          filters.n_months, (100, 10.0))
    deltas = D.kpi_deltas(current, total)
    assert deltas["unidades"] == pytest.approx((15 - 115) / 115 * 100)
    assert deltas["top_tienda"] == pytest.approx((15 - 100) / 100 * 100)
    assert deltas["top_producto"] == pytest.approx(-100 * 50 / 60)


def test_summarize_sin_ventas(sales: pd.DataFrame) -> None:
    empty = D.summarize(sales.iloc[0:0], 3, (None, 0.0))
    assert empty.unidades == 0
    assert empty.top_shop_id is None


def test_pct_change_con_referencia_cero() -> None:
    assert D.pct_change(5, 0) is None
    assert D.pct_change(50, 200) == -75


def test_filtered_table_columnas_en_espanol(
        sales: pd.DataFrame, shops: pd.DataFrame) -> None:
    subcategories = pd.DataFrame({
        "item_category_id": [19, 40],
        "etiqueta_es": ["19 – Videojuegos - PS3", "40 – Cine - DVD"]})
    table = D.filtered_table(sales, shops, subcategories)
    assert list(table.columns) == [
        "Mes", "Tienda", "Ciudad", "Categoría", "Subcategoría",
        "Unidades vendidas", "Ingresos (RUB)", "Transacciones"]
    assert table["Mes"].iloc[0] == "2013-01"
    assert table["Tienda"].iloc[0].startswith("2 – ")


# ------------------------------------------------------- datos reales
def test_datos_reales_cuadran_entre_archivos() -> None:
    monthly = D.load_monthly_sales()
    product_sales = D.load_product_sales()
    assert monthly["unidades"].sum() == product_sales["unidades"].sum()
    assert monthly["date_block_num"].between(0, 33).all()
    assert monthly["categoria"].notna().all()
    assert len(D.load_shops()) == 57


def test_product_summary_con_filtros_reales() -> None:
    filters = D.Filters(shops=(31,), categories=("Videojuegos",))
    top, item_id, units = D.product_summary(filters, 5)
    assert len(top) == 5
    assert item_id == top["item_id"].iloc[0]
    assert set(top["categoria"]) == {"Videojuegos"}
    assert units >= top["unidades"].iloc[-1]
