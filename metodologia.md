# Metodología: comunidades de estaciones RadNet según su radiación gamma ambiental

Datos Masivos II · Lic. en Ciencia de Datos · Equipo: Esteva Gallegos Carlos Fabián, León Navarrete Adam Edmundo, Munive Ramírez Ibrahim

**Pregunta.** ¿Qué estaciones RadNet forman comunidades de comportamiento similar en su radiación gamma diaria, y cuáles se desvían de su comunidad de forma persistente sin que la precipitación lo explique?

**Idea en una línea.** Cada estación se resume en una serie diaria limpia (reducción de dimensionalidad), las estaciones se conectan según qué tan parecidas son esas series (grafo), se mide cuáles son centrales (PageRank), se agrupan (comunidades) y se busca quién se sale de su grupo.

---

## 0. Resumen del flujo

| Fase | Qué hace | Unidad del syllabus | Entra | Sale |
|---|---|---|---|---|
| F0 | Ingesta y limpieza | — | CSV horarios por estación | Tabla diaria por estación y canal |
| F1 | Reducción de dimensionalidad | 1.2 SVD, 1.3 PCA | Tabla diaria (días × 8 canales) | Serie diaria reducida por estación |
| F2 | Construcción del grafo | 5.1 Redes como grafos | Series reducidas | Matriz de similitud y grafo ponderado |
| F3 | Análisis de vínculos | 3.1 PageRank (+ 3.3 y 3.4 de apoyo) | Grafo ponderado | Ranking de centralidad |
| F4 | Comunidades | 5.3 Descubrimiento de comunidades | Grafo ponderado | Etiqueta de comunidad por estación |
| F5 | Desviación persistente e interpretación | 5.5 Similitud entre nodos | Series, comunidades, precipitación | Lista de estaciones anómalas |

Una regla de diseño: **un solo método por etapa** (PCA, correlación, k vecinos, PageRank, Louvain). No se duplican con variantes. La única excepción es la red dirigida de la F3, que se prueba solo si hace falta.

---

## 1. Datos de partida

- Carpeta: `datos/radnet/` (descargada con `descargar_radnet.py` desde la EPA).
  - `csv/<ESTADO_ciudad>/…_<año>.csv`: histórico por año.
  - `ytd/…_<año>.csv`: años que el ZIP no cubre (2025 y 2026 en curso).
  - `estaciones.csv`: catálogo con fecha de inicio de cada flujo.
- Cada fila es una hora (UTC) de una estación. Columnas:
  - `LOCATION_NAME`, `SAMPLE COLLECTION TIME`
  - `DOSE EQUIVALENT RATE (nSv/h)`: tasa de dosis; solo existe desde cierta fecha y viene vacía en años anteriores.
  - `GAMMA COUNT RATE R02 … R09 (CPM)`: ocho canales de conteo por rango de energía, en cuentas por minuto.
  - `STATUS` (en lo revisado, siempre `APPROVED`).
- **Alcance.** Hay **140 estaciones** descargadas (todas las de `estaciones.csv`), con datos hasta noviembre de 2026.
- **Calidad revisada en las 140:** ningún valor negativo en los canales gamma ni en la tasa de dosis. Los canales gamma vienen vacíos entre 0 % y 14 % de las lecturas según la estación (Kalispell 14 %, Yuma 11 %, Portsmouth 8 %; la mayoría menos de 3 %). La tasa de dosis está vacía entre 9 % y 100 % de las filas, por lo que no sirve como variable principal.
- Las fechas de inicio de gamma van de 2006 a 2018 (las más tardías: Portsmouth 2018, Kalispell 2017, Dodge City 2016, Fort Madison 2016). La **ventana común** es del 2018-10-01 al 2026-11-29 (2 982 días).
- **Precipitación:** no viene en los datos de RadNet. Se obtiene de Open-Meteo (reanálisis ERA5, mm por día UTC) para las coordenadas de cada ciudad, y se guarda en `datos/precipitacion/`. Es una aproximación: no es un pluviómetro en la estación.

---

## 2. Algoritmos

### 2.1 Reducción de dimensionalidad: PCA

