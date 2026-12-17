"""Prueba de humo del Dashboard con ``streamlit.testing.v1.AppTest``."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

DASHBOARD = Path(__file__).resolve().parents[1] / "views" / "dashboard.py"
TIMEOUT_S = 120


def _run() -> AppTest:
    return AppTest.from_file(str(DASHBOARD),
                             default_timeout=TIMEOUT_S).run()


def test_dashboard_sin_filtros() -> None:
    at = _run()
    assert not at.exception
    assert len(at.metric) == 5
    assert all(m.delta in ("", None) for m in at.metric)
    assert len(at.get("plotly_chart")) == 6
    assert len(at.subheader) == 5


def test_dashboard_con_filtros_y_restablecer() -> None:
    at = _run()
    at.multiselect(key="f_tiendas").set_value([31]).run()
    at.segmented_control(key="f_periodo").set_value("Año").run()
    at.select_slider(key="f_anios").set_value((2015, 2015)).run()
    at.segmented_control(key="heatmap_por").set_value("Categoría").run()
    assert not at.exception
    assert all(m.delta for m in at.metric)

    at.button[0].click().run()
    assert not at.exception
    assert at.multiselect(key="f_tiendas").value == []
    assert at.select_slider(key="f_meses").value == (0, 33)
