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
METADATA_FILE = FEATURE_STORE_DIR / "metadata.json"
VERIFICATION_PAIRS_FILE = FEATURE_STORE_DIR / "verificacion_pares.parquet"

# -------------------------------------------------------------------- API
DEFAULT_API_URL = "http://127.0.0.1:8000"
SALES_API_URL = os.environ.get("SALES_API_URL", DEFAULT_API_URL).rstrip("/")
HEALTH_TIMEOUT_S = 2.0
HEALTH_CACHE_TTL_S = 15
# Tiempo máximo de espera de /predict_one_row y /predict_multiple_rows
PREDICT_TIMEOUT_S = float(os.environ.get("SALES_API_TIMEOUT", "10"))
API_START_COMMAND = "uvicorn app.main:app --port 8000"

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
        "Diciembre está un 57.9 % por encima de la "
        "tendencia. De enero a octubre, las unidades caen 17.2 % en 2014 y "
        "26.1 % en 2015, mientras los ingresos suben 10.5 % en 2014."),
    "tiendas": (
        "Las tiendas son muy heterogéneas. La 31 (Moskva) "
        "vende unas 5.8 veces la mediana y Moscú concentra el 33.3 % de "
        "los ingresos."),
    "categorias": (
        "Videojuegos domina con el 36.6 % de las unidades "
        "y el 48.0 % de los ingresos. Consolas pesa 0.9 % en unidades pero "
        "15.5 % en ingresos."),
    "productos": (
        "Las ventas están concentradas. El 17.8 % de los "
        "productos genera el 80 % de las unidades, y los lanzamientos (GTA "
        "V, PS4, The Witcher 3) marcan los picos."),
    "heatmap": (
        "Cine pierde peso (de 29.2 % de las unidades en "
        "2013 a 20.8 % en 2015) y Regalos lo gana (de 12.6 % a 19.4 %). "
        "Varias tiendas abren o cierran dentro del periodo."),
    "estacionalidad": (
        "El pico de fin de año es el patrón estacional "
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


# ------------------------------------------------------------- predicción
# Mes que se predice: noviembre de 2015, el mes de la competencia y el
# único que cubre el feature store.
PREDICTION_BLOCK = 34
PREDICTION_MONTH_LABEL = "noviembre de 2015"
NA_CODE = "NA"
MIN_PAIRS = 1
MAX_PAIRS = 8
PAIR_SALES_MAX = 20.0
HISTORY_MONTHS = 12

# Columnas que el API recibe como enteros (tipos estrictos)
INTEGER_FEATURES = ("item_age", "shop_age", "month", "shop_id",
                    "item_category_id")


@dataclass(frozen=True)
class FeatureSpec:
    """Cómo se muestra y edita una variable del modelo.

    Attributes:
        name: Nombre de la columna en el API.
        label: Nombre visible en español.
        kind: ``conteo`` (campo numérico con flechas), ``continua``
            (slider en el formulario de un par) o ``fija``.
        nullable: Si admite "No disponible" (null en el API).
        help: Explicación breve.
    """

    name: str
    label: str
    kind: str
    nullable: bool
    help: str


def _lag(base: str, k: int, label: str, kind: str, nullable: bool,
         help_text: str) -> FeatureSpec:
    return FeatureSpec(f"{base}_lag_{k}", label.format(k=k), kind, nullable,
                       help_text.format(k=k))


PAIR_HELP = ("Unidades vendidas del par hace {k} mes(es), recortadas a "
             "[0, 20]. No disponible si la tienda o el producto no "
             "vendieron nada ese mes.")
FEATURE_SECTIONS: dict[str, tuple[FeatureSpec, ...]] = {
    "Mes a predecir": (
        FeatureSpec("month", "Mes del año", "fija", False,
                    "Mes que se predice: noviembre (11)."),
    ),
    "Historial de ventas del par": (
        *(_lag("pair", k, "Ventas del par hace {k} mes(es)", "conteo",
               True, PAIR_HELP) for k in (1, 2, 3, 6, 12)),
        FeatureSpec("months_since_last_sale",
                    "Meses desde la última venta", "conteo", True,
                    "Meses entre la última venta del par y noviembre de "
                    "2015. No disponible si el par nunca vendió."),
    ),
    "Historial del producto y la categoría": (
        *(_lag("item", k, "Media del producto hace {k} mes(es)", "continua",
               True, "Unidades promedio por tienda del producto hace {k} "
               "mes(es). No disponible si no vendió ese mes.")
          for k in (1, 2, 3)),
        *(_lag("shop", k, "Media de la tienda hace {k} mes(es)", "continua",
               True, "Unidades promedio por producto de la tienda hace {k} "
               "mes(es). No disponible si no vendió ese mes.")
          for k in (1, 12)),
        *(_lag("cat", k, "Media de la categoría hace {k} mes(es)",
               "continua", False, "Unidades promedio por par de la "
               "categoría principal hace {k} mes(es).")
          for k in (1, 12)),
        *(_lag("shopcat", k, "Media tienda-categoría hace {k} mes(es)",
               "continua", True, "Unidades promedio por producto de la "
               "tienda en la categoría hace {k} mes(es). No disponible si "
               "no hubo ventas.")
          for k in (1, 12)),
    ),
    "Precio y antigüedad": (
        FeatureSpec("item_price_mean", "Precio medio en RUB", "continua",
                    True, "Precio medio histórico del producto, mayor que "
                    "0. No disponible si nunca se vendió."),
        FeatureSpec("item_age", "Antigüedad del producto en meses", "conteo",
                    False, "Meses desde la primera venta del producto (0 "
                    "si es nuevo)."),
        FeatureSpec("shop_age", "Antigüedad de la tienda en meses", "conteo",
                    False, "Meses desde la primera venta de la tienda (0 "
                    "si es nueva)."),
    ),
}
FEATURE_SPECS: dict[str, FeatureSpec] = {
    spec.name: spec for specs in FEATURE_SECTIONS.values() for spec in specs}
# Variables que se recalculan desde el historial al elegir tienda y
# producto (todas menos el mes)
HISTORY_FEATURES = tuple(name for name, spec in FEATURE_SPECS.items()
                         if spec.kind != "fija")
