"""Menú lateral: tarjetas de sección e indicador del estado del API."""

import streamlit as st
from streamlit.navigation.page import StreamlitPage

from core.config import APP_TITLE, MENU, SALES_API_URL
from services.api import cached_health


def render_menu(current: StreamlitPage,
                pages: dict[str, StreamlitPage]) -> None:
    """Dibuja el menú de la barra lateral.

    Cada sección es una tarjeta con ícono, nombre y frase descriptiva. La
    tarjeta de la vista activa se resalta con el botón primario.

    Args:
        current: Página activa (devuelta por ``st.navigation``).
        pages: Páginas por clave de :data:`core.config.MENU`.
    """
    with st.sidebar:
        st.markdown(f"### {APP_TITLE}")
        st.caption("Ventas de 1C Company, enero 2013 a octubre 2015")
        for item in MENU:
            page = pages[item.key]
            active = page.url_path == current.url_path
            with st.container(border=True, key=f"tarjeta_{item.key}"):
                clicked = st.button(
                    f"**{item.title}**", icon=item.icon,
                    type="primary" if active else "secondary",
                    width="stretch", key=f"menu_{item.key}",
                    help=f"Ir a {item.title}")
                st.caption(item.description)
            if clicked and not active:
                st.switch_page(page)
        render_api_status()


def render_api_status() -> None:
    """Indicador pequeño del estado del API (no detiene la app si falla)."""
    status = cached_health()
    st.divider()
    if status.available:
        st.badge(status.message, icon=":material/check_circle:",
                 color="green")
    else:
        st.badge(status.message, icon=":material/cloud_off:", color="red")
    st.caption(f"API: `{SALES_API_URL}`")