Se usa **solo PCA**, implementado en `src/reduccion.py`.

- *En qué consiste:* encuentra ejes ortogonales que concentran la mayor varianza. Se obtiene de la descomposición en valores singulares (SVD) de la matriz centrada.
- *Por qué:* los 8 canales de una estación están muy correlacionados. La señal común cabe en pocas componentes y el resto es ruido de conteo. Además:
  - PCA centra los datos, así que la componente 1 captura lo que sube y baja día a día, que es lo que se correlaciona entre estaciones en la F2.
  - Da poco peso a los canales ruidosos (por ejemplo R09, de unas 46 CPM), porque casi no correlacionan con los demás.
  - Es determinista: no depende de una inicialización aleatoria, así que las comunidades no cambian por una semilla.
  - Es simple de validar: basta la varianza explicada por componente.
- *Preprocesamiento:* centrar y escalar cada canal (z-score por estación). La tasa de dosis (nSv/h) **no entra** en la reducción: es otra magnitud, empieza tarde y está vacía en muchas filas. Se conserva como variable de apoyo.
- *Dependencia:* `numpy`, `scikit-learn` (`PCA`).

**Por qué no NMF.** Las variables son tasas de conteo (CPM) y no hay valores negativos en las 140 estaciones revisadas, así que NMF sería viable. Se descartó por tres razones:
- No centra los datos, y su componente 1 tiende a capturar el nivel medio de cada canal y no la variación temporal.
- Ajusta también el ruido de los canales altos al minimizar el error de reconstrucción.
- Depende de la inicialización.

Su ventaja, componentes aditivos más fáciles de interpretar, no hace falta para una pregunta sobre comportamiento temporal.

**Cómo lo usamos.**
1. Para cada estación se arma la matriz diaria `X` de tamaño (días × 8 canales) y se le aplica z-score por canal.
2. Se ajusta PCA con `k` componentes. `k` se elige con la varianza explicada acumulada y el codo del gráfico, y se reporta por estación.
3. La **serie reducida** de la estación es el score diario de la componente 1 (y opcionalmente la 2). Las cargas de cada canal se guardan para describir qué representa la componente.

### 2.2 Análisis de vínculos: solo PageRank

- *En qué consiste:* asigna relevancia a cada nodo según la relevancia de sus vecinos. Equivale a un caminante aleatorio que sigue aristas y, con probabilidad `1 − α`, se teletransporta a un nodo al azar. El PageRank es la fracción de tiempo que pasa en cada nodo. Matemáticamente es el vector propio principal de la matriz de Google.
- *Por qué:* es lo que pide la metodología ("medir qué estaciones son centrales dentro de la red"). Una estación central se parece a muchas otras que a su vez son centrales. Una periférica es candidata a comportamiento atípico.
- *Cómo lo usamos:*
  1. Entra la matriz de adyacencia ponderada `W` del grafo de la F2.
  2. Se normaliza por filas para obtener la matriz de transición `P`.
  3. Se itera `r ← α·Pᵀ·r + (1 − α)/n` con α = 0.85 hasta que el cambio sea menor que 1e-8.
  4. Salida: un valor por estación y su ranking.
  5. Se **valida** contra `networkx.pagerank` (deben coincidir).

**Apoyo con 3.3 (pesado de vínculos).** Las aristas no valen todas lo mismo. El peso de cada arista es la similitud (correlación) entre las dos estaciones. Al normalizar `W` por filas, el caminante prefiere a los vecinos más parecidos. Sin pesos, todas las aristas serían iguales y se perdería información. Se usa en el paso 1 de arriba y no requiere código adicional.

**Apoyo con 3.4 (análisis espectral y caminatas aleatorias).** Se usa para dos cosas, ambas ya incluidas en el cálculo:
- *Interpretación:* el PageRank es la distribución estacionaria de la caminata aleatoria, y se calcula con el método de potencias (tema 1.1 del syllabus).
- *Diagnóstico:* se reporta el número de iteraciones hasta converger y el segundo valor propio de `P` (la brecha espectral). Una brecha pequeña anticipa una red con comunidades bien separadas, lo que conecta con la F4.

