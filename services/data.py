"""Carga de datos, filtros y agregaciones del dashboard.

Esta capa no dibuja nada. Las funciones ``load_*`` y las agregaciones de
productos usan ``st.cache_data`` para no leer ni recalcular los archivos en
cada interacción; el resto son funciones puras de pandas que se prueban con
pytest.

Definiciones:

- **Unidades**: suma de ``item_cnt_day`` (ventas netas de devoluciones).
- **Ingresos**: suma de precio × unidades, en rublos (RUB).
- **Transacciones**: número de registros diarios de venta.
"""

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from core.config import (
    CATEGORIES_FILE,
    COLUMN_NAMES,
    DECEMBER,
    FIRST_BLOCK,
    FIRST_YEAR,
    LAST_BLOCK,
    MONTHLY_SALES_FILE,
    MONTHS_ES,
    MONTHS_SHORT_ES,
    PRODUCT_NAME_MAX,
    PRODUCT_SALES_FILE,
    PRODUCTS_FILE,
    SHOPS_FILE,
    SUBCATEGORIES_FILE,
)

SEPARATOR = " – "


# ------------------------------------------------------------- utilidades
def month_label(block: int) -> str:
    """Etiqueta corta de un mes, por ejemplo ``ene 2013``.

    Args:
        block: Índice del mes (0 = enero de 2013).

    Returns:
        Mes abreviado y año.
    """
    return f"{MONTHS_SHORT_ES[block % 12]} {FIRST_YEAR + block // 12}"


def year_to_blocks(first_year: int, last_year: int) -> tuple[int, int]:
    """Convierte un rango de años en un rango de meses del histórico.

    Args:
        first_year: Primer año del rango.
        last_year: Último año del rango (incluido).

    Returns:
        Primer y último índice de mes, limitados a enero 2013-octubre 2015.
    """
    start = max(FIRST_BLOCK, (first_year - FIRST_YEAR) * 12)
    end = min(LAST_BLOCK, (last_year - FIRST_YEAR) * 12 + 11)
    return start, end


def truncate(text: str, size: int = PRODUCT_NAME_MAX) -> str:
    """Recorta un texto largo y agrega puntos suspensivos.

    Args:
        text: Texto original.
        size: Longitud máxima.

    Returns:
        Texto de como máximo ``size`` caracteres.
    """
    text = str(text).strip()
    return text if len(text) <= size else text[:size - 1].rstrip() + "…"


def pct_change(value: float, reference: float) -> float | None:
    """Variación porcentual de ``value`` respecto de ``reference``.

    Args:
        value: Valor con filtros.
        reference: Valor sin filtros.

    Returns:
        ``(value - reference) / reference × 100``, o ``None`` si la
        referencia es 0.
    """
    if not reference:
        return None
    return (value - reference) / reference * 100


# ---------------------------------------------------------------- filtros
@dataclass(frozen=True)
class Filters:
    """Filtros del dashboard. Una selección vacía significa "todas".

    Attributes:
        shops: IDs de tienda.
        categories: Categorías principales (en español).
        subcategories: IDs de subcategoría.
        start_block: Primer mes del rango (índice).
        end_block: Último mes del rango (índice, incluido).
    """

    shops: tuple[int, ...] = ()
    categories: tuple[str, ...] = ()
    subcategories: tuple[int, ...] = ()
    start_block: int = FIRST_BLOCK
    end_block: int = LAST_BLOCK

    @property
    def is_active(self) -> bool:
        """Indica si hay algún filtro distinto del total."""
        return self != Filters()

    @property
    def n_months(self) -> int:
        """Número de meses del rango."""
        return self.end_block - self.start_block + 1


def apply_filters(frame: pd.DataFrame, filters: Filters) -> pd.DataFrame:
    """Filtra ventas por tienda, categoría, subcategoría y meses.

    Args:
        frame: Ventas con date_block_num, shop_id, categoria e
            item_category_id.
        filters: Filtros activos.

    Returns:
        Filas que cumplen todos los filtros.
    """
    mask = frame["date_block_num"].between(filters.start_block,
                                           filters.end_block)
    if filters.shops:
        mask &= frame["shop_id"].isin(filters.shops)
    if filters.categories:
        mask &= frame["categoria"].isin(filters.categories)
    if filters.subcategories:
        mask &= frame["item_category_id"].isin(filters.subcategories)
    return frame[mask]


