"""Cliente HTTP del API de predicción.

Esta capa no dibuja nada. ``check_health`` nunca lanza excepciones (lo usa
el indicador de estado del menú); las funciones de predicción lanzan una
excepción propia por cada tipo de falla, con un mensaje claro en español:

- :class:`ApiUnavailableError`: no hubo conexión (API apagado).
- :class:`ApiTimeoutError`: el API no respondió a tiempo.
- :class:`ApiValidationError`: el API rechazó los datos (422).
- :class:`ApiServerError`: error interno (500) u otro estado inesperado.

Antes de enviar, los valores de numpy y pandas se convierten a ``int`` o
``float`` de Python (las columnas enteras como ``int``, porque el API usa
tipos estrictos) y el código ``"NA"`` se envía como ``null``.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
import math
import re
from typing import Any

import numpy as np
import pandas as pd
import requests
import streamlit as st

from core.config import (
    API_START_COMMAND,
    FEATURE_SPECS,
    HEALTH_CACHE_TTL_S,
    HEALTH_TIMEOUT_S,
    INTEGER_FEATURES,
    NA_CODE,
    PREDICT_TIMEOUT_S,
    SALES_API_URL,
)

API_TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"
DISPLAY_TIMESTAMP_FORMAT = "%d/%m/%Y - %H:%M:%S"
EXTRA_LABELS = {
    "shop_id": "ID de tienda",
    "item_category_id": "ID de subcategoría",
}


# ------------------------------------------------------------- errores
class ApiError(Exception):
    """Falla al llamar al API, con un mensaje para el usuario.

    Attributes:
        message: Mensaje claro en español.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ApiUnavailableError(ApiError):
    """No se pudo conectar con el API (apagado o URL incorrecta)."""


class ApiTimeoutError(ApiError):
    """El API no respondió dentro del tiempo de espera."""


class ApiValidationError(ApiError):
    """El API rechazó los datos (HTTP 422).

    Attributes:
        reasons: Motivo de cada error, en español.
    """

    def __init__(self, message: str, reasons: list[str]) -> None:
        super().__init__(message)
        self.reasons = reasons


class ApiServerError(ApiError):
    """Error interno del API (HTTP 500) u otro estado inesperado.

    Attributes:
        status: Código HTTP.
    """

    def __init__(self, message: str, status: int) -> None:
        super().__init__(message)
        self.status = status


# ------------------------------------------------------- estado (/health)
@dataclass(frozen=True)
class ApiStatus:
    """Estado del API según ``/health``.

    Attributes:
        available: ``True`` si el API respondió y el modelo está cargado.
        message: Descripción breve en español.
        details: Cuerpo de la respuesta de ``/health``, si lo hubo.
    """

    available: bool
    message: str
    details: dict[str, Any] | None = None


def check_health(base_url: str = SALES_API_URL,
                 timeout: float = HEALTH_TIMEOUT_S) -> ApiStatus:
    """Consulta ``GET /health`` del API.

    Args:
        base_url: URL base del API.
        timeout: Tiempo máximo de espera en segundos.

    Returns:
        Estado del API; nunca lanza excepciones de red.
    """
    try:
        response = requests.get(f"{base_url}/health", timeout=timeout)
    except requests.ConnectionError:
        return ApiStatus(False, "API no disponible")
    except requests.Timeout:
        return ApiStatus(False, "API no disponible (tiempo agotado)")
    except requests.RequestException as exc:
        return ApiStatus(False, f"API no disponible ({type(exc).__name__})")

    body = _json_or_none(response)
    if response.status_code == 200 and body and body.get("modelo_cargado"):
        return ApiStatus(True, "API disponible", body)
    return ApiStatus(False, f"API con errores (HTTP {response.status_code})",
                     body)


@st.cache_data(ttl=HEALTH_CACHE_TTL_S, show_spinner=False)
def cached_health(base_url: str = SALES_API_URL) -> ApiStatus:
    """Estado del API, cacheado unos segundos para no consultarlo en cada
    interacción.

    Args:
        base_url: URL base del API.

    Returns:
        Estado del API.
    """
    return check_health(base_url)


