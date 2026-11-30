"""F2. Construcción del grafo de similitud entre estaciones.

Similitud = correlación de Pearson entre las series reducidas (componente 1).
Aristas = los k vecinos más parecidos de cada estación, con peso igual a la correlación.
"""
import networkx as nx
import numpy as np
import pandas as pd

from . import config as C


def quitar_ciclo_anual(S, armonicos=2):
    """Quita a cada columna su ciclo anual medio (regresión sobre senos y cosenos).

    Devuelve los residuos. Sirve para comparar el grafo con y sin el ciclo estacional
    que casi todas las estaciones comparten.
    """
    t = (S.index - S.index[0]).days.values.astype(float)
    cols = [np.ones_like(t)]
    for h in range(1, armonicos + 1):
        cols += [np.sin(2 * np.pi * h * t / 365.25), np.cos(2 * np.pi * h * t / 365.25)]
    A = np.column_stack(cols)
    R = S.copy()
    for est in S.columns:
        y = S[est].values
        ok = ~np.isnan(y)
        beta, *_ = np.linalg.lstsq(A[ok], y[ok], rcond=None)
        R.loc[:, est] = y - A @ beta
    return R


def anomalias_diarias(S, ventana=C.VENTANA_SUAVIZADO):
    """Variación de días a semanas: cada serie menos su media móvil centrada de `ventana` días.

    Quita el ciclo estacional y la deriva lenta de cada equipo, y deja lo que cambia de un día
    a otro (frentes, lluvia, presión). Esa parte es la que se parece entre estaciones cercanas.
    """
    return S - S.rolling(ventana, center=True, min_periods=ventana // 2).mean()


def correlaciones(S, min_dias=C.MIN_DIAS_PAR):
    """Matriz de correlación de Pearson (estación × estación) usando los días en común."""
    return S.corr(min_periods=min_dias)


def grafo_knn(Cor, k=C.K_VECINOS, dirigido=False):
    """Grafo de los k vecinos más parecidos.

    Cor: DataFrame de correlaciones. Solo se conservan aristas con correlación positiva.
    dirigido=False: unión de ambos sentidos (grafo simétrico, versión 1 del proyecto).
    dirigido=True : "i apunta a j" si j está entre los k más parecidos a i.
    """
    G = nx.DiGraph() if dirigido else nx.Graph()
    G.add_nodes_from(Cor.index)
    for i in Cor.index:
        vec = Cor.loc[i].drop(i).dropna().sort_values(ascending=False).head(k)
        for j, w in vec.items():
            if w > 0:
                G.add_edge(i, j, weight=float(w))
    return G


def resumen_grafo(G):
    """Diccionario con nodos, aristas, grado medio y componentes conexas."""
    U = G.to_undirected()
    comps = sorted((len(c) for c in nx.connected_components(U)), reverse=True)
    return {"nodos": G.number_of_nodes(), "aristas": G.number_of_edges(),
            "grado_medio": 2 * U.number_of_edges() / G.number_of_nodes(),
            "componentes": len(comps), "tamano_componentes": comps,
            "peso_medio": float(np.mean([d["weight"] for *_, d in G.edges(data=True)]))}


def matriz_distancias(coords, estaciones):
    """Matriz (estación × estación) de distancias en km entre los centros de las ciudades."""
    from .comunidades import _haversine
    c = coords.set_index("estacion").loc[list(estaciones)]
    lat, lon = c["lat"].values, c["lon"].values
    return pd.DataFrame(_haversine(lat[:, None], lon[:, None], lat[None, :], lon[None, :]),
                        index=list(estaciones), columns=list(estaciones))


def correlacion_por_distancia(Cor, Dist, cortes=(0, 150, 300, 600, 1000, 2000, 7000)):
    """Correlación media de los pares de estaciones por rango de distancia (km)."""
    iu = np.triu_indices(len(Cor), 1)
    r, d = Cor.values[iu], Dist.loc[Cor.index, Cor.columns].values[iu]
    etiquetas, valores = [], []
    for a, b in zip(cortes[:-1], cortes[1:]):
        m = (d >= a) & (d < b)
        etiquetas.append(f"{a}–{b}" if b < 7000 else f"> {a}")
        valores.append(float(np.nanmean(r[m])))
    return pd.Series(valores, index=etiquetas)