# ------------------------------------------------------------ agregaciones
def monthly_totals(sales: pd.DataFrame, filters: Filters) -> pd.DataFrame:
    """Totales por mes, incluidos los meses sin ventas (en 0).

    Args:
        sales: Ventas mensuales ya filtradas.
        filters: Filtros activos (definen el rango de meses).

    Returns:
        Una fila por mes con fecha, unidades, ingresos, transacciones y
        si es diciembre.
    """
    blocks = pd.RangeIndex(filters.start_block, filters.end_block + 1,
                           name="date_block_num")
    totals = (sales.groupby("date_block_num")[
        ["unidades", "ingresos", "transacciones"]].sum()
        .reindex(blocks, fill_value=0).reset_index())
    totals["fecha"] = pd.to_datetime({
        "year": FIRST_YEAR + totals["date_block_num"] // 12,
        "month": totals["date_block_num"] % 12 + 1, "day": 1})
    totals["mes"] = totals["date_block_num"] % 12 + 1
    totals["es_diciembre"] = totals["mes"] == DECEMBER
    return totals


def sales_by_shop(sales: pd.DataFrame,
                  shops: pd.DataFrame) -> pd.DataFrame:
    """Unidades e ingresos por tienda, de mayor a menor.

    Args:
        sales: Ventas mensuales ya filtradas.
        shops: Catálogo de tiendas (:func:`load_shops`).

    Returns:
        shop_id, etiqueta ``ID – ciudad``, nombre, unidades e ingresos.
    """
    by_shop = (sales.groupby("shop_id")[["unidades", "ingresos"]].sum()
               .reset_index())
    info = shops[["shop_id", "etiqueta_ciudad", "nombre_tienda", "ciudad"]]
    by_shop = by_shop.merge(info, on="shop_id", how="left")
    return by_shop.sort_values("unidades", ascending=False,
                               ignore_index=True)


def sales_by_category(sales: pd.DataFrame) -> pd.DataFrame:
    """Unidades e ingresos por categoría principal, de mayor a menor.

    Args:
        sales: Ventas mensuales ya filtradas.

    Returns:
        categoria, unidades e ingresos.
    """
    return (sales.groupby("categoria")[["unidades", "ingresos"]].sum()
            .reset_index()
            .sort_values("unidades", ascending=False, ignore_index=True))


def top_products(product_sales: pd.DataFrame, products: pd.DataFrame,
                 n: int) -> pd.DataFrame:
    """Productos con más unidades vendidas.

    Args:
        product_sales: Ventas por mes, tienda y producto ya filtradas.
        products: Catálogo de productos (:func:`load_products`).
        n: Número de productos.

    Returns:
        item_id, etiqueta ``ID – nombre``, nombre, categoría, unidades e
        ingresos de los ``n`` primeros.
    """
    top = (product_sales.groupby("item_id")[["unidades", "ingresos"]].sum()
           .nlargest(n, ["unidades", "ingresos"]).reset_index())
    top = top.merge(products[["item_id", "item_name", "categoria"]],
                    on="item_id", how="left")
    top["etiqueta"] = (top["item_id"].astype(str) + SEPARATOR
                       + top["item_name"].map(truncate))
    return top


def heatmap_matrix(sales: pd.DataFrame, by: str, shops: pd.DataFrame,
                   filters: Filters) -> pd.DataFrame:
    """Unidades por tienda (o categoría) y mes.

    Args:
        sales: Ventas mensuales ya filtradas.
        by: ``"tienda"`` o ``"categoria"``.
        shops: Catálogo de tiendas.
        filters: Filtros activos (definen las columnas de meses).

    Returns:
        Matriz con una fila por tienda o categoría (de más a menos
        unidades) y una columna por mes (``ene 2013``...).
    """
    if by == "tienda":
        labels = shops.set_index("shop_id")["etiqueta_ciudad"]
        rows = sales["shop_id"].map(labels)
    else:
        rows = sales["categoria"]
    matrix = (sales.assign(fila=rows)
              .pivot_table(index="fila", columns="date_block_num",
                           values="unidades", aggfunc="sum", fill_value=0))
    blocks = range(filters.start_block, filters.end_block + 1)
    matrix = matrix.reindex(columns=blocks, fill_value=0)
    matrix = matrix.loc[matrix.sum(axis=1).sort_values(ascending=False)
                        .index]
    matrix.columns = [month_label(b) for b in matrix.columns]
    matrix.index.name = None
    return matrix


def seasonality(totals: pd.DataFrame) -> pd.DataFrame:
    """Promedio de unidades e ingresos por mes del año.

    Args:
        totals: Salida de :func:`monthly_totals`.

    Returns:
        Una fila por mes del año presente en el rango, con su nombre, los
        promedios y el número de meses promediados.
    """
    season = (totals.groupby("mes")
              .agg(unidades=("unidades", "mean"),
                   ingresos=("ingresos", "mean"),
                   meses=("unidades", "size"))
              .reset_index())
    season["nombre_mes"] = season["mes"].map(
        lambda m: MONTHS_ES[m - 1].capitalize())
    season["es_diciembre"] = season["mes"] == DECEMBER
    return season