# --------------------------------------------------------- conversión
def to_api_value(name: str, value: Any) -> int | float | None:
    """Convierte un valor a un tipo JSON que acepte el API.

    Args:
        name: Columna del modelo.
        value: Valor de Python, numpy o pandas, o ``"NA"``.

    Returns:
        ``None`` si falta; ``int`` en las columnas enteras cuando el valor
        es entero (si no, ``float`` y el API responde 422); ``float`` en
        las demás.

    Raises:
        TypeError: Si el valor no es numérico.
    """
    if value is None or (isinstance(value, str) and value == NA_CODE):
        return None
    if value is pd.NA:
        return None
    if isinstance(value, (bool, np.bool_, str)):
        raise TypeError(f"{name}: valor no numérico {value!r}")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise TypeError(f"{name}: valor no numérico {value!r}") from exc
    if math.isnan(number):
        return None
    if name in INTEGER_FEATURES and number.is_integer():
        return int(number)
    return number


def build_payload(row: Mapping[str, Any]) -> dict[str, int | float | None]:
    """Arma el JSON de una fila para el API.

    Args:
        row: Columna → valor.

    Returns:
        Diccionario serializable con los tipos que espera el API.
    """
    return {name: to_api_value(name, value) for name, value in row.items()}


def format_timestamp(value: str) -> str:
    """Cambia la fecha del API al formato ``dd/mm/aaaa - HH:mm:ss``.

    Args:
        value: Fecha en formato ``YYYY-MM-DD HH:MM:SS``.

    Returns:
        Fecha con el nuevo formato (o el texto original si no se reconoce).
    """
    try:
        moment = datetime.strptime(value, API_TIMESTAMP_FORMAT)
    except (TypeError, ValueError):
        return str(value)
    return moment.strftime(DISPLAY_TIMESTAMP_FORMAT)


def column_label(name: str) -> str:
    """Nombre en español de una columna del API.

    Args:
        name: Columna del modelo.

    Returns:
        Etiqueta con la columna entre paréntesis, o la columna tal cual.
    """
    spec = FEATURE_SPECS.get(name)
    label = spec.label if spec else EXTRA_LABELS.get(name)
    return f"{label} ({name})" if label else name


def translate_error(text: str) -> str:
    """Pone en español los nombres de columna de un error del API.

    Args:
        text: Error de una fila, por ejemplo ``"pair_lag_1: debe ser un
            número"``.

    Returns:
        El mismo texto con cada columna reemplazada por su etiqueta.
    """
    names = sorted({*FEATURE_SPECS, *EXTRA_LABELS}, key=len, reverse=True)
    pattern = re.compile(r"\b(" + "|".join(map(re.escape, names)) + r")\b")
    return pattern.sub(lambda m: column_label(m.group(1)), text)


def describe_422(body: Any) -> list[str]:
    """Motivos de un 422 del API en español.

    Args:
        body: Cuerpo JSON de la respuesta (``detail`` es una lista de
            ``{columna, motivo}`` o un texto).

    Returns:
        Un motivo por error.
    """
    detail = body.get("detail") if isinstance(body, dict) else body
    if isinstance(detail, str):
        return [translate_error(detail)]
    reasons = []
    for item in detail or []:
        if isinstance(item, dict):
            column = item.get("columna")
            if column is None:
                loc = [str(p) for p in item.get("loc", ()) if p != "body"]
                column = ".".join(loc) or "cuerpo"
            reason = item.get("motivo") or item.get("msg") or "inválido"
            reasons.append(f"{translate_error(str(column))}: {reason}")
        else:
            reasons.append(translate_error(str(item)))
    return reasons or ["el API no indicó el motivo"]


# ---------------------------------------------------------- predicción
@dataclass(frozen=True)
class Prediction:
    """Resultado de una fila.

    Attributes:
        uuid: Identificador de la solicitud o de la fila.
        value: Unidades estimadas (``None`` si la fila fue rechazada).
        timestamp: Fecha y hora en formato ``dd/mm/aaaa - HH:mm:ss``.
        error: Motivo del rechazo de la fila, o ``None``.
    """

    uuid: str
    value: float | None
    timestamp: str
    error: str | None = None


