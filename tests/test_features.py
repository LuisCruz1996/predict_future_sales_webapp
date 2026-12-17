"""Pruebas del cálculo de variables y de las validaciones de coherencia."""

import numpy as np
import pandas as pd
import pytest

from core.config import NA_CODE, VERIFICATION_PAIRS_FILE
from services.features import (
    check_coherence,
    feature_order,
    feature_range,
    features_for_pairs,
    fix_coherence,
    frame_to_rows,
    load_feature_store,
    load_metadata,
    load_typical_values,
    pair_features,
    typical_row,
)

TOLERANCE = 1e-6


@pytest.fixture(scope="module")
def store() -> dict[str, pd.DataFrame]:
    return load_feature_store()


@pytest.fixture(scope="module")
def metadata() -> dict:
    return load_metadata()


@pytest.fixture
def coherent_row() -> dict:
    row = typical_row(load_typical_values())
    row.update(pair_lag_1=0.0, pair_lag_2=0.0, pair_lag_3=0.0,
               pair_lag_6=0.0, pair_lag_12=0.0,
               months_since_last_sale=3.0, item_age=13, shop_age=20)
    return row


# ------------------------------------------------- reproducir el store
def test_reproduce_pares_de_verificacion(store, metadata) -> None:
    """Las 21 variables coinciden con las de build_feature_frame en los
    1,000 pares de verificacion.json."""
    expected = pd.read_parquet(VERIFICATION_PAIRS_FILE)
    computed = features_for_pairs(store, metadata, expected)
    assert list(computed.columns) == feature_order(metadata)
    assert len(computed) == len(expected) == 1000
    for name in feature_order(metadata):
        left = expected[name].to_numpy("float64", na_value=np.nan)
        right = computed[name].to_numpy("float64", na_value=np.nan)
        same = (np.isclose(left, right, rtol=0, atol=TOLERANCE)
                | (np.isnan(left) & np.isnan(right)))
        assert same.all(), f"{name}: {(~same).sum()} diferencias"


def test_pares_de_verificacion_incluyen_nulos() -> None:
    expected = pd.read_parquet(VERIFICATION_PAIRS_FILE)
    assert expected["pair_lag_1"].isna().sum() == 188


def test_par_sin_historial_es_nulo_y_edad_cero(store, metadata) -> None:
    """Un producto inexistente en el historial deja los lags en NA."""
    pairs = pd.DataFrame({"shop_id": [31], "item_id": [99_999]})
    row = frame_to_rows(features_for_pairs(store, metadata, pairs))[0]
    assert row["pair_lag_1"] == NA_CODE
    assert row["item_lag_1"] == NA_CODE
    assert row["months_since_last_sale"] == NA_CODE
    assert row["item_age"] == 0
    assert row["month"] == 11


def test_pair_features_tipos() -> None:
    row = pair_features(55, 492)
    assert type(row["shop_id"]) is int and row["shop_id"] == 55
    assert type(row["item_age"]) is int
    assert type(row["item_lag_1"]) is float
    assert row["month"] == 11
    assert len(row) == 21


def test_frame_to_rows_convierte_nan_en_na() -> None:
    frame = pd.DataFrame({"pair_lag_1": np.array([np.nan], "float32"),
                          "item_age": np.array([4], "int64")})
    (row,) = frame_to_rows(frame)
    assert row == {"pair_lag_1": NA_CODE, "item_age": 4}
    assert type(row["item_age"]) is int


# ------------------------------------------------------ valores típicos
def test_typical_row_sin_faltantes() -> None:
    row = typical_row(load_typical_values())
    assert len(row) == 21
    assert NA_CODE not in row.values()
    assert row["month"] == 11
    assert type(row["shop_id"]) is int
    assert type(row["item_age"]) is int


def test_feature_range() -> None:
    typical = load_typical_values()
    assert feature_range("pair_lag_3", typical) == (0.0, 20.0)
    low, high = feature_range("item_price_mean", typical)
    assert 0 < low < high
    assert feature_range("months_since_last_sale", typical)[0] == 1.0


# ------------------------------------------------------------ coherencia
def test_fila_coherente_sin_problemas(coherent_row) -> None:
    assert check_coherence(coherent_row) == []


def test_lag_1_positivo_fuerza_un_mes(coherent_row) -> None:
    coherent_row.update(pair_lag_1=2.0, months_since_last_sale=5.0)
    fixed, issues = fix_coherence(coherent_row)
    assert fixed["months_since_last_sale"] == 1.0
    assert issues[0].column == "months_since_last_sale"


def test_lag_positivo_con_meses_no_disponibles(coherent_row) -> None:
    coherent_row.update(pair_lag_1=0.0, pair_lag_2=NA_CODE, pair_lag_3=4.0,
                        months_since_last_sale=NA_CODE)
    fixed, _ = fix_coherence(coherent_row)
    assert fixed["months_since_last_sale"] == 3.0


def test_meses_menores_al_lag_son_validos(coherent_row) -> None:
    coherent_row.update(pair_lag_6=1.0, months_since_last_sale=4.0)
    assert check_coherence(coherent_row) == []


def test_antiguedad_menor_que_meses(coherent_row) -> None:
    coherent_row.update(months_since_last_sale=10.0, item_age=4,
                        shop_age=2)
    fixed, issues = fix_coherence(coherent_row)
    assert fixed["item_age"] == 10 and fixed["shop_age"] == 10
    assert {i.column for i in issues} == {"item_age", "shop_age"}


def test_correcciones_encadenadas(coherent_row) -> None:
    coherent_row.update(pair_lag_1=3.0, months_since_last_sale=NA_CODE,
                        item_age=0, shop_age=0)
    fixed, _ = fix_coherence(coherent_row)
    assert fixed["months_since_last_sale"] == 1.0
    assert fixed["item_age"] == 1 and fixed["shop_age"] == 1
    assert check_coherence(fixed) == []


def test_ventas_fuera_de_rango_y_precio(coherent_row) -> None:
    coherent_row.update(pair_lag_12=25.0, item_price_mean=0.0)
    fixed, issues = fix_coherence(coherent_row)
    assert fixed["pair_lag_12"] == 20.0
    assert fixed["item_price_mean"] == NA_CODE
    assert len(issues) >= 2