@dataclass(frozen=True)
class Summary:
    """Valores de los KPIs para un conjunto de ventas.

    Attributes:
        unidades: Unidades vendidas.
        ingresos: Ingresos en RUB.
        promedio_mensual: Unidades promedio por mes del rango.
        top_shop_id: Tienda con más unidades (o ``None``).
        top_shop_units: Unidades de esa tienda.
        top_item_id: Producto con más unidades (o ``None``).
        top_item_units: Unidades de ese producto.
    """

    unidades: float
    ingresos: float
    promedio_mensual: float
    top_shop_id: int | None
    top_shop_units: float
    top_item_id: int | None
    top_item_units: float


def summarize(sales: pd.DataFrame, n_months: int,
              top_item: tuple[int | None, float]) -> Summary:
    """Calcula los KPIs de un conjunto de ventas.

    Args:
        sales: Ventas mensuales (filtradas o no).
        n_months: Meses del rango (para el promedio mensual).
        top_item: ID y unidades del producto líder con los mismos filtros
            (de :func:`product_summary` o :func:`top_products`).

    Returns:
        Valores de los KPIs.
    """
    units = float(sales["unidades"].sum())
    by_shop = sales.groupby("shop_id")["unidades"].sum()
    return Summary(
        unidades=units,
        ingresos=float(sales["ingresos"].sum()),
        promedio_mensual=units / n_months if n_months else 0.0,
        top_shop_id=int(by_shop.idxmax()) if len(by_shop) else None,
        top_shop_units=float(by_shop.max()) if len(by_shop) else 0.0,
        top_item_id=top_item[0],
        top_item_units=top_item[1],
    )


def kpi_deltas(current: Summary, total: Summary) -> dict[str, float | None]:
    """Variación porcentual de cada KPI filtrado contra el total.

    Para la tienda y el producto con más ventas se comparan sus unidades
    con las de la tienda o el producto líder sin filtros.

    Args:
        current: KPIs con filtros.
        total: KPIs sin filtros.

    Returns:
        Variación en % por KPI (``None`` si la referencia es 0).
    """
    return {
        "unidades": pct_change(current.unidades, total.unidades),
        "ingresos": pct_change(current.ingresos, total.ingresos),
        "promedio_mensual": pct_change(current.promedio_mensual,
                                       total.promedio_mensual),
        "top_tienda": pct_change(current.top_shop_units,
                                 total.top_shop_units),
        "top_producto": pct_change(current.top_item_units,
                                   total.top_item_units),
    }


def filtered_table(sales: pd.DataFrame, shops: pd.DataFrame,
                   subcategories: pd.DataFrame) -> pd.DataFrame:
    """Tabla de datos filtrados con columnas en español.

    Args:
        sales: Ventas mensuales ya filtradas.
        shops: Catálogo de tiendas.
        subcategories: Catálogo de subcategorías.

    Returns:
        Una fila por mes, tienda y subcategoría, con nombres en español
        (los nombres de tienda van en ruso junto a su ID).
    """
    table = sales.merge(
        shops[["shop_id", "etiqueta", "ciudad"]], on="shop_id", how="left"
    ).merge(subcategories[["item_category_id", "etiqueta_es"]],
            on="item_category_id", how="left")
    table = table.assign(fecha=table["fecha"].dt.strftime("%Y-%m"))
    table = table.rename(columns={"etiqueta": "tienda",
                                  "etiqueta_es": "subcategoria"})
    columns = ["fecha", "tienda", "ciudad", "categoria", "subcategoria",
               "unidades", "ingresos", "transacciones"]
    table = table.sort_values(["date_block_num", "shop_id",
                               "item_category_id"])[columns]
    return table.rename(columns=COLUMN_NAMES).reset_index(drop=True)


