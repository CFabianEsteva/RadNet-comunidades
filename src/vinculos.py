"""F3. Análisis de vínculos: PageRank por método de potencias.

Apoyo: 3.3 pesado de vínculos (el peso de cada arista es la correlación) y
3.4 caminatas aleatorias y análisis espectral (distribución estacionaria y brecha espectral).
"""
import networkx as nx
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from . import config as C


def matriz_adyacencia(G):
    """Matriz de adyacencia ponderada y lista de nodos en el mismo orden."""
    nodos = list(G.nodes)
    return nx.to_numpy_array(G, nodelist=nodos, weight="weight"), nodos


def matriz_transicion(W):
    """Normaliza W por filas. Un nodo sin salidas salta a cualquier nodo con igual probabilidad."""
    n = W.shape[0]
    s = W.sum(axis=1, keepdims=True)
    P = np.where(s > 0, W / np.where(s > 0, s, 1), 1.0 / n)
    return P


def pagerank_potencias(W, alfa=C.ALFA, tol=C.TOL, max_iter=1000):
    """PageRank con el método de potencias: r <- alfa * P^T r + (1 - alfa) / n.

    Devuelve (r, historial) donde historial es la lista de cambios L1 por iteración.
    """
    n = W.shape[0]
    P = matriz_transicion(W)
    r = np.full(n, 1.0 / n)
    hist = []
    for _ in range(max_iter):
        nuevo = alfa * (P.T @ r) + (1 - alfa) / n
        d = np.abs(nuevo - r).sum()
        hist.append(d)
        r = nuevo
        if d < tol:
            break
    return r / r.sum(), hist


def brecha_espectral(W):
    """1 - |segundo valor propio| de P. Más pequeña = comunidades más separadas."""
    P = matriz_transicion(W)
    vals = np.sort(np.abs(np.linalg.eigvals(P)))[::-1]
    return float(1 - vals[1]), vals[:5]


def tabla_pagerank(G, alfa=C.ALFA):
    """DataFrame (estacion, pagerank, ranking, fuerza) y el historial de convergencia."""
    W, nodos = matriz_adyacencia(G)
    r, hist = pagerank_potencias(W, alfa)
    t = pd.DataFrame({"estacion": nodos, "pagerank": r, "fuerza": W.sum(axis=1)})
    t["ranking"] = t["pagerank"].rank(ascending=False, method="min").astype(int)
    return t.sort_values("ranking").reset_index(drop=True), hist


def validar_con_networkx(G, r, nodos, alfa=C.ALFA):
    """Diferencia máxima entre nuestro PageRank y el de networkx."""
    ref = nx.pagerank(G, alpha=alfa, weight="weight", tol=1e-12, max_iter=1000)
    return float(max(abs(ref[n] - v) for n, v in zip(nodos, r)))


def spearman_con_fuerza(t):
    """Correlación de Spearman entre PageRank y la fuerza del nodo."""
    return float(spearmanr(t["pagerank"], t["fuerza"])[0])
