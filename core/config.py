"""Configuración de la web app: rutas, API, menú, nombres y paleta."""

from dataclasses import dataclass
import os
from pathlib import Path

# ------------------------------------------------------------------ rutas
BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
DASHBOARD_DIR = DATA_DIR / "dashboard"
CATALOGS_DIR = DATA_DIR / "catalogos"
FEATURE_STORE_DIR = DATA_DIR / "feature_store"

MONTHLY_SALES_FILE = DASHBOARD_DIR / "ventas_mensuales.parquet"
PRODUCT_SALES_FILE = DASHBOARD_DIR / "ventas_productos.parquet"
SHOPS_FILE = CATALOGS_DIR / "tiendas.csv"
CATEGORIES_FILE = CATALOGS_DIR / "categorias.csv"
SUBCATEGORIES_FILE = CATALOGS_DIR / "subcategorias.csv"
PRODUCTS_FILE = CATALOGS_DIR / "productos.csv"
TYPICAL_VALUES_FILE = DATA_DIR / "valores_tipicos.json"

# -------------------------------------------------------------------- API
DEFAULT_API_URL = "http://127.0.0.1:8000"
SALES_API_URL = os.environ.get("SALES_API_URL", DEFAULT_API_URL).rstrip("/")
HEALTH_TIMEOUT_S = 2.0
HEALTH_CACHE_TTL_S = 15

# ------------------------------------------------------------------- menú
APP_TITLE = "Predict Future Sales"


@dataclass(frozen=True)
class MenuItem:
    """Sección del menú lateral.

    Attributes:
        key: Identificador interno.
        title: Nombre visible.
        icon: Ícono Material Symbols.
        description: Frase descriptiva de la sección.
        path: Archivo de la vista, relativo a ``app.py``.
    """

    key: str
    title: str
    icon: str
    description: str
    path: str


MENU = (
    MenuItem("dashboard", "Dashboard", ":material/monitoring:",
             "Analítica de las ventas históricas", "views/dashboard.py"),
    MenuItem("prediccion", "Predicción", ":material/query_stats:",
             "Estimación con el API para una o varias combinaciones "
             "tienda-producto", "views/prediccion.py"),
)

# ------------------------------------------------------------ calendario
FIRST_BLOCK = 0  # enero de 2013
LAST_BLOCK = 33  # octubre de 2015
FIRST_YEAR = 2013
MONTHS_ES = ("enero", "febrero", "marzo", "abril", "mayo", "junio",
             "julio", "agosto", "septiembre", "octubre", "noviembre",
             "diciembre")
MONTHS_SHORT_ES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago",
                   "sep", "oct", "nov", "dic")
DECEMBER = 12

# ------------------------------------------- nombres en español (negocio)
COLUMN_NAMES = {
    "date_block_num": "Mes (índice)",
    "fecha": "Mes",
    "anio": "Año",
    "mes": "Mes del año",
    "shop_id": "ID tienda",
    "tienda": "Tienda",
    "nombre_tienda": "Nombre de la tienda",
    "ciudad": "Ciudad",
    "tipo_tienda": "Tipo de tienda",
    "item_category_id": "ID subcategoría",
    "subcategoria": "Subcategoría",
    "categoria": "Categoría",
    "item_id": "ID producto",
    "producto": "Producto",
    "unidades": "Unidades vendidas",
    "ingresos": "Ingresos (RUB)",
    "transacciones": "Transacciones",
}

# ---------------------------------------------- hallazgos del EDA (fase 1)
FINDINGS = {
    "evolucion": (
        "Hallazgo del EDA: diciembre está un 57.9 % por encima de la "
        "tendencia. De enero a octubre, las unidades caen 17.2 % en 2014 y "
        "26.1 % en 2015, mientras los ingresos suben 10.5 % en 2014."),
    "tiendas": (
        "Hallazgo del EDA: las tiendas son muy heterogéneas. La 31 (Moskva) "
        "vende unas 5.8 veces la mediana y Moscú concentra el 33.3 % de "
        "los ingresos."),
    "categorias": (
        "Hallazgo del EDA: Videojuegos domina con el 36.6 % de las unidades "
        "y el 48.0 % de los ingresos. Consolas pesa 0.9 % en unidades pero "
        "15.5 % en ingresos."),
    "productos": (
        "Hallazgo del EDA: las ventas están concentradas. El 17.8 % de los "
        "productos genera el 80 % de las unidades, y los lanzamientos (GTA "
        "V, PS4, The Witcher 3) marcan los picos."),
    "heatmap": (
        "Hallazgo del EDA: Cine pierde peso (de 29.2 % de las unidades en "
        "2013 a 20.8 % en 2015) y Regalos lo gana (de 12.6 % a 19.4 %). "
        "Varias tiendas abren o cierran dentro del periodo."),
    "estacionalidad": (
        "Hallazgo del EDA: el pico de fin de año es el patrón estacional "
        "más fuerte; noviembre supera a octubre en los dos años con datos."),
}


# ----------------------------------------------------------------- paleta
@dataclass(frozen=True)
class Palette:
    """Colores de las gráficas para un modo (claro u oscuro).

    La serie principal (petróleo) y el acento (naranja) se validaron con
    el validador de paletas (bandas de luminosidad, croma, separación con
    daltonismo y contraste contra el fondo). El gris se reserva para el
    contexto, nunca para identificar una serie.

    Attributes:
        series: Color de la serie principal (azul petróleo).
        accent: Color de acento para resaltar (diciembres).
        context: Gris para marcas de contexto.
        muted_text: Texto secundario (notas en las gráficas).
    """

    series: str
    accent: str
    context: str
    muted_text: str


PALETTES = {
    "light": Palette(series="#007C99", accent="#D9731A",
                     context="#A9B4BA", muted_text="#55636B"),
    "dark": Palette(series="#22A0BA", accent="#E07B2E",
                    context="#4F5D65", muted_text="#9DABB3"),
}

# Gráficas
CHART_HEIGHT = 420
TOP_PRODUCTS = 10
PRODUCT_NAME_MAX = 48