**Red dirigida: solo si hace falta.** La versión 1 es **no dirigida** (grafo simétrico). Hay una variante gratuita: si no se simetriza el grafo kNN de la F2, queda dirigido ("A apunta a B si B está entre los k más parecidos a A") y no cambia nada más del código (es un parámetro `dirigido=False`). Criterio para decidir:
- Se calcula PageRank no dirigido y se compara con la fuerza del nodo (suma de pesos de sus aristas) mediante correlación de Spearman.
- Si Spearman > 0.95, PageRank no aporta nada sobre contar aristas ponderadas, y se prueba la variante dirigida.
- Si la variante dirigida complica la interpretación o no cambia el ranking, **se elimina** y se queda la versión no dirigida.

**Dependencia:** `numpy`, `networkx` (solo para validar y para el grafo).

### 2.3 Grafos de redes: una técnica por etapa

| Etapa | Técnica única | Por qué esa |
|---|---|---|
| Similitud entre estaciones | Correlación de Pearson entre **anomalías diarias** de la serie reducida | Mide si dos estaciones suben y bajan juntas día a día, sin importar su nivel absoluto (que depende de altitud y geología) |
| Construcción de aristas | k vecinos más cercanos (k = 5) | No exige elegir un umbral global de correlación y evita nodos aislados |
| Detección de comunidades | Louvain | Se incluye en `networkx`, usa los pesos y no necesita fijar el número de grupos |
| Desviación de una estación | Correlación con la serie mediana de su comunidad, en ventanas móviles | Una sola medida, fácil de explicar |

**Anomalías diarias (decisión sobre el ciclo estacional).** La serie reducida de cada estación mezcla el ciclo anual, la deriva lenta de cada equipo y la variación de días a semanas. Se compararon tres versiones: la serie tal cual, la serie sin ciclo anual (regresión con 2 armónicos) y las **anomalías diarias** (la serie menos su media móvil centrada de 31 días). Se elige la que tiene mayor *contraste espacial* (correlación media entre estaciones a menos de 150 km menos la de estaciones a más de 2 000 km), porque el clima se parece entre ciudades cercanas y deja de parecerse con la distancia:

| Versión | Contraste espacial | Modularidad | Estabilidad (ARI) |
|---|---|---|---|
| Serie tal cual | 0.24 | 0.60 | 0.72 |
| Sin ciclo anual | 0.28 | 0.60 | 0.87 |
| **Anomalías diarias** | **0.56** | **0.73** | **0.91** |

**Construcción del grafo (F2).**
- Nodos: estaciones. Peso de arista: correlación (solo positivas, pues Louvain y PageRank necesitan pesos no negativos).
- Para cada estación se conservan sus k = 5 vecinos más parecidos. Para el grafo no dirigido se toma la unión de ambos sentidos.

**Comunidades con Louvain (F4).**
- *En qué consiste:* optimiza la **modularidad**, que mide cuántas aristas caen dentro de los grupos frente a lo esperado al azar. Primero mueve nodos entre grupos para subir la modularidad y luego colapsa cada grupo en un nodo, y repite.
- *Cómo lo usamos:* `louvain_communities(G, weight="weight", resolution=1.0, seed=…)`. Se reporta la modularidad final y la **estabilidad**: se corre con varias semillas y se mide la concordancia entre corridas (ARI). Si cambian mucho, se reduce `k` o se revisa la ventana temporal.
- Cada comunidad se describe con su serie mediana, sus estaciones y su ubicación geográfica.

---

## 3. Fases del proyecto

Cada fase tiene un notebook y un módulo en `src/`. El notebook solo llama funciones del módulo, muestra tablas y figuras, y guarda resultados. La lógica no vive en el notebook.

### F0. Ingesta y limpieza
- **Input:** `datos/radnet/csv/**` y `datos/radnet/ytd/**`, más `estaciones.csv`.
- **Qué hace:**
  1. Lee todos los años de cada estación y los concatena.
  2. Convierte `SAMPLE COLLECTION TIME` a fecha y hora y ordena.
  3. Conserva solo `STATUS == APPROVED`.
  4. Reporta vacíos y negativos por estación y canal.
  5. Recorta a la ventana común de fechas.
  6. Agrega a **diario con la mediana** (robusta a picos puntuales, día UTC). Exige al menos 18 horas válidas por día y descarta el resto.
