"""F4. Descubrimiento de comunidades con Louvain."""
import networkx as nx
import numpy as np
import pandas as pd
from networkx.algorithms.community import louvain_communities, modularity
from sklearn.metrics import adjusted_rand_score

from . import config as C


def _a_etiquetas(particion, nodos):
    lab = {}
    for i, comunidad in enumerate(particion):
        for n in comunidad:
            lab[n] = i
    return np.array([lab[n] for n in nodos])


def louvain_semillas(G, resolucion=C.RESOLUCION, n_semillas=C.N_SEMILLAS, semilla0=C.SEMILLA):
    """Corre Louvain con varias semillas. Devuelve lista de (etiquetas, modularidad) y los nodos."""
    nodos = list(G.nodes)
    corridas = []
    for s in range(n_semillas):
        part = louvain_communities(G, weight="weight", resolution=resolucion, seed=semilla0 + s)
        corridas.append((_a_etiquetas(part, nodos), modularity(G, part, weight="weight", resolution=1.0)))
    return corridas, nodos


def mejor_particion(corridas, nodos):
    """Elige la corrida de mayor modularidad y numera las comunidades por tamaño (0 = la mayor)."""
    etiquetas, q = max(corridas, key=lambda x: x[1])
    orden = pd.Series(etiquetas).value_counts().index.tolist()
    mapa = {c: i for i, c in enumerate(orden)}
    return pd.Series([mapa[c] for c in etiquetas], index=nodos, name="comunidad"), q


def estabilidad(corridas):
    """ARI medio entre todas las parejas de corridas (1 = siempre la misma partición)."""
    ari = [adjusted_rand_score(corridas[i][0], corridas[j][0])
           for i in range(len(corridas)) for j in range(i + 1, len(corridas))]
    return float(np.mean(ari)), float(np.min(ari))


def perfil_comunidades(etiquetas, coords, pagerank):
    """Tabla por comunidad: tamaño, estados, latitud/longitud medias y PageRank medio."""
    df = coords.set_index("estacion").join(etiquetas, how="inner").join(pagerank.set_index("estacion")["pagerank"])
    filas = []
    for c, g in df.groupby("comunidad"):
        estados = g["estado"].value_counts()
        filas.append({"comunidad": c, "estaciones": len(g), "lat_media": g["lat"].mean(), "lon_media": g["lon"].mean(),
                      "estados_principales": ", ".join(f"{e} ({n})" for e, n in estados.head(5).items()),
                      "pagerank_medio": g["pagerank"].mean()})
    return pd.DataFrame(filas)


def _haversine(lat1, lon1, lat2, lon2):
    """Distancia en km entre puntos (admite arreglos)."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371 * np.arcsin(np.sqrt(a))


def coherencia_geografica(etiquetas, coords):
    """Distancia media (km) entre estaciones de una misma comunidad / distancia media entre todas.

    Valores bajos (< 1) indican comunidades geográficamente compactas. No es un criterio de
    calidad por sí mismo: las comunidades se forman por comportamiento, no por cercanía.
    """
    c = coords.set_index("estacion").loc[etiquetas.index]
    lat, lon = c["lat"].values, c["lon"].values
    D = _haversine(lat[:, None], lon[:, None], lat[None, :], lon[None, :])
    mismo = etiquetas.values[:, None] == etiquetas.values[None, :]
    iu = np.triu_indices(len(c), 1)
    return float(D[iu][mismo[iu]].mean() / D[iu].mean())
