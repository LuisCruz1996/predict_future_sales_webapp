"""Pruebas del cliente del API con respuestas simuladas."""

import json
from typing import Any

import numpy as np
import pandas as pd
import pytest
import requests

from core.config import NA_CODE
from services import api
from services.api import (
    ApiServerError,
    ApiTimeoutError,
    ApiUnavailableError,
    ApiValidationError,
    build_payload,
    check_health,
    format_timestamp,
    predict_many,
    predict_one,
)

URL = "http://api.prueba"


class FakeResponse:
    """Respuesta mínima de ``requests`` para las pruebas."""

    def __init__(self, status: int, body: Any = None,
                 text: str | None = None) -> None:
        self.status_code = status
        self._body = body
        self._text = text

    def json(self) -> Any:
        if self._text is not None:
            raise ValueError("no es JSON")
        return self._body


def fake_post(monkeypatch, response: FakeResponse | None = None,
              error: Exception | None = None) -> list[dict]:
    """Reemplaza ``requests.post`` y guarda las llamadas."""
    calls: list[dict] = []

    def _post(url: str, json: Any = None, timeout: float = 0) -> Any:
        calls.append({"url": url, "json": json, "timeout": timeout})
        if error is not None:
            raise error
        return response

    monkeypatch.setattr(api.requests, "post", _post)
    return calls


@pytest.fixture
def row() -> dict[str, Any]:
    return {
        "pair_lag_1": np.float32(6.0), "pair_lag_2": NA_CODE,
        "item_lag_1": np.float64(0.136364), "shop_lag_1": np.nan,
        "shopcat_lag_1": pd.NA, "item_age": np.int64(30),
        "shop_age": 30.0, "month": np.int8(11), "shop_id": np.int64(55),
        "item_category_id": 31, "item_price_mean": 209.25,
    }


# ------------------------------------------------------------ conversión
def test_build_payload_tipos(row) -> None:
    payload = build_payload(row)
    assert payload["pair_lag_2"] is None
    assert payload["shop_lag_1"] is None
    assert payload["shopcat_lag_1"] is None
    for name in ("item_age", "shop_age", "month", "shop_id",
                 "item_category_id"):
        assert type(payload[name]) is int, name
    assert type(payload["pair_lag_1"]) is float
    assert type(payload["item_lag_1"]) is float
    json.dumps(payload, allow_nan=False)


def test_entero_con_decimales_se_envia_como_float() -> None:
    assert build_payload({"item_age": 2.5}) == {"item_age": 2.5}


def test_texto_no_numerico_falla() -> None:
    with pytest.raises(TypeError):
        build_payload({"pair_lag_1": "abc"})


def test_format_timestamp() -> None:
    assert format_timestamp("2026-12-17 20:10:36") == "17/12/2026 - 20:10:36"
    assert format_timestamp("otro") == "otro"


# ----------------------------------------------------------- una fila
def test_predict_one_ok(monkeypatch, row) -> None:
    calls = fake_post(monkeypatch, FakeResponse(200, {
        "uuid": "abc", "item_cnt_month": 4.04,
        "timestamp": "2026-12-17 20:10:36"}))
    result = predict_one(row, base_url=URL, timeout=3)
    assert result.value == 4.04
    assert result.uuid == "abc"
    assert result.timestamp == "17/12/2026 - 20:10:36"
    assert calls[0]["url"] == f"{URL}/predict_one_row"
    assert calls[0]["timeout"] == 3
    assert calls[0]["json"]["pair_lag_2"] is None


def test_conexion_rechazada(monkeypatch, row) -> None:
    fake_post(monkeypatch, error=requests.ConnectionError("rechazada"))
    with pytest.raises(ApiUnavailableError) as info:
        predict_one(row, base_url=URL)
    assert "uvicorn" in info.value.message
    assert "API no disponible" in info.value.message


