"""Cliente HTTP del API de predicción.

Esta capa no dibuja nada: devuelve resultados con un mensaje en español
para cada tipo de falla (API apagado, tiempo de espera agotado o
respuesta con error).
"""

from dataclasses import dataclass
from typing import Any

import requests
import streamlit as st

from core.config import HEALTH_CACHE_TTL_S, HEALTH_TIMEOUT_S, SALES_API_URL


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

    try:
        body = response.json()
    except ValueError:
        body = None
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