- **Output:** `resultados/datos/diario.parquet` (columnas `estacion, fecha, R02…R09, horas`) y `resultados/tablas/calidad.csv`. Se excluyen las estaciones con menos del 60 % de días válidos (13 de 140), y quedan **127**.
- **Cómo lo usamos:** deja una base homogénea para todas las estaciones. Todo lo que sigue parte de este archivo y no de los CSV crudos.

### F1. Reducción de dimensionalidad
- **Input:** `resultados/datos/diario.parquet`.
- **Qué hace:** aplica z-score por canal y ajusta PCA por estación (sección 2.1).
- **Output:** `resultados/datos/series_c1.parquet` y `series_c2.parquet` (fecha × estación), `resultados/tablas/varianza_pca.csv` y `cargas_pca.csv`.
- **Cómo lo usamos:** cada estación pasa de 8 dimensiones a una o dos, sin el ruido de conteo. Ese es el insumo del grafo.

### F2. Construcción del grafo de similitud
- **Input:** `resultados/datos/series_c1.parquet`.
- **Qué hace:** compara las tres versiones de la serie (sección 2.3), calcula las anomalías diarias, la matriz de correlación (estaciones × estaciones), se queda con los k = 5 vecinos más parecidos de cada estación y construye el grafo.
- **Output:** `resultados/datos/correlaciones.csv`, `aristas.csv`, `grafo.graphml` y `series_grafo.parquet`; en `resultados/tablas`, la comparación de versiones y la sensibilidad a `k`. El grafo queda con 127 nodos, 421 vínculos, grado medio 6.6 y una sola componente conexa.
- **Cómo lo usamos:** convierte "series de tiempo" en "red". A partir de aquí las estaciones se relacionan entre sí y los métodos de grafos son aplicables.

### F3. Análisis de vínculos (PageRank)
- **Input:** `grafo.graphml`.
- **Qué hace:** PageRank ponderado con método de potencias (sección 2.2), validación contra `networkx`, diagnóstico espectral y comparación con la fuerza del nodo.
- **Output:** `resultados/tablas/pagerank.csv` (`estacion, pagerank, ranking, fuerza` y coordenadas) y `sensibilidad_alfa.csv`. Converge en 91 iteraciones y coincide con `networkx.pagerank` hasta 2e-12. El Spearman con la fuerza del nodo es 0.89 (< 0.95), así que **no se usa la red dirigida**.
- **Cómo lo usamos:** identifica estaciones centrales (representativas del comportamiento de la red) y periféricas (posibles anomalías). Los valores bajos entran como pista a la F5.

### F4. Comunidades
- **Input:** `grafo.graphml`.
- **Qué hace:** Louvain con semilla fija, modularidad, estabilidad entre semillas.
- **Output:** `resultados/tablas/comunidades.csv`, `perfil_comunidades.csv` y `sensibilidad_resolucion.csv`. Resultado: **7 comunidades**, modularidad 0.73, estabilidad ARI 0.89 entre 30 corridas.
- **Cómo lo usamos:** responde la primera mitad de la pregunta ("qué estaciones forman comunidades"). Se contrasta el resultado con la geografía: si las comunidades coinciden con regiones, es esperable. Si no coinciden, es un hallazgo.

### F5. Desviación persistente e interpretación
- **Input:** `resultados/datos/series_grafo.parquet`, `resultados/tablas/comunidades.csv` y `pagerank.csv`, y la precipitación diaria por estación (`datos/precipitacion/`).
- **Qué hace:**
  1. Para cada comunidad calcula la serie mediana (excluyendo a la estación evaluada).
  2. En ventanas móviles (por ejemplo, 90 días) mide la correlación de cada estación con la mediana de su comunidad.
  3. Marca "desviación" cuando esa correlación cae por debajo de un umbral: el percentil 5 de todas las correlaciones de ventana de la red.
  4. **Persistente** significa 6 o más ventanas consecutivas bajo el umbral (unos 165 días).
  5. Repite el cálculo ignorando los días lluviosos de cada estación (≥ 1 mm), para separar lo que la precipitación explica de lo que no.
  6. Clasifica cada desvío como **estructural** (bajo el umbral en más de 35 % de sus ventanas: la estación nunca se parece a su comunidad) o **episodio** (un periodo acotado).
