# Comunidades de estaciones RadNet según su radiación gamma ambiental

Proyecto final de **Datos Masivos II** · Licenciatura en Ciencia de Datos

**Equipo:** Esteva Gallegos Carlos Fabián · León Navarrete Adam Edmundo · Munive Ramírez Ibrahim

## Pregunta

> ¿Qué estaciones RadNet forman comunidades de comportamiento similar en su radiación gamma diaria, y cuáles se desvían de su comunidad de forma persistente sin que la precipitación lo explique?

[RadNet](https://www.epa.gov/radnet) es la red de monitoreo de radiación ambiental de la EPA (Estados Unidos). Cada estación reporta, cada hora, conteos de radiación gamma en ocho rangos de energía.

## Idea en una línea

Cada estación se resume en una serie diaria limpia (PCA), las estaciones se conectan según qué tan parecidas son esas series (grafo kNN), se mide cuáles son centrales (PageRank), se agrupan (Louvain) y se busca cuáles se salen de su grupo y no por la lluvia.

```
CSV horarios ─► F0 diario ─► F1 PCA ─► F2 grafo ─► F3 PageRank ─► F4 Louvain ─► F5 desvío persistente
```

## Resultados principales

| | |
|---|---|
| Estaciones analizadas | 127 de 140 (13 excluidas por tener menos del 60 % de días válidos) |
| Ventana de análisis | 2018-10-01 a 2026-11-29 (2 982 días) |
| PCA | La componente 1 explica en promedio 69 % de la varianza de los 8 canales |
| Grafo | 127 nodos, 421 vínculos, una sola componente conexa |
| Comunidades | **7** (modularidad 0.73, estabilidad ARI 0.89 en 30 corridas) |
| Más centrales | Madison (WI), San Bernardino County (CA), Idaho Falls (ID), Toledo (OH), Columbia (SC) |
| Desvíos persistentes | **23 estaciones**: 6 estructurales y 17 episodios, con control de lluvia |

Las comunidades siguen la geografía y el clima, no las divisiones administrativas: Sureste, Suroeste y California, Noreste, Valle de Ohio, Texas y planicies, Grandes Lagos, y Noroeste y Rocosas. Las estaciones de Alaska y Hawái no tienen vecinas cercanas y se desvían de forma estructural.

La lluvia explica pocos desvíos: de 27 estaciones marcadas en alguna versión, 20 siguen marcadas con y sin control de lluvia.

Detalle, límites del análisis y guía de figuras en [resultados/RESUMEN.md](resultados/RESUMEN.md).

## Metodología

Un solo método por etapa:

| Fase | Técnica | Módulo | Notebook |
|---|---|---|---|
| F0 Ingesta y limpieza | Mediana diaria, mínimo 18 h válidas por día | `src/ingesta.py` | `01_ingesta_limpieza` |
| F1 Reducción de dimensionalidad | PCA por estación (z-score por canal) | `src/reduccion.py` | `02_reduccion_dimensionalidad` |
| F2 Grafo de similitud | Correlación de anomalías diarias, k = 5 vecinos | `src/grafo.py` | `03_construccion_grafo` |
| F3 Análisis de vínculos | PageRank por método de potencias (α = 0.85) | `src/vinculos.py` | `04_pagerank` |
| F4 Comunidades | Louvain, mejor de 30 semillas | `src/comunidades.py` | `05_comunidades` |
| F5 Desviación persistente | Correlación con la mediana de la comunidad en ventanas de 90 días | `src/desviacion.py` | `06_desviacion_persistente` |

La justificación de cada decisión, los parámetros y las alternativas descartadas (por ejemplo NMF y la red dirigida) están en [metodologia.md](metodologia.md).

## Estructura del repositorio

```
├── metodologia.md                  # diseño y decisiones
├── demo_metodologia.html           # demostración interactiva con datos simulados
├── presentacion_proyecto_datosmasivosII.pdf
├── descargar_radnet.py             # descarga de RadNet desde la EPA
├── requirements.txt
├── datos/
│   ├── radnet/estaciones.csv       # catálogo (los CSV crudos no se versionan)
│   ├── precipitacion/              # un CSV por estación (Open-Meteo, ERA5)
│   └── auxiliares/                 # coordenadas y mapa de EE. UU.
├── src/                            # lógica reutilizable; todos los parámetros en config.py
├── notebooks/                      # un notebook por fase, ya ejecutados
└── resultados/
    ├── datos/                      # parquet y csv intermedios entre fases
    ├── tablas/                     # pagerank, comunidades, desviaciones, etc.
    ├── figuras/                    # PNG a 300 dpi y SVG
    └── RESUMEN.md
```

## Cómo reproducirlo

Requiere Python 3.11 o superior.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 1. Descargar los datos crudos de RadNet (~2 GB, no incluidos en el repositorio)
python descargar_radnet.py

# 2. Ejecutar los notebooks en orden, del 01 al 06 (Jupyter o nbclient)
jupyter nbconvert --to notebook --execute --inplace notebooks/0*.ipynb
```

- Las fases se comunican solo por archivos en `resultados/datos/`, así que cada notebook corre por separado si existe la salida de la fase anterior.
- Las coordenadas y la precipitación se descargan solas de Open-Meteo la primera vez que se ejecutan los notebooks 01 y 06, y se guardan en `datos/`.
- El repositorio ya incluye los resultados intermedios y finales, así que se pueden revisar los notebooks y las figuras sin volver a descargar nada.

## Límites

- La precipitación es una aproximación (reanálisis ERA5 en el centro de cada ciudad), no un pluviómetro en la estación.
- El umbral de desvío es relativo a la red (percentil 5), por lo que siempre habrá estaciones en la cola. Lo que se interpreta es la persistencia.
- Un desvío no dice su causa: puede ser un cambio de equipo, mantenimiento o un evento local. No hay metadatos de los equipos.
- Centralidad y desvío se calculan con la misma similitud, así que no son independientes.

## Datos

- **Radiación gamma:** [EPA RadNet, Near-Real-Time Air Monitoring](https://www.epa.gov/radnet/radnet-csv-file-downloads). Conteos horarios por rango de energía (canales R02 a R09, en CPM).
- **Precipitación:** [Open-Meteo](https://open-meteo.com/) (reanálisis ERA5), mm por día UTC.
