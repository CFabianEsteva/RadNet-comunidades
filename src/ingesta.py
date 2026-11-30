"""F0. Ingesta y limpieza: de los CSV horarios de RadNet a una tabla diaria por estación."""
import re
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import config as C

COL_TIEMPO = "SAMPLE COLLECTION TIME"


def catalogo():
    """Catálogo de estaciones con su identificador (ESTADO_ciudad), igual al nombre de su carpeta."""
    df = pd.read_csv(C.DATOS / "estaciones.csv")
    df["estacion"] = df["estado"] + "_" + df["ciudad"].str.lower().map(lambda s: re.sub(r"[^a-z0-9]+", "_", s).strip("_"))
    df["gamma_inicio"] = pd.to_datetime(df["gamma_inicio"], format="%B %d, %Y")
    return df[["estacion", "estado", "ciudad", "gamma_inicio"]]


def _archivos(estacion):
    """CSV históricos y del año en curso de una estación, de 2018 en adelante."""
    inicio = pd.Timestamp(C.VENTANA_INICIO).year
    fs = list((C.DATOS / "csv" / estacion).glob("*.csv")) + list((C.DATOS / "ytd").glob(f"{estacion}_[0-9][0-9][0-9][0-9].csv"))
    salida = []
    for f in fs:
        anio = int(re.search(r"(\d{4})(?: \(\d+\))?\.csv$", f.name).group(1))
        if anio >= inicio:
            salida.append(f)
    return sorted(salida)


def procesar_estacion(estacion):
    """Lee una estación y devuelve (tabla diaria, dict de calidad).

    Pasos: leer años, quedarse con STATUS == APPROVED, quitar duplicados, exigir los 8 canales
    presentes en la hora, recortar a la ventana común y agregar a diario con la mediana
    (día UTC). Un día solo se acepta con al menos C.MIN_HORAS_DIA horas válidas.
    """
    usar = [COL_TIEMPO, "STATUS"] + C.CANALES_CRUDOS
    partes = [pd.read_csv(f, usecols=usar) for f in _archivos(estacion)]
    df = pd.concat(partes, ignore_index=True)
    filas = len(df)
    df = df[df["STATUS"] == "APPROVED"].drop(columns="STATUS")
    df[COL_TIEMPO] = pd.to_datetime(df[COL_TIEMPO], format="%m/%d/%Y %H:%M:%S")
    df = df.drop_duplicates(COL_TIEMPO).sort_values(COL_TIEMPO)
    df = df[(df[COL_TIEMPO] >= C.VENTANA_INICIO) & (df[COL_TIEMPO] < pd.Timestamp(C.VENTANA_FIN) + pd.Timedelta(days=1))]
    horas = len(df)
    vacios_canal = float(df[C.CANALES_CRUDOS].isna().mean().mean())
    negativos = int((df[C.CANALES_CRUDOS] < 0).sum().sum())
    df = df.dropna(subset=C.CANALES_CRUDOS)
    df.columns = [COL_TIEMPO] + C.CANALES
    df["fecha"] = df[COL_TIEMPO].dt.normalize()
    g = df.groupby("fecha")
    diario = g[C.CANALES].median()
    diario["horas"] = g.size()
    diario = diario[diario["horas"] >= C.MIN_HORAS_DIA]
    diario.insert(0, "estacion", estacion)
    n_dias = (pd.Timestamp(C.VENTANA_FIN) - pd.Timestamp(C.VENTANA_INICIO)).days + 1
    calidad = {
        "estacion": estacion, "filas_leidas": filas, "horas_en_ventana": horas,
        "pct_canales_vacios": round(100 * vacios_canal, 2), "valores_negativos": negativos,
        "dias_validos": len(diario), "cobertura": round(len(diario) / n_dias, 4),
        "primer_dia": diario.index.min(), "ultimo_dia": diario.index.max(),
    }
    return diario.reset_index(), calidad


def construir_diario(procesos=6):
    """Procesa todas las estaciones en paralelo. Devuelve (diario, calidad)."""
    est = catalogo()["estacion"].tolist()
    with ThreadPoolExecutor(procesos) as ex:
        res = list(ex.map(procesar_estacion, est))
    diario = pd.concat([r[0] for r in res], ignore_index=True)
    calidad = pd.DataFrame([r[1] for r in res])
    return diario, calidad


def filtrar_por_cobertura(diario, calidad):
    """Quita estaciones con cobertura menor a C.MIN_COBERTURA. Devuelve (diario, estaciones quitadas)."""
    malas = calidad.loc[calidad["cobertura"] < C.MIN_COBERTURA, "estacion"].tolist()
    return diario[~diario["estacion"].isin(malas)].copy(), malas