def test_tiempo_agotado(monkeypatch, row) -> None:
    fake_post(monkeypatch, error=requests.Timeout("lento"))
    with pytest.raises(ApiTimeoutError) as info:
        predict_one(row, base_url=URL, timeout=2)
    assert "2 s" in info.value.message


def test_422_traducido(monkeypatch, row) -> None:
    fake_post(monkeypatch, FakeResponse(422, {"uuid": "x", "detail": [
        {"columna": "pair_lag_1", "motivo": "debe ser un número",
         "tipo": "float_type"},
        {"columna": "item_age", "motivo": "debe ser un número entero",
         "tipo": "int_type"}]}))
    with pytest.raises(ApiValidationError) as info:
        predict_one(row, base_url=URL)
    reasons = info.value.reasons
    assert reasons[0] == ("Ventas del par hace 1 mes(es) (pair_lag_1): "
                          "debe ser un número")
    assert "Antigüedad del producto" in reasons[1]
    assert info.value.message.startswith("El API rechazó los datos")


def test_422_con_detail_de_texto(monkeypatch, row) -> None:
    fake_post(monkeypatch, FakeResponse(422, {"detail": "cuerpo inválido"}))
    with pytest.raises(ApiValidationError) as info:
        predict_one(row, base_url=URL)
    assert info.value.reasons == ["cuerpo inválido"]


def test_error_500(monkeypatch, row) -> None:
    fake_post(monkeypatch, FakeResponse(500, {"detail": "predicción NaN"}))
    with pytest.raises(ApiServerError) as info:
        predict_one(row, base_url=URL)
    assert info.value.status == 500
    assert "Error interno" in info.value.message
    assert "predicción NaN" in info.value.message


def test_error_500_sin_json(monkeypatch, row) -> None:
    fake_post(monkeypatch, FakeResponse(500, text="Internal Server Error"))
    with pytest.raises(ApiServerError) as info:
        predict_one(row, base_url=URL)
    assert info.value.status == 500


def test_503_modelo_no_cargado(monkeypatch, row) -> None:
    fake_post(monkeypatch, FakeResponse(503, {"detail": "sin modelo"}))
    with pytest.raises(ApiServerError) as info:
        predict_one(row, base_url=URL)
    assert "modelo" in info.value.message


# ------------------------------------------------------- varias filas
def test_predict_many_con_fila_rechazada(monkeypatch, row) -> None:
    calls = fake_post(monkeypatch, FakeResponse(200, [
        {"indice": 1, "uuid": "b", "item_cnt_month": None,
         "timestamp": "2026-12-17 20:10:36",
         "error": "item_age: debe ser un número entero"},
        {"indice": 0, "uuid": "a", "item_cnt_month": 1.5,
         "timestamp": "2026-12-17 20:10:36", "error": None},
    ]))
    results = predict_many([row, row], base_url=URL)
    assert [r.uuid for r in results] == ["a", "b"]
    assert results[0].value == 1.5 and results[0].error is None
    assert results[1].value is None
    assert "Antigüedad del producto en meses (item_age)" in results[1].error
    assert len(calls[0]["json"]) == 2
    assert calls[0]["url"] == f"{URL}/predict_multiple_rows"


def test_predict_many_sin_conexion(monkeypatch, row) -> None:
    fake_post(monkeypatch, error=requests.ConnectionError())
    with pytest.raises(ApiUnavailableError):
        predict_many([row], base_url=URL)


# ---------------------------------------------------------------- health
def test_health_sin_conexion(monkeypatch) -> None:
    def _get(url: str, timeout: float = 0) -> Any:
        raise requests.ConnectionError()

    monkeypatch.setattr(api.requests, "get", _get)
    status = check_health(URL)
    assert not status.available
    assert status.message == "API no disponible"


def test_health_ok(monkeypatch) -> None:
    monkeypatch.setattr(api.requests, "get", lambda url, timeout: (
        FakeResponse(200, {"estado": "ok", "modelo_cargado": True})))
    assert check_health(URL).available