# ---------------------------------------------------------------- carga
def _read_csv(path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {path}")
    return pd.read_csv(path)


def _read_parquet(path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {path}")
    return pd.read_parquet(path)


@st.cache_data(show_spinner=False)
def load_shops() -> pd.DataFrame:
    """Catálogo de tiendas, sin los IDs duplicados (0, 1 y 11).

    Returns:
        shop_id, nombre_tienda (ruso), ciudad, tipo_tienda,
        activa_oct_2015 y las etiquetas ``ID – nombre`` e ``ID – ciudad``.
    """
    shops = _read_csv(SHOPS_FILE)
    shops = shops[shops["shop_id"] == shops["shop_id_unificado"]]
    shops = shops.rename(columns={"nombre_original": "nombre_tienda"})
    ids = shops["shop_id"].astype(str)
    shops["etiqueta"] = ids + SEPARATOR + shops["nombre_tienda"]
    shops["etiqueta_ciudad"] = ids + SEPARATOR + shops["ciudad"]
    return shops.drop(columns="shop_id_unificado").reset_index(drop=True)


@st.cache_data(show_spinner=False)
def load_categories() -> pd.DataFrame:
    """Catálogo de categorías principales (ID, original y español).

    Returns:
        categoria_id, nombre_original y nombre_es.
    """
    return _read_csv(CATEGORIES_FILE)


@st.cache_data(show_spinner=False)
def load_subcategories() -> pd.DataFrame:
    """Catálogo de subcategorías con su categoría principal.

    Returns:
        item_category_id, nombres original y en español, categoría y la
        etiqueta ``ID – nombre en español``.
    """
    subcategories = _read_csv(SUBCATEGORIES_FILE)
    subcategories["etiqueta_es"] = (
        subcategories["item_category_id"].astype(str) + SEPARATOR
        + subcategories["nombre_es"])
    return subcategories


@st.cache_data(show_spinner=False)
def load_products() -> pd.DataFrame:
    """Catálogo de productos con su subcategoría y categoría.

    Returns:
        item_id, item_name (ruso), item_category_id y categoria.
    """
    products = _read_csv(PRODUCTS_FILE)
    categories = load_subcategories()[["item_category_id", "categoria_es"]]
    return products.merge(categories, on="item_category_id", how="left") \
        .rename(columns={"categoria_es": "categoria"})


@st.cache_data(show_spinner=False)
def load_monthly_sales() -> pd.DataFrame:
    """Ventas por mes, tienda y subcategoría con su categoría principal.

    Returns:
        date_block_num, fecha, shop_id, item_category_id, categoria,
        unidades, ingresos y transacciones.
    """
    sales = _read_parquet(MONTHLY_SALES_FILE)
    categories = load_subcategories()[["item_category_id", "categoria_es"]]
    return sales.merge(categories, on="item_category_id", how="left") \
        .rename(columns={"categoria_es": "categoria"})


@st.cache_data(show_spinner=False)
def load_product_sales() -> pd.DataFrame:
    """Ventas por mes, tienda y producto con subcategoría y categoría.

    Returns:
        date_block_num, shop_id, item_id, item_category_id, categoria,
        unidades e ingresos.
    """
    sales = _read_parquet(PRODUCT_SALES_FILE)
    products = load_products()[["item_id", "item_category_id",
                                "categoria"]]
    return sales.merge(products, on="item_id", how="left")


@st.cache_data(show_spinner=False, max_entries=64)
def product_summary(filters: Filters,
                    n: int) -> tuple[pd.DataFrame, int | None, float]:
    """Top de productos y producto líder para unos filtros.

    Se cachea por filtros para no recorrer las 1.6 millones de filas de
    ventas por producto en cada interacción.

    Args:
        filters: Filtros activos.
        n: Número de productos del top.

    Returns:
        Top de productos (:func:`top_products`), ID y unidades del
        producto líder.
    """
    product_sales = apply_filters(load_product_sales(), filters)
    top = top_products(product_sales, load_products(), n)
    if top.empty:
        return top, None, 0.0
    return top, int(top.loc[0, "item_id"]), float(top.loc[0, "unidades"])


# ------------------------------------------------------------ predicción
@st.cache_data(show_spinner=False)
def product_labels() -> dict[int, str]:
    """Etiqueta ``ID – nombre`` de cada producto.

    Returns:
        item_id → etiqueta (nombre en ruso).
    """
    products = load_products()
    labels = products["item_id"].astype(str) + SEPARATOR \
        + products["item_name"].map(lambda name: truncate(name, 80))
    return dict(zip(products["item_id"].astype(int), labels, strict=True))


@st.cache_data(show_spinner=False)
def product_options(category: str | None = None) -> list[int]:
    """IDs de producto para la lista desplegable, ordenados por ID.

    Args:
        category: Categoría principal en español, o ``None`` para todas.

    Returns:
        IDs de producto.
    """
    products = load_products()
    if category:
        products = products[products["categoria"] == category]
    return sorted(products["item_id"].astype(int).tolist())


def pair_history(product_sales: pd.DataFrame, shop_id: int, item_id: int,
                 first_block: int, last_block: int) -> pd.DataFrame:
    """Unidades mensuales de un par tienda-producto, con ceros.

    Args:
        product_sales: Ventas por mes, tienda y producto.
        shop_id: ID de la tienda.
        item_id: ID del producto.
        first_block: Primer mes (índice).
        last_block: Último mes (índice, incluido).

    Returns:
        date_block_num, mes (``nov 2014``...) y unidades.
    """
    mask = ((product_sales["shop_id"] == shop_id)
            & (product_sales["item_id"] == item_id)
            & product_sales["date_block_num"].between(first_block,
                                                      last_block))
    blocks = pd.RangeIndex(first_block, last_block + 1,
                           name="date_block_num")
    history = (product_sales[mask].groupby("date_block_num")["unidades"]
               .sum().reindex(blocks, fill_value=0).reset_index())
    history["mes"] = history["date_block_num"].map(month_label)
    return history
