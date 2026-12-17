# Predict Future Sales Web App

Web app en Streamlit para explorar las ventas históricas de 1C Company
(enero 2013 a octubre 2015) y, en la siguiente etapa, estimar las ventas
del mes siguiente con el
[API de predicción](https://github.com/LuisCruz1996/predict_future_sales_api).

- **Dashboard**: analítica de las ventas históricas, con filtros, KPIs,
  cinco gráficas de Plotly y la tabla filtrada en CSV. Funciona **sin el
  API**: solo usa los archivos agregados de `data/`.
- **Predicción**: página provisional ("En construcción").

La web app nunca carga el modelo: para predecir siempre llamará al API.

## Instalación

Requiere Python 3.11. Con conda:

```bash
conda create -n env_future_sales_webapp -c conda-forge python=3.11 pip
conda activate env_future_sales_webapp
pip install -r requirements.txt
```

`requirements.txt` fija todas las versiones (`paquete==x.y.z`); pytest y
ruff están en la sección de desarrollo.

## Ejecución

```bash
streamlit run app.py
```

La app se abre en <http://localhost:8501> (puerto definido en
`.streamlit/config.toml`).

### URL del API

La dirección del API se lee de la variable de entorno `SALES_API_URL`
(por defecto `http://127.0.0.1:8000`):

```bash
# Linux / macOS
SALES_API_URL=http://mi-servidor:8000 streamlit run app.py
```

```powershell
# Windows PowerShell
$env:SALES_API_URL = "http://mi-servidor:8000"; streamlit run app.py
```

La barra lateral muestra el estado del API: consulta `/health` con un
tiempo de espera de 2 s (resultado cacheado 15 s). Si no responde,
muestra "API no disponible" y el Dashboard sigue funcionando.

## Estructura

```text
app.py                  Punto de entrada: navegación y menú lateral
.streamlit/config.toml  Puerto y temas claro y oscuro
core/config.py          Rutas, SALES_API_URL, menú, nombres de columnas,
                        hallazgos del EDA y paletas de las gráficas
services/data.py        Carga (st.cache_data), filtros, agregaciones y KPIs
services/api.py         Consulta del estado del API (/health)
components/menu.py      Tarjetas de navegación y estado del API
components/filtros.py   Fila de filtros del dashboard
components/kpis.py      Fila de KPIs
components/graficas.py  Figuras de Plotly adaptadas al tema
components/formularios.py  Formularios de la vista Predicción (pendiente)
views/dashboard.py      Vista Dashboard
views/prediccion.py     Vista Predicción (provisional)
data/                   Archivos agregados y ligeros (ver abajo)
tests/                  Pruebas con pytest
```

Regla de capas: `views/` arma la pantalla, `components/` dibuja piezas
reutilizables, `services/` obtiene datos sin dibujar nada y `core/` guarda
la configuración.

## Datos (`data/`)

Son archivos agregados (unos 11 MB) generados en el repositorio de
investigación. **No incluyen los datos crudos** (`sales_train.csv` ni nada
de `data/raw`).

| Carpeta | Contenido |
|---|---|
| `dashboard/` | Ventas por mes, tienda y subcategoría; ventas por mes, tienda y producto; top de productos por mes |
| `catalogos/` | Tiendas, categorías, subcategorías y productos (nombres originales en ruso y traducciones al español) |
| `feature_store/` | Insumos para armar las variables del modelo en la vista Predicción |
| `valores_tipicos.json` | Valores típicos de referencia para la predicción |

Para regenerarlos, en el repositorio de investigación
(`predict_future_sales`, entorno `env_future_sales`):

```bash
python -m predict_future_sales.export
```

y copiar el contenido de `exports/webapp/` en `data/`.

## Dashboard

- **Filtros** (en una fila): tienda (`ID – nombre`), categoría principal,
  subcategoría y rango de fechas por mes (ene 2013 a oct 2015) o por año.
  Una selección vacía significa "todas". El botón *Restablecer filtros*
  vuelve al total.
- **KPIs**: unidades vendidas, ingresos (RUB), promedio mensual de
  unidades, tienda líder y producto líder (nombre en ruso con su ID; el
  nombre completo está en la ayuda del KPI).
- **Gráficas**, una por fila: evolución mensual (unidades e ingresos en
  dos paneles, con los diciembres resaltados), ventas por tienda, ventas
  por categoría y top 10 de productos, heatmap de unidades por tienda o
  categoría y mes, y estacionalidad por mes del año. Debajo de cada una
  hay una línea con el hallazgo del EDA que la respalda.
- **Datos filtrados**: tabla con columnas en español y descarga en CSV.

### Variación de los KPIs

Con algún filtro activo, cada KPI muestra su variación porcentual contra
el mismo KPI **sin filtros** (todas las tiendas, categorías y meses):

```text
variación (%) = (valor con filtros − valor sin filtros) / valor sin filtros × 100
```

- Unidades, ingresos y promedio mensual: se compara el valor filtrado con
  el total. El promedio mensual divide las unidades entre el número de
  meses del rango, así que no depende de la longitud del periodo.
- Tienda y producto líder: se comparan las unidades del líder con filtros
  con las unidades del líder sin filtros (tienda 31 y producto 20949).

La variación se muestra en gris: es una comparación, no un resultado
bueno o malo.

### Tema y gráficas

La paleta es sobria: azul petróleo para los datos, gris para los
elementos de contexto y naranja como acento (diciembre). Los colores se
validaron por contraste y por distinción con daltonismo contra el fondo
de cada tema.

- `.streamlit/config.toml` define un tema claro y uno oscuro; el usuario
  los cambia desde *Settings*.
- Las gráficas usan `st.plotly_chart(..., theme="streamlit")`, así que
  fondo, texto y rejilla siguen al tema activo.
- Los colores de las series salen de `st.context.theme.type`
  (`core/config.py`, `PALETTES`) y el heatmap usa la escala secuencial de
  cada tema (`chartSequentialColors`).
- No hay gráficas de doble eje: dos medidas se muestran en dos paneles.

## Pruebas y estilo

```bash
pytest
ruff check .
```

- `tests/test_data.py`: filtros, agregaciones y KPIs de `services/data.py`.
- `tests/test_dashboard.py`: prueba de humo del Dashboard con `AppTest`.

## Licencia

MIT. Ver [LICENSE](LICENSE).
