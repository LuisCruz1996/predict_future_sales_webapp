"""Variables de entrada del modelo para el mes que se predice.

Esta capa no dibuja nada. Calcula las 21 columnas de ``full_pipeline.pkl``
de un par tienda-producto en noviembre de 2015 (mes 34) a partir de
``data/feature_store``, con las reglas de ``metadata.json`` (las mismas
de ``build_feature_frame`` en el repositorio de investigación). También
entrega los valores típicos, los rangos observados y las validaciones de
coherencia que el API no hace.

Un valor faltante se representa con el código ``"NA"`` (``NA_CODE``); el
cliente del API lo envía como ``null``.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
import json
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from core.config import (
    FEATURE_SPECS,
    FEATURE_STORE_DIR,
    HISTORY_FEATURES,
    INTEGER_FEATURES,
    METADATA_FILE,
    NA_CODE,
    PAIR_SALES_MAX,
    PREDICTION_BLOCK,
    TYPICAL_VALUES_FILE,
)

PAIR_KEYS = ["shop_id", "item_id"]
# Tabla de medias del feature store y columnas de cada grupo de lags
MEAN_TABLES = {
    "item": ("medias_producto", ["item_id"]),
    "shop": ("medias_tienda", ["shop_id"]),
    "cat": ("medias_categoria", ["categoria_principal"]),
    "shopcat": ("medias_tienda_categoria",
                ["shop_id", "categoria_principal"]),
}
STORE_TABLES = ("ventas_pares", "tiendas_activas", "productos_activos",
                "medias_producto", "medias_tienda", "medias_categoria",
                "medias_tienda_categoria", "historial_pares", "productos",
                "tiendas")

Row = dict[str, Any]


# ---------------------------------------------------------------- carga
def _read_json(path) -> Any:
    if not path.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {path}")
    with open(path, encoding="utf-8") as file:
        return json.load(file)


@st.cache_data(show_spinner=False)
def load_metadata() -> dict[str, Any]:
    """Reglas del feature store (``metadata.json``).

    Returns:
        Mes objetivo, meses por lag, orden de columnas y reglas.
    """
    return _read_json(METADATA_FILE)


@st.cache_data(show_spinner=False)
def load_typical_values() -> dict[str, Any]:
    """Medianas, rangos y modas del entrenamiento (``valores_tipicos.json``).

    Returns:
        Contenido del archivo.
    """
    return _read_json(TYPICAL_VALUES_FILE)


@st.cache_resource(show_spinner=False)
def load_feature_store() -> dict[str, pd.DataFrame]:
    """Tablas del feature store (solo lectura, compartidas entre sesiones).

    Returns:
        Diccionario nombre de tabla → DataFrame.
    """
    store = {}
    for name in STORE_TABLES:
        path = FEATURE_STORE_DIR / f"{name}.parquet"
        if not path.exists():
            raise FileNotFoundError(f"No se encontró el archivo: {path}")
        store[name] = pd.read_parquet(path)
    return store


def feature_order(metadata: Mapping[str, Any]) -> list[str]:
    """Columnas de entrada del modelo en su orden.

    Args:
        metadata: Contenido de ``metadata.json``.

    Returns:
        Las 21 columnas.
    """
    return list(metadata["orden_columnas_modelo"])


# --------------------------------------------------------------- cálculo
def features_for_pairs(store: Mapping[str, pd.DataFrame],
                       metadata: Mapping[str, Any],
                       pairs: pd.DataFrame) -> pd.DataFrame:
    """Calcula las variables del modelo de varios pares tienda-producto.

    Sigue las reglas de ``metadata.json``:

    - ``pair_lag_k``: ventas del par en el mes ``34 - k`` si la tienda y
      el producto tuvieron ventas ese mes (0 si el par no vendió); si no,
      faltante.
    - ``item/shop/cat/shopcat_lag_k``: media del grupo en el mes
      ``34 - k``; faltante si no existe.
    - ``item_price_mean``: precio medio histórico del producto.
    - ``months_since_last_sale``: ``34 -`` último mes con ventas del par.
    - ``item_age`` / ``shop_age``: ``34 -`` primer mes con ventas (0 si
      no hay ventas previas).
    - ``month``: mes del año (11).

    Args:
        store: Tablas de :func:`load_feature_store`.
        metadata: Contenido de ``metadata.json``.
        pairs: Columnas shop_id e item_id.

    Returns:
        Una fila por par con las columnas del modelo en su orden (los
        faltantes como ``NaN``).
    """
    block = int(metadata["mes_objetivo"])
    lag_months = metadata["meses_por_lag"]
    frame = pairs[PAIR_KEYS].reset_index(drop=True).astype("int64")
    products = store["productos"].set_index("item_id")
    frame["item_category_id"] = frame["item_id"].map(
        products["item_category_id"])
    frame["categoria_principal"] = frame["item_id"].map(
        products["categoria_principal"])

    shops_active = store["tiendas_activas"]
    items_active = store["productos_activos"]
    pair_sales = store["ventas_pares"]
    for k, month in lag_months["pair"].items():
        sales = pair_sales[pair_sales["date_block_num"] == month]
        value = frame[PAIR_KEYS].merge(
            sales[[*PAIR_KEYS, "item_cnt_month"]].astype(
                {"shop_id": "int64", "item_id": "int64"}),
            on=PAIR_KEYS, how="left")["item_cnt_month"]
        in_grid = (
            frame["shop_id"].isin(shops_active.loc[
                shops_active["date_block_num"] == month, "shop_id"])
            & frame["item_id"].isin(items_active.loc[
                items_active["date_block_num"] == month, "item_id"]))
        frame[f"pair_lag_{k}"] = np.where(
            in_grid, value.fillna(0).to_numpy(dtype="float64"), np.nan)

    for base, (table_name, keys) in MEAN_TABLES.items():
        table = store[table_name]
        for k, month in lag_months[base].items():
            values = table.loc[table["date_block_num"] == month,
                               [*keys, base]]
            values = values.astype({key: frame[key].dtype for key in keys})
            frame[f"{base}_lag_{k}"] = frame[keys].merge(
                values, on=keys, how="left")[base].to_numpy()

    frame["item_price_mean"] = frame["item_id"].map(
        products["item_price_mean"])
    history = store["historial_pares"].astype(
        {"shop_id": "int64", "item_id": "int64"})
    last_sale = frame[PAIR_KEYS].merge(history, on=PAIR_KEYS, how="left")
    frame["months_since_last_sale"] = block - last_sale[
        "ultima_venta"].to_numpy(dtype="float64", na_value=np.nan)

    first_shop = store["tiendas"].set_index("shop_id")["primera_venta"]
    for key, name, first in [("item_id", "item_age",
                              products["primera_venta"]),
                             ("shop_id", "shop_age", first_shop)]:
        age = block - frame[key].map(first).astype("float64")
        frame[name] = age.where(age >= 0).fillna(0).astype("int64")
    frame["month"] = int(metadata["mes_del_anio"])

    floats = [c for c in feature_order(metadata)
              if c not in INTEGER_FEATURES]
    # Mismo tipo que build_feature_frame (float32) para reproducirlo
    frame[floats] = frame[floats].astype("float32")
    return frame[feature_order(metadata)]


def frame_to_rows(frame: pd.DataFrame) -> list[Row]:
    """Convierte variables calculadas en filas con tipos de Python.

    Args:
        frame: Salida de :func:`features_for_pairs`.

    Returns:
        Una fila por par; los faltantes llevan el código ``"NA"``.
    """
    rows = []
    for record in frame.to_dict("records"):
        row = {}
        for name, value in record.items():
            if pd.isna(value):
                row[name] = NA_CODE
            elif name in INTEGER_FEATURES:
                row[name] = int(value)
            else:
                row[name] = float(value)
        rows.append(row)
    return rows


@st.cache_data(show_spinner=False, max_entries=256)
def pair_features(shop_id: int, item_id: int) -> Row:
    """Variables del modelo de un par tienda-producto en el mes 34.

    Args:
        shop_id: ID de la tienda.
        item_id: ID del producto.

    Returns:
        Columna → valor (``"NA"`` si falta).
    """
    pairs = pd.DataFrame({"shop_id": [shop_id], "item_id": [item_id]})
    frame = features_for_pairs(load_feature_store(), load_metadata(), pairs)
    return frame_to_rows(frame)[0]


# ------------------------------------------------------ valores típicos
def typical_row(typical: Mapping[str, Any]) -> Row:
    """Fila de una combinación típica del entrenamiento.

    Las numéricas toman su mediana y la tienda y subcategoría su moda; el
    mes es noviembre (11).

    Args:
        typical: Contenido de ``valores_tipicos.json``.

    Returns:
        Columna → valor, sin faltantes.
    """
    row: Row = {}
    for name, value in typical["numericas_mediana"].items():
        row[name] = (round(value) if name in INTEGER_FEATURES
                     else float(value))
    mode = typical["categoricas_moda"]
    row["shop_id"] = int(mode["shop_id"])
    row["item_category_id"] = int(mode["item_category_id"])
    row["month"] = PREDICTION_BLOCK % 12 + 1
    return row


def feature_range(name: str, typical: Mapping[str, Any]
                  ) -> tuple[float, float]:
    """Rango permitido de una variable editable.

    - Ventas del par: [0, 20].
    - Medias y precio: rango observado en el entrenamiento (el precio,
      siempre mayor que 0).
    - Meses desde la última venta: 1 a 34; antigüedades: 0 a 34.

    Args:
        name: Columna del modelo.
        typical: Contenido de ``valores_tipicos.json``.

    Returns:
        Mínimo y máximo.
    """
    if name.startswith("pair_lag_"):
        return 0.0, PAIR_SALES_MAX
    if name == "months_since_last_sale":
        return 1.0, float(PREDICTION_BLOCK)
    if name in ("item_age", "shop_age"):
        return 0.0, float(PREDICTION_BLOCK)
    observed = typical["rangos"][name]
    low = float(observed["minimo"])
    if name == "item_price_mean":
        low = max(low, 0.01)
    return low, float(observed["maximo"])


def store_range(name: str, store: Mapping[str, pd.DataFrame]
                ) -> tuple[float, float] | None:
    """Rango de una media o del precio en las tablas del feature store.

    Args:
        name: Columna del modelo.
        store: Tablas de :func:`load_feature_store`.

    Returns:
        Mínimo y máximo, o ``None`` si la columna no sale de una tabla.
    """
    if name == "item_price_mean":
        values = store["productos"]["item_price_mean"]
    else:
        base = name.rsplit("_lag_", 1)[0]
        if base not in MEAN_TABLES:
            return None
        values = store[MEAN_TABLES[base][0]][base]
    values = values.dropna()
    return float(values.min()), float(values.max())


def editable_ranges(typical: Mapping[str, Any],
                    store: Mapping[str, pd.DataFrame]
                    ) -> dict[str, tuple[float, float]]:
    """Rangos fijos de los controles del formulario.

    Las medias y el precio usan la unión del rango del entrenamiento y
    del feature store, para que cualquier valor calculado desde el
    historial quepa en su slider.

    Args:
        typical: Contenido de ``valores_tipicos.json``.
        store: Tablas de :func:`load_feature_store`.

    Returns:
        Columna → (mínimo, máximo).
    """
    ranges = {}
    for name in HISTORY_FEATURES:
        low, high = feature_range(name, typical)
        extra = store_range(name, store)
        if extra is not None:
            low, high = min(low, extra[0]), max(high, extra[1])
            if name == "item_price_mean":
                low = max(low, 0.01)
        ranges[name] = (low, high)
    return ranges


@st.cache_data(show_spinner=False)
def control_ranges() -> dict[str, tuple[float, float]]:
    """Rangos de los controles (cacheado).

    Returns:
        Columna → (mínimo, máximo).
    """
    return editable_ranges(load_typical_values(), load_feature_store())


# ---------------------------------------------------------- coherencia
def is_missing(value: Any) -> bool:
    """Indica si un valor es faltante (``"NA"``, ``None`` o ``NaN``).

    Args:
        value: Valor de una variable.

    Returns:
        ``True`` si falta.
    """
    if value is None or (isinstance(value, str) and value == NA_CODE):
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


@dataclass(frozen=True)
class Issue:
    """Combinación imposible y cómo corregirla.

    Attributes:
        column: Columna que se corrige.
        message: Explicación en español.
        fix: Valor corregido.
    """

    column: str
    message: str
    fix: Any


def _label(name: str) -> str:
    spec = FEATURE_SPECS.get(name)
    return spec.label.lower() if spec else name


def _number(value: float) -> str:
    return f"{value:g}"


def check_coherence(row: Mapping[str, Any]) -> list[Issue]:
    """Detecta combinaciones imposibles que el API no valida.

    Reglas:

    - Ventas del par en [0, 20] y precio mayor que 0.
    - Si hubo ventas hace ``k`` meses (``pair_lag_k > 0``), los meses
      desde la última venta valen como máximo el menor de esos ``k`` (si
      el lag 1 es mayor que 0, valen 1).
    - Los meses desde la última venta son al menos 1.
    - Las antigüedades del producto y de la tienda no pueden ser menores
      que los meses desde la última venta.

    Args:
        row: Columna → valor (``"NA"`` si falta).

    Returns:
        Problemas encontrados, cada uno con su corrección.
    """
    issues: list[Issue] = []
    lags = {}
    for name in row:
        if not name.startswith("pair_lag_") or is_missing(row[name]):
            continue
        value = float(row[name])
        k = int(name.rsplit("_", 1)[1])
        lags[k] = value
        if not 0 <= value <= PAIR_SALES_MAX:
            fixed = min(max(value, 0.0), PAIR_SALES_MAX)
            issues.append(Issue(name, (
                f"Las {_label(name)} deben estar entre 0 y "
                f"{PAIR_SALES_MAX:g}; se ajustan a {_number(fixed)}."),
                fixed))

    price = row.get("item_price_mean")
    if price is not None and not is_missing(price) and float(price) <= 0:
        issues.append(Issue("item_price_mean", (
            "El precio medio debe ser mayor que 0; se marca como "
            "No disponible."), NA_CODE))

    since = row.get("months_since_last_sale")
    sold = sorted(k for k, value in lags.items() if value > 0)
    if sold:
        k = sold[0]
        if is_missing(since) or float(since) > k:
            current = ("No disponible" if is_missing(since)
                       else _number(float(since)))
            issues.append(Issue("months_since_last_sale", (
                f"Hubo ventas del par hace {k} mes(es) (lag {k} = "
                f"{_number(lags[k])}), así que los meses desde la última "
                f"venta no pueden ser {current}; se ajustan a {k}."),
                float(k)))
            since = float(k)
    if not is_missing(since) and float(since) < 1:
        issues.append(Issue("months_since_last_sale", (
            "Los meses desde la última venta deben ser al menos 1; se "
            "ajustan a 1."), 1.0))
        since = 1.0

    if not is_missing(since):
        for name in ("item_age", "shop_age"):
            age = row.get(name)
            if age is not None and not is_missing(age) and \
                    float(age) < float(since):
                issues.append(Issue(name, (
                    f"La {_label(name)} ({_number(float(age))}) no puede "
                    "ser menor que los meses desde la última venta "
                    f"({_number(float(since))}); se ajusta a "
                    f"{int(float(since))}."), int(float(since))))
    return issues


def fix_coherence(row: Mapping[str, Any]) -> tuple[Row, list[Issue]]:
    """Aplica las correcciones de :func:`check_coherence`.

    Args:
        row: Columna → valor.

    Returns:
        Fila corregida y los problemas que se corrigieron.
    """
    fixed = dict(row)
    applied: list[Issue] = []
    for _ in range(3):
        issues = check_coherence(fixed)
        if not issues:
            break
        for issue in issues:
            fixed[issue.column] = issue.fix
        applied.extend(issues)
    return fixed, applied


def history_values(row: Mapping[str, Any]) -> Row:
    """Subconjunto de variables que se recalculan desde el historial.

    Args:
        row: Fila completa.

    Returns:
        Solo las columnas de ``HISTORY_FEATURES``.
    """
    return {name: row[name] for name in HISTORY_FEATURES if name in row}


def complete_rows(rows: Iterable[Mapping[str, Any]],
                  order: list[str]) -> list[Row]:
    """Ordena las columnas de cada fila como las espera el modelo.

    Args:
        rows: Filas con todas las columnas.
        order: Columnas del modelo (:func:`feature_order`).

    Returns:
        Filas con las columnas en ``order``.

    Raises:
        KeyError: Si falta alguna columna.
    """
    return [{name: row[name] for name in order} for row in rows]