- **Output:** `resultados/tablas/desviaciones.csv` (marcas con y sin control de lluvia, racha máxima, tipo, fechas de la racha, comunidad y PageRank) y las figuras de la F5.
- **Cómo lo usamos:** responde la segunda mitad de la pregunta. Una estación con PageRank bajo, desviada de forma persistente y sin lluvia que lo explique es el candidato a revisar.
- **Precipitación:** viene de Open-Meteo (ERA5) por coordenadas de ciudad, no de un pluviómetro en la estación (ver sección 1).
- **Limitaciones:** el umbral es relativo a la red (por construcción, el 5 % de las ventanas queda bajo él). Un desvío señala que la estación dejó de seguir a su comunidad, pero no su causa: puede ser un cambio de equipo, mantenimiento o un evento local, y no tenemos metadatos de los equipos.

---

## 4. Estructura del código

```
proyecto_final/
├── metodologia.md
├── requirements.txt
├── demo_metodologia.html          # demostración interactiva (datos simulados)
├── descargar_radnet.py            # descarga de RadNet (ya existía)
├── datos/
│   ├── radnet/                    # csv/, ytd/, zips/, estaciones.csv
│   ├── precipitacion/             # un CSV por estación (Open-Meteo)
│   └── auxiliares/                # coordenadas.csv, us-states.json (mapa)
├── notebooks/                     # un notebook por fase, con sus resultados ya ejecutados
│   ├── 01_ingesta_limpieza.ipynb
│   ├── 02_reduccion_dimensionalidad.ipynb
│   ├── 03_construccion_grafo.ipynb
│   ├── 04_pagerank.ipynb
│   ├── 05_comunidades.ipynb
│   └── 06_desviacion_persistente.ipynb
├── src/                           # lógica reutilizable
│   ├── config.py                  # rutas y todos los parámetros
│   ├── ingesta.py                 # F0: leer, limpiar, agregar a diario
│   ├── precipitacion.py           # coordenadas y precipitación (Open-Meteo)
│   ├── reduccion.py               # F1: PCA
│   ├── grafo.py                   # F2: anomalías diarias, correlación, kNN
│   ├── vinculos.py                # F3: PageRank por método de potencias
│   ├── comunidades.py             # F4: Louvain, modularidad, estabilidad
│   ├── desviacion.py              # F5: correlación en ventanas y rachas
│   └── viz.py                     # paleta IIMAS, mapa de EE. UU. y gráficas
└── resultados/
    ├── datos/                     # parquet y csv intermedios entre fases
    ├── tablas/                    # pagerank.csv, comunidades.csv, desviaciones.csv, etc.
    ├── figuras/                   # PNG a 300 dpi y SVG de cada figura
    └── RESUMEN.md                 # resultados y guía de figuras para la exposición
```

**Reglas del código.**
- Las fases se comunican **solo por archivos** en `resultados/datos/`. Cada notebook corre por separado si existe la salida de la fase anterior.
- Todos los parámetros están en `src/config.py`, no repartidos por los notebooks.
- Semilla fija para Louvain (PCA ya es determinista).
- Los notebooks solo llaman funciones de `src/`, muestran tablas y figuras, y guardan resultados.

**Cómo ejecutarlo.**
```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
# ejecutar los notebooks en orden 01 a 06 (Jupyter, o nbclient desde la terminal)
```
La descarga de coordenadas y precipitación (Open-Meteo) ocurre sola la primera vez que se corre el notebook 01 (coordenadas) y 06 (precipitación) y se guarda en `datos/`.

