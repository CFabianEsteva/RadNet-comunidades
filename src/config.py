"""Configuración única del proyecto: rutas y parámetros de todas las fases.

Todos los parámetros que afectan los resultados viven aquí, para que ningún notebook
tenga números "escondidos".
"""
from pathlib import Path

# ----------------------------------------------------------------------------- rutas
RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos" / "radnet"
AUX = RAIZ / "datos" / "auxiliares"
PRECIP = RAIZ / "datos" / "precipitacion"
RES = RAIZ / "resultados"
RES_DATOS = RES / "datos"
RES_FIG = RES / "figuras"
RES_TAB = RES / "tablas"
for _d in (AUX, PRECIP, RES_DATOS, RES_FIG, RES_TAB):
    _d.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------------- F0: ingesta
CANALES_CRUDOS = [f"GAMMA COUNT RATE R0{i} (CPM)" for i in range(2, 10)]
CANALES = [f"R0{i}" for i in range(2, 10)]
# Ventana común: la estación de inicio más tardío (Portsmouth, NH) empieza el 2018-09-12.
VENTANA_INICIO = "2018-10-01"
VENTANA_FIN = "2026-11-29"          # último día UTC completo con datos de precipitación
MIN_HORAS_DIA = 18                  # horas válidas (8 canales presentes) para aceptar un día
MIN_COBERTURA = 0.60                # fracción mínima de días válidos para conservar la estación

# ----------------------------------------------------------------------------- F1: PCA
K_COMPONENTES = 3                   # componentes que se calculan; la serie reducida es la 1

# ----------------------------------------------------------------------------- F2: grafo
K_VECINOS = 5
MIN_DIAS_PAR = 365                  # días en común mínimos para correlacionar un par
VENTANA_SUAVIZADO = 31              # días de la media móvil que se resta para obtener las anomalías diarias

# ----------------------------------------------------------------------------- F3: PageRank
ALFA = 0.85
TOL = 1e-10

# ----------------------------------------------------------------------------- F4: comunidades
RESOLUCION = 1.0
SEMILLA = 42
N_SEMILLAS = 30

# ----------------------------------------------------------------------------- F5: desviación
VENTANA_DIAS = 90
PASO_DIAS = 15
PERCENTIL_UMBRAL = 5                # umbral = percentil más bajo de todas las correlaciones de ventana
RACHA_MIN = 6                       # ventanas consecutivas bajo el umbral (6 ventanas = 165 días)
LLUVIA_MM = 1.0                     # un día con precipitación >= LLUVIA_MM se considera lluvioso
MIN_DIAS_VENTANA = 30               # días válidos mínimos dentro de una ventana

# ----------------------------------------------------------------------------- figuras
DPI = 300                           # resolución de los PNG (para proyectar o imprimir)