def _json_or_none(response: requests.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def _post(path: str, payload: Any, base_url: str, timeout: float) -> Any:
    """Envía un POST y traduce cada falla a una excepción propia.

    Args:
        path: Ruta del endpoint.
        payload: Cuerpo JSON.
        base_url: URL base del API.
        timeout: Tiempo máximo de espera en segundos.

    Returns:
        Cuerpo JSON de una respuesta 200.

    Raises:
        ApiUnavailableError: Sin conexión.
        ApiTimeoutError: Tiempo agotado.
        ApiValidationError: Respuesta 422.
        ApiServerError: Respuesta 500 u otro estado.
    """
    url = f"{base_url}{path}"
    try:
        response = requests.post(url, json=payload, timeout=timeout)
    except requests.ConnectionError as exc:
        raise ApiUnavailableError(
            f"API no disponible: no se pudo conectar con {base_url}. "
            "Levántalo desde la carpeta predict_future_sales_api con "
            f"`{API_START_COMMAND}` o revisa la variable SALES_API_URL."
        ) from exc
    except requests.Timeout as exc:
        raise ApiTimeoutError(
            f"Tiempo de espera agotado: el API no respondió en "
            f"{timeout:g} s. Intenta de nuevo en un momento.") from exc
    except requests.RequestException as exc:
        raise ApiUnavailableError(
            f"API no disponible ({type(exc).__name__}).") from exc

    body = _json_or_none(response)
    status = response.status_code
    if status == 200 and body is not None:
        return body
    if status == 422:
        reasons = describe_422(body)
        raise ApiValidationError(
            "El API rechazó los datos: " + "; ".join(reasons) + ".",
            reasons)
    detail = body.get("detail") if isinstance(body, dict) else None
    if status == 503:
        message = ("El API está activo pero no tiene el modelo cargado"
                   + (f": {detail}" if detail else "."))
    elif status >= 500:
        message = (f"Error interno del API (HTTP {status})"
                   + (f": {detail}" if detail else ".")
                   + " Revisa el log del API.")
    else:
        message = (f"Respuesta inesperada del API (HTTP {status})"
                   + (f": {detail}" if detail else "."))
    raise ApiServerError(message, status)


def predict_one(row: Mapping[str, Any], base_url: str = SALES_API_URL,
                timeout: float = PREDICT_TIMEOUT_S) -> Prediction:
    """Predice un par con ``POST /predict_one_row``.

    Args:
        row: Columna → valor (``"NA"`` para faltantes).
        base_url: URL base del API.
        timeout: Tiempo máximo de espera en segundos.

    Returns:
        Predicción, fecha y UUID.

    Raises:
        ApiError: Alguna de sus subclases si la llamada falla.
    """
    body = _post("/predict_one_row", build_payload(row), base_url, timeout)
    return Prediction(uuid=str(body["uuid"]),
                      value=float(body["item_cnt_month"]),
                      timestamp=format_timestamp(body["timestamp"]))


def predict_many(rows: Iterable[Mapping[str, Any]],
                 base_url: str = SALES_API_URL,
                 timeout: float = PREDICT_TIMEOUT_S) -> list[Prediction]:
    """Predice varios pares con ``POST /predict_multiple_rows``.

    Args:
        rows: Filas (columna → valor, ``"NA"`` para faltantes).
        base_url: URL base del API.
        timeout: Tiempo máximo de espera en segundos.

    Returns:
        Una predicción por fila, en el mismo orden; una fila rechazada
        trae ``value=None`` y su ``error`` en español.

    Raises:
        ApiError: Alguna de sus subclases si la llamada falla.
    """
    payload = [build_payload(row) for row in rows]
    body = _post("/predict_multiple_rows", payload, base_url, timeout)
    results = sorted(body, key=lambda item: item.get("indice", 0))
    return [
        Prediction(
            uuid=str(item["uuid"]),
            value=(None if item.get("item_cnt_month") is None
                   else float(item["item_cnt_month"])),
            timestamp=format_timestamp(item["timestamp"]),
            error=(translate_error(item["error"]) if item.get("error")
                   else None))
        for item in results
    ]
