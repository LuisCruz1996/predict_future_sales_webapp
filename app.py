"""Entrada de la web app: configuración de página, menú y vista activa.

Ejecutar con::

    streamlit run app.py    # http://localhost:8501
"""

import streamlit as st

from components.menu import render_menu
from core.config import MENU

st.set_page_config(page_icon=":material/storefront:", layout="wide")

pages = {
    item.key: st.Page(item.path, title=item.title, icon=item.icon,
                      default=item.key == "dashboard")
    for item in MENU
}
current = st.navigation(list(pages.values()), position="hidden")
render_menu(current, pages)
current.run()
