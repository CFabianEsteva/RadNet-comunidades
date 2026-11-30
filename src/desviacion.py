"""F5. Desviación persistente de cada estación respecto a su comunidad.

Para cada estación se compara su serie reducida con la mediana de las demás estaciones
de su comunidad, en ventanas móviles. Una estación se marca cuando su correlación queda
bajo un umbral durante varias ventanas seguidas. Opcionalmente se excluyen los días de lluvia.
"""
import warnings

import numpy as np
import pandas as pd

from . import config as C


def mediana_comunidad(S, etiquetas):
    """Matriz (fecha × estación) con la mediana diaria de las compañeras de comunidad (sin la propia).

    Si la comunidad tiene menos de 3 estaciones no hay con qué comparar y la columna queda vacía.
    """
    A = S.values
    M = np.full_like(A, np.nan, dtype=float)
    for j, est in enumerate(S.columns):
        mates = [k for k, e in enumerate(S.columns) if e != est and etiquetas.get(e) == etiquetas.get(est)]
        if len(mates) >= 2:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)     # días en que ninguna compañera tiene dato
                M[:, j] = np.nanmedian(A[:, mates], axis=1)
    return pd.DataFrame(M, index=S.index, columns=S.columns)


def correlaciones_ventana(S, M, lluvia=None, ventana=C.VENTANA_DIAS, paso=C.PASO_DIAS, min_dias=C.MIN_DIAS_VENTANA):
    """Correlación de cada estación con su mediana de comunidad en ventanas móviles.

    S, M   : DataFrames (fecha × estación)
    lluvia : DataFrame booleano (fecha × estación). Si se da, los días lluviosos se ignoran.
    Devuelve DataFrame (ventana × estación) indexado por la fecha central de la ventana.
    """
    A, B = S.values, M.values
    valido = ~np.isnan(A) & ~np.isnan(B)
    if lluvia is not None:
        valido &= ~lluvia.reindex(index=S.index, columns=S.columns).fillna(False).values
    filas, centros = [], []
    for ini in range(0, len(S) - ventana + 1, paso):
        a, b, v = A[ini:ini + ventana], B[ini:ini + ventana], valido[ini:ini + ventana]
        n = v.sum(axis=0)
        a0, b0 = np.where(v, a, 0.0), np.where(v, b, 0.0)
        with np.errstate(all="ignore"):
            ma, mb = a0.sum(0) / n, b0.sum(0) / n
            da, db = np.where(v, a - ma, 0.0), np.where(v, b - mb, 0.0)
            r = (da * db).sum(0) / np.sqrt((da ** 2).sum(0) * (db ** 2).sum(0))
        r[n < min_dias] = np.nan
        filas.append(r)
        centros.append(S.index[ini + ventana // 2])
    return pd.DataFrame(filas, index=pd.DatetimeIndex(centros, name="fecha"), columns=S.columns)


def marcar_desviaciones(Cv, percentil=C.PERCENTIL_UMBRAL, racha_min=C.RACHA_MIN, umbral=None):
    """Marca estaciones con racha de ventanas bajo el umbral.

    umbral=None: se usa el percentil `percentil` de todas las correlaciones de ventana de la red.
    Devuelve (tabla, umbral). La tabla tiene racha máxima, ventanas bajo el umbral, fechas de la
    racha más larga y la bandera `desviada`. `tipo` distingue un desvío **estructural** (bajo el
    umbral en más de 35 % de sus ventanas: la estación nunca se parece a su comunidad) de un
    **episodio** (desvío limitado a un periodo).
    """
    if umbral is None:
        umbral = float(np.nanpercentile(Cv.values, percentil))
    filas = []
    for est in Cv.columns:
        x = Cv[est].values
        bajo = np.where(np.isnan(x), False, x < umbral)
        mejor, ini_mejor, run, ini = 0, 0, 0, 0
        for i, b in enumerate(bajo):
            if b:
                if run == 0:
                    ini = i
                run += 1
                if run > mejor:
                    mejor, ini_mejor = run, ini
            else:
                run = 0
        fila = {"estacion": est, "racha_max": mejor, "ventanas_bajo_umbral": int(bajo.sum()),
                "ventanas_validas": int((~np.isnan(x)).sum()), "desviada": mejor >= racha_min}
        if mejor:
            fila["racha_inicio"] = Cv.index[ini_mejor]
            fila["racha_fin"] = Cv.index[ini_mejor + mejor - 1]
        filas.append(fila)
    t = pd.DataFrame(filas)
    t["fraccion_bajo"] = t["ventanas_bajo_umbral"] / t["ventanas_validas"].clip(lower=1)
    t["tipo"] = np.where(~t["desviada"], "", np.where(t["fraccion_bajo"] > 0.35, "estructural", "episodio"))
    return t, umbral