**Dependencias (`requirements.txt`).** `numpy`, `pandas`, `pyarrow`, `scipy`, `scikit-learn`, `networkx`, `matplotlib`, `requests`, `ipykernel`, `nbformat`, `nbclient`.

### `src/viz.py`: colores IIMAS y figuras

```python
IIMAS_AZUL, IIMAS_NARANJA = "#2B3E84", "#E55C25"   # iimasblue, iimasorange
FONDO, GRIS = "#FAFAFA", "#808080"                 # backcolour, codegray
```

- **Azul** para los elementos principales, **naranja** para lo que hay que mirar (estaciones desviadas, las más periféricas, el umbral) y **gris** para contexto.
- Las comunidades usan ocho colores derivados de la paleta (azul, naranja, sus tonos claros, gris, azul marino y naranja oscuro), **cada uno con una forma de marcador distinta**, para que se distingan aunque dos colores se parezcan o la figura se imprima en grises.
- **Resolución:** todas las figuras se guardan con `viz.guardar()` como PNG a **300 dpi** y como SVG (vectorial). Las figuras de lámina tienen proporción 16:9 (13.33 × 7.5 pulgadas, unos 4 000 px de ancho) con tipografía grande, para proyectar.
- Funciones principales: `aplicar_estilo()`, `guardar(fig, nombre)`, `titulo(fig, ...)`, `MapaUSA` (Albers con recuadros para Alaska, Hawái y Puerto Rico), `figura_mapa()`, `dibujar_red(...)` y `leyenda_comunidades(...)`.

---

## 5. Decisiones tomadas

| Tema | Decisión | Justificación |
|---|---|---|
| Estaciones | 127 de las 140 | Se excluyen las 13 con menos del 60 % de días válidos |
| Ventana de fechas | 2018-10-01 a 2026-11-29 | Empieza después de la estación de inicio más tardío; termina en el último día con precipitación |
| Día válido | Al menos 18 horas con los 8 canales | Evita medianas con pocas lecturas |
| Serie por estación | Componente 1 de PCA | Explica en promedio 69 % de la varianza |
| Serie para correlacionar | Anomalías diarias (serie menos media móvil de 31 días) | Mayor contraste espacial (sección 2.3) |
| Grafo | 5 vecinos más parecidos, no dirigido | Conexo, modularidad alta y estable (ver `sensibilidad_k.csv`) |
| Red dirigida | No | Spearman PageRank–fuerza = 0.89 < 0.95 |
| Comunidades | Louvain, resolución 1.0, mejor de 30 semillas | 7 comunidades, ARI 0.89 |
| Desvío | Percentil 5, 6 ventanas seguidas, ventanas de 90 días (paso 15) | Una racha de 6 ventanas cubre unos 165 días |
| Lluvia | Día con ≥ 1 mm (Open-Meteo, ERA5) | Aproximación; no hay pluviómetros en las estaciones |

## 6. Demostración interactiva

`demo_metodologia.html` (junto a este archivo) recorre las cinco fases con controles: las componentes de PCA, `k` del grafo, α de PageRank con un caminante aleatorio, la resolución de Louvain y el umbral de desvío con y sin días de lluvia. Usa **datos simulados** de 31 ciudades, con dos casos plantados (una estación con lluvia local prolongada y otra que se desacopla de su comunidad). Sirve para explicar el método en la presentación y no es un resultado. Los resultados reales salen de los notebooks.

## 7. Cómo se conecta con el syllabus

| Etapa del proyecto | Tema del syllabus |
|---|---|
| Reducir canales y quitar ruido | 1.2 SVD, 1.3 PCA |
| PageRank por método de potencias | 1.1 Método de potencias, 3.1 PageRank |
| Pesos en las aristas | 3.3 Algoritmos de pesado de vínculos |
| Distribución estacionaria y brecha espectral | 3.4 Análisis espectral y caminatas aleatorias |
| Estaciones como grafo | 5.1 Redes sociales como grafos |
| Agrupar estaciones | 5.2 Agrupamiento en grafos, 5.3 Descubrimiento de comunidades |
| Qué tan parecida es una estación a su comunidad | 5.5 Similitud entre nodos |
