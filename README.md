# Predict Future Sales Web App

## Entregables del Proyecto 3

| Entregable | Repositorio |
|---|---|
| API de predicción (FastAPI) | [predict_future_sales_api](https://github.com/LuisCruz1996/predict_future_sales_api) |
| Web app con dashboard y predicción (Streamlit) | [predict_future_sales_webapp](https://github.com/LuisCruz1996/predict_future_sales_webapp) |
| Evidencia de funcionamiento | [Capturas](#evidencia-de-funcionamiento) |

Web app en Streamlit para explorar las ventas históricas de 1C Company
(enero 2013 a octubre 2015) y estimar las ventas de noviembre de 2015 con
el [API de predicción](https://github.com/LuisCruz1996/predict_future_sales_api).

- **Dashboard**: analítica de las ventas históricas, con filtros, KPIs,
  cinco gráficas de Plotly y la tabla filtrada en CSV. Funciona **sin el
  API**: solo usa los archivos agregados de `data/`.
- **Predicción**: estimación de las ventas de uno o varios pares
  tienda-producto llamando al API.

La web app nunca carga el modelo: arma las variables de entrada con el
feature store local y para predecir siempre llama al API.

## Evidencia de funcionamiento

### Dashboard en tema oscuro

![Dashboard en tema oscuro](docs/evidencias/01_dashboard.png)

El Dashboard carga sin filtros con los KPIs del total y la evolución mensual
con los diciembres resaltados; el indicador lateral muestra el API
disponible.

### Dashboard con filtros en tema claro

![Dashboard con filtros en tema claro](docs/evidencias/02_dashboard_filtros.png)

Con categoría y subcategoría filtradas, cada KPI muestra su variación contra
el total; el menú de Streamlit muestra el cambio entre tema claro y oscuro.

### Predicción de una combinación

![Modal con la predicción de un par](docs/evidencias/03_modal_un_par.png)

`/predict_one_row` responde y el modal muestra las unidades estimadas, la
fecha y hora en formato dd/mm/aaaa - HH:mm:ss, el UUID y las ventas del par
en los últimos 12 meses.

### Predicción de varias combinaciones

![Modal con la predicción de varios pares](docs/evidencias/04_modal_varios_pares.png)

La matriz de 4 pares se envía a `/predict_multiple_rows` y el modal muestra
una tabla con par, tienda, producto, predicción, fecha y UUID.

### Documentación del API (Swagger)

![Swagger del API](docs/evidencias/05_swagger.png)

Desde `/docs`, el API responde 200 a `/predict_one_row` con el UUID, la
predicción y la fecha.

### API no disponible

![Mensaje con el API apagado](docs/evidencias/06_api_no_disponible.png)

Con el API detenido, Predecir muestra un mensaje claro con el comando para
levantarlo y la app no se rompe. El indicador lateral se actualiza en
hasta 15 s porque el estado de `/health` se guarda en caché.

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

### Levantar el API y la web app juntos

La vista Predicción necesita el API; el Dashboard no. En dos terminales:

```bash
# Terminal 1: API (repositorio predict_future_sales_api, puerto 8000)
conda activate env_future_sales_api
uvicorn app.main:app --port 8000

# Terminal 2: web app (este repositorio, puerto 8501)
conda activate env_future_sales_webapp
streamlit run app.py
```

El indicador de la barra lateral pasa a "API disponible" en unos
segundos (el estado se consulta cada 15 s).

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

El tiempo de espera de las predicciones es de 10 s
(`PREDICT_TIMEOUT_S` en `core/config.py`); puede cambiarse con la
variable de entorno `SALES_API_TIMEOUT`.

## Estructura

```text
app.py                  Punto de entrada: navegación y menú lateral
.streamlit/config.toml  Puerto y temas claro y oscuro
core/config.py          Rutas, SALES_API_URL, menú, nombres de columnas,
                        hallazgos del EDA y paletas de las gráficas
services/data.py        Carga (st.cache_data), filtros, agregaciones y KPIs
services/features.py    Variables del modelo desde el feature store,
                        valores típicos y validaciones de coherencia
services/api.py         Cliente del API (/health, /predict_one_row,
                        /predict_multiple_rows) con excepciones propias
components/menu.py      Tarjetas de navegación y estado del API
components/filtros.py   Fila de filtros del dashboard
components/kpis.py      Fila de KPIs
components/graficas.py  Figuras de Plotly adaptadas al tema
components/formularios.py  Formularios de un par y matriz de pares
components/resultados.py   Modales de resultados y mensajes de error
views/dashboard.py      Vista Dashboard
views/prediccion.py     Vista Predicción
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
| `feature_store/` | Insumos para armar las variables del modelo en la vista Predicción; `verificacion_pares.parquet` guarda 1,000 pares con sus variables esperadas (para las pruebas) |
| `valores_tipicos.json` | Mediana y rango observado de las numéricas y moda de las categóricas (valores iniciales de la predicción) |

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

## Predicción

### Decisiones

- **Mes a predecir fijo: noviembre de 2015** (`date_block_num` 34). Es
  el mes de la competencia y el único que cubre el feature store.
- **Historial automático**: al elegir tienda y producto, las variables
  de historial (ventas del par, medias del producto, la tienda y la
  categoría, meses desde la última venta, precio y antigüedad) se
  calculan con `services/features.py`, con las mismas reglas de
  `metadata.json` que `build_feature_frame`. El usuario puede ajustarlas
  para simular escenarios y volver a los valores reales con el botón
  **Restablecer desde el historial**.
- **Combinación típica**: sin producto elegido, el formulario usa los
  valores de `valores_tipicos.json` (mediana de las numéricas, tienda y
  subcategoría más frecuentes).

### Una combinación

Formulario con secciones plegables: Tienda y producto, Mes a predecir,
Historial de ventas del par, Historial del producto y la categoría, y
Precio y antigüedad.

- Tienda y producto: listas desplegables con búsqueda que muestran
  `ID – nombre` y envían el ID. La categoría solo filtra la lista de
  productos.
- Ventas, meses y antigüedades: campo numérico con flechas. Medias y
  precio: slider en el rango observado (entrenamiento y feature store).
- Las variables que admiten null tienen la casilla **No disponible**: se
  guardan con el código `"NA"` y se envían como `null`.
- **Predecir** llama a `/predict_one_row` y abre un modal con las
  unidades estimadas, la fecha y hora (`dd/mm/aaaa - HH:mm:ss`), el UUID
  y una mini gráfica con las ventas del par en los últimos 12 meses.

### Varias combinaciones

Matriz en la que cada fila es una variable y cada columna un par
(`Par 1`, `Par 2`...), con las mismas secciones. Las continuas usan campo
numérico. Los botones **+** y **−** agregan un par típico al final o
quitan el último (de 1 a 8 pares). **Predecir n pares** llama a
`/predict_multiple_rows` y abre un modal con una tabla: par, tienda,
producto, predicción, fecha, UUID y el error de la fila, si lo hay.

### Validaciones de coherencia

El API valida tipos, pero no la coherencia entre variables. La web app:

- Deriva la categoría y la subcategoría del producto, y la ciudad y el
  tipo de la tienda (no se editan por separado).
- Ofrece por defecto solo las tiendas activas en octubre de 2015, con
  una casilla para mostrar todas y un aviso si se elige una cerrada.
- Exige que los meses desde la última venta sean coherentes con las
  ventas del par: si hubo ventas hace `k` meses, valen como máximo el
  menor de esos `k` (si el lag 1 es mayor que 0, valen 1).
- Exige que las antigüedades del producto y la tienda no sean menores
  que los meses desde la última venta.
- Limita las ventas a [0, 20] y el precio a valores mayores que 0.

Si hay una combinación imposible, muestra el motivo, bloquea el botón
Predecir y ofrece **Corregir automáticamente**.

### Errores del API

Cada falla tiene un mensaje en español y ninguna rompe la app:

| Falla | Mensaje |
|---|---|
| Sin conexión | API no disponible, con el comando para levantarlo |
| Tiempo agotado | El API no respondió en el tiempo de espera |
| 422 | El API rechazó los datos, con el motivo de cada columna |
| 500 / 503 | Error interno del API o modelo no cargado |

## Pruebas y estilo

```bash
pytest
ruff check .
```

- `tests/test_data.py`: filtros, agregaciones y KPIs de `services/data.py`.
- `tests/test_dashboard.py`: prueba de humo del Dashboard con `AppTest`.
- `tests/test_features.py`: reproduce las 21 variables de los 1,000 pares
  de verificación y prueba las validaciones de coherencia.
- `tests/test_api.py`: cliente del API con respuestas simuladas
  (conexión rechazada, tiempo agotado, 422, 500 y 503) y conversión de
  tipos.
- `tests/test_prediccion.py`: prueba de humo de la vista Predicción con
  el API apagado.

## Licencia

MIT. Ver [LICENSE](LICENSE).
