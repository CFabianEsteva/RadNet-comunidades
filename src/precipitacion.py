"""Coordenadas de las estaciones y precipitación diaria (fuente: Open-Meteo).

* Las coordenadas se obtienen geocodificando "ciudad, estado" con la API de Open-Meteo
  (son las del centro de la ciudad, no las del equipo de medición).
* La precipitación diaria (mm, día UTC) viene del reanálisis ERA5 vía Open-Meteo.
  Se usa solo para marcar días lluviosos. Es una aproximación: no es un pluviómetro
  en la estación.
Ambos resultados se guardan en disco y no se vuelven a pedir si ya existen.
"""
import time

import pandas as pd
import requests

from . import config as C
from .ingesta import catalogo

ESTADOS = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts",
    "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
    "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "PR": "Puerto Rico", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}
# Nombres que el geocodificador no encuentra tal cual. Se usa una localidad cercana.
ALIAS = {
    "NY_new_york_city": "New York",
    "CA_san_bernardino_county": "San Bernardino",
    "NM_navajo_lake": "Navajo Dam",
}
GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


def _get(url, params, intentos=6):
    """GET con reintentos: la API a veces tarda o limita el uso. Espera más en cada intento."""
    for i in range(intentos):
        try:
            r = requests.get(url, params=params, timeout=60)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"Sin respuesta de {url} con {params}")


def _geocodificar(nombre, estado):
    pais = "PR" if estado == "PR" else "US"      # Puerto Rico figura como país aparte en el geocodificador
    r = _get(GEO_URL, {"name": nombre, "count": 20, "country_code": pais, "language": "en"})
    for x in r.json().get("results", []):
        if estado == "PR" or x.get("admin1") == ESTADOS[estado]:
            return x["latitude"], x["longitude"]
    return None


def coordenadas(forzar=False):
    """DataFrame (estacion, estado, ciudad, lat, lon). Se guarda en datos/auxiliares/coordenadas.csv."""
    ruta = C.AUX / "coordenadas.csv"
    if ruta.exists() and not forzar:
        return pd.read_csv(ruta)
    filas = []
    for _, r in catalogo().iterrows():
        nombre = ALIAS.get(r["estacion"], r["ciudad"])
        res = _geocodificar(nombre, r["estado"])
        if res is None:
            raise RuntimeError(f"Sin coordenadas para {r['estacion']}: agregar un alias en ALIAS")
        filas.append({"estacion": r["estacion"], "estado": r["estado"], "ciudad": r["ciudad"], "lat": res[0], "lon": res[1]})
        time.sleep(0.15)
    df = pd.DataFrame(filas)
    df.to_csv(ruta, index=False)
    return df


def descargar_precipitacion(forzar=False):
    """Un CSV por estación en datos/precipitacion/<estacion>.csv con columnas fecha, mm."""
    coords = coordenadas()
    for _, r in coords.iterrows():
        ruta = C.PRECIP / f"{r['estacion']}.csv"
        if ruta.exists() and not forzar:
            continue
        resp = _get(ARCHIVE_URL, {
            "latitude": r["lat"], "longitude": r["lon"], "start_date": C.VENTANA_INICIO,
            "end_date": C.VENTANA_FIN, "daily": "precipitation_sum", "timezone": "GMT"})
        d = resp.json()["daily"]
        pd.DataFrame({"fecha": d["time"], "mm": d["precipitation_sum"]}).to_csv(ruta, index=False)
        time.sleep(1.0)


def cargar_precipitacion():
    """DataFrame ancho (fecha × estación) con milímetros diarios."""
    series = {}
    for f in sorted(C.PRECIP.glob("*.csv")):
        d = pd.read_csv(f, parse_dates=["fecha"]).set_index("fecha")["mm"]
        series[f.stem] = d
    return pd.DataFrame(series)


def dias_lluviosos(precip=None):
    """DataFrame booleano (fecha × estación): True si la lluvia del día >= C.LLUVIA_MM."""
    p = cargar_precipitacion() if precip is None else precip
    return p >= C.LLUVIA_MM
