"""Paleta y funciones de graficación con los colores del IIMAS.

Todas las figuras se guardan con `guardar()`: PNG a 300 dpi (para proyectar o imprimir) y SVG
(vectorial, para escalar sin perder calidad). Las figuras de lámina usan proporción 16:9.
"""
import json

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon

from . import config as C
from .precipitacion import ESTADOS

# ------------------------------------------------------------------ paleta (portada del IIMAS)
AZUL = "#2B3E84"        # iimasblue
NARANJA = "#E55C25"     # iimasorange
FONDO = "#FAFAFA"       # backcolour
GRIS = "#808080"        # codegray
TINTA = "#1A2140"       # texto: azul muy oscuro
LINEA = "#DDE1EE"       # rejillas y bordes suaves
AZUL_CLARO = "#7C93DC"
NARANJA_CLARO = "#F2A27C"

# Colores de comunidad: derivados de la paleta. Cada comunidad también lleva una forma de marcador,
# para que se distingan aunque dos colores se parezcan o la figura se imprima en grises.
COLORES_COMUNIDAD = [AZUL, NARANJA, AZUL_CLARO, GRIS, NARANJA_CLARO, "#0F1A4A", "#B3471B", "#A9B6E8"]
MARCADORES_COMUNIDAD = ["o", "s", "^", "D", "v", "P", "X", "h"]

# Mapa secuencial: de claro a azul IIMAS. Mapa divergente: naranja (baja) a azul (alta).
CMAP_SEC = LinearSegmentedColormap.from_list("iimas_sec", ["#F3F5FB", AZUL_CLARO, AZUL])
CMAP_DIV = LinearSegmentedColormap.from_list("iimas_div", [NARANJA, "#F5F5F5", AZUL])

FIG_LAMINA = (13.33, 7.5)   # 16:9, ancho completo de una lámina
FIG_MEDIA = (9.0, 6.0)      # media lámina


def aplicar_estilo():
    """Configura matplotlib: fondo claro, texto grande (legible al proyectar) y rejilla suave."""
    mpl.rcParams.update({
        "figure.facecolor": FONDO, "axes.facecolor": FONDO, "savefig.facecolor": FONDO,
        "figure.dpi": 110, "savefig.dpi": C.DPI,
        "font.family": "DejaVu Sans", "font.size": 14, "axes.titlesize": 18, "axes.titleweight": "bold",
        "axes.labelsize": 15, "xtick.labelsize": 13, "ytick.labelsize": 13, "legend.fontsize": 13,
        "text.color": TINTA, "axes.labelcolor": TINTA, "xtick.color": TINTA, "ytick.color": TINTA,
        "axes.edgecolor": GRIS, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": LINEA, "grid.linewidth": 0.8, "axes.axisbelow": True,
        "axes.prop_cycle": mpl.cycler(color=COLORES_COMUNIDAD),
        "lines.linewidth": 2.2, "legend.frameon": False,
    })


def guardar(fig, nombre):
    """Guarda `nombre`.png (300 dpi) y `nombre`.svg en resultados/figuras. Devuelve la ruta del PNG."""
    ruta = C.RES_FIG / f"{nombre}.png"
    fig.savefig(ruta, dpi=C.DPI, bbox_inches="tight", pad_inches=0.15)
    fig.savefig(C.RES_FIG / f"{nombre}.svg", bbox_inches="tight", pad_inches=0.15)
    return ruta


def titulo(fig, texto, sub=None):
    """Título grande a la izquierda y subtítulo opcional, como en las láminas."""
    fig.suptitle(texto, x=0.01, y=1.02, ha="left", fontsize=22, fontweight="bold", color=AZUL)
    if sub:
        fig.text(0.01, 0.975, sub, ha="left", va="top", fontsize=14, color=GRIS)


# ------------------------------------------------------------------ mapa de EE. UU.
_GEO = None
_NOMBRE_A_ABREV = {v: k for k, v in ESTADOS.items()}
# Caja destino (en unidades donde el ancho de los 48 estados contiguos vale 1) de Alaska, Hawái y Puerto Rico
_REGIONES = {
    "AK": dict(lat0=50, lon0=-154, p1=55, p2=65, caja=(0.02, -0.27, 0.27, -0.03)),
    "HI": dict(lat0=20.8, lon0=-157, p1=19, p2=22, caja=(0.31, -0.20, 0.52, -0.05)),
    "PR": dict(lat0=18.2, lon0=-66.4, p1=17.5, p2=19, caja=(0.78, -0.19, 0.94, -0.07)),
}


def _albers(lon, lat, lon0, lat0, p1, p2):
    lon, lat = np.radians(lon), np.radians(lat)
    lon0, lat0, p1, p2 = map(np.radians, (lon0, lat0, p1, p2))
    n = (np.sin(p1) + np.sin(p2)) / 2
    c = np.cos(p1) ** 2 + 2 * n * np.sin(p1)
    rho = np.sqrt(c - 2 * n * np.sin(lat)) / n
    rho0 = np.sqrt(c - 2 * n * np.sin(lat0)) / n
    th = n * (lon - lon0)
    return rho * np.sin(th), rho0 - rho * np.cos(th)


def _cargar_geo():
    global _GEO
    if _GEO is None:
        _GEO = json.load(open(C.AUX / "us-states.json"))["features"]
    return _GEO


def _anillos(feat):
    g = feat["geometry"]
    polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    return [np.array(p[0]) for p in polys]


class MapaUSA:
    """Proyección Albers de EE. UU. con Alaska, Hawái y Puerto Rico en recuadros.

    Uso: m = MapaUSA(); m.dibujar(ax); x, y = m.xy(lon, lat, estado)
    """

    def __init__(self):
        feats = _cargar_geo()
        conus = [f for f in feats if _NOMBRE_A_ABREV.get(f["properties"]["name"]) not in ("AK", "HI", "PR")]
        pts = np.vstack([a for f in conus for a in _anillos(f)])
        x, y = _albers(pts[:, 0], pts[:, 1], -96, 37.5, 29.5, 45.5)
        self.x0, self.y0, self.w = x.min(), y.min(), x.max() - x.min()
        self.conus = (-96, 37.5, 29.5, 45.5)
        self.ajuste = {}
        for est, p in _REGIONES.items():
            f = [f for f in feats if _NOMBRE_A_ABREV.get(f["properties"]["name"]) == est][0]
            pp = np.vstack([a for a in _anillos(f) if (a[:, 0] < 0).all() and (a[:, 0] > -180).all()])
            if est == "AK":                       # las islas Aleutianas cruzan el meridiano 180: se descartan
                pp = pp[pp[:, 0] < -129]
            if est == "HI":
                pp = pp[pp[:, 1] > 18.5]
            xx, yy = _albers(pp[:, 0], pp[:, 1], p["lon0"], p["lat0"], p["p1"], p["p2"])
            bx0, by0, bx1, by1 = p["caja"]
            esc = min((bx1 - bx0) / (xx.max() - xx.min()), (by1 - by0) / (yy.max() - yy.min()))
            ox = bx0 + ((bx1 - bx0) - esc * (xx.max() - xx.min())) / 2 - esc * xx.min()
            oy = by0 + ((by1 - by0) - esc * (yy.max() - yy.min())) / 2 - esc * yy.min()
            self.ajuste[est] = (esc, ox, oy)

    def xy(self, lon, lat, estado):
        lon, lat = np.asarray(lon, float), np.asarray(lat, float)
        if estado in _REGIONES:
            p = _REGIONES[estado]
            x, y = _albers(lon, lat, p["lon0"], p["lat0"], p["p1"], p["p2"])
            esc, ox, oy = self.ajuste[estado]
            return esc * x + ox, esc * y + oy
        x, y = _albers(lon, lat, *self.conus)
        return (x - self.x0) / self.w, (y - self.y0) / self.w

    def dibujar(self, ax, relleno="#EEF0F8", borde="#C9CEE2"):
        for f in _cargar_geo():
            est = _NOMBRE_A_ABREV.get(f["properties"]["name"], "")
            for a in _anillos(f):
                if est == "AK":
                    a = a[a[:, 0] < -129]
                    if len(a) < 3:
                        continue
                x, y = self.xy(a[:, 0], a[:, 1], est)
                ax.add_patch(Polygon(np.column_stack([x, y]), closed=True, fc=relleno, ec=borde, lw=0.8, zorder=0))
        ax.set_xlim(-0.01, 1.01)
        ax.set_ylim(-0.30, 0.66)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.grid(False)

    def posiciones(self, coords):
        """Dict estacion -> (x, y) para dibujar con networkx o a mano."""
        out = {}
        for _, r in coords.iterrows():
            x, y = self.xy(r["lon"], r["lat"], r["estado"])
            out[r["estacion"]] = (float(x), float(y))
        return out


def figura_mapa():
    """Figura de lámina con el mapa a la izquierda y un panel lateral (para leyendas y textos).

    Devuelve (fig, ax_mapa, ax_lateral). El panel lateral no tiene ejes visibles.
    """
    fig = plt.figure(figsize=FIG_LAMINA)
    ax = fig.add_axes([0.0, 0.0, 0.64, 0.90])
    lat = fig.add_axes([0.66, 0.08, 0.33, 0.76])
    lat.axis("off")
    lat.grid(False)
    return fig, ax, lat


def dibujar_red(ax, G, pos, etiquetas=None, tam=None, destacar=None, etiquetar=(), alfa_aristas=0.55):
    """Dibuja un grafo sobre el mapa.

    etiquetas : Series estación -> comunidad (color y forma); si es None, todos en azul.
    tam       : Series estación -> tamaño del nodo en puntos²; si es None, tamaño fijo.
    destacar  : lista de estaciones con borde naranja.
    etiquetar : estaciones cuyo nombre se escribe junto al nodo.
    """
    segs, ws = [], []
    for u, v, d in G.edges(data=True):
        segs.append([pos[u], pos[v]])
        ws.append(d["weight"])
    ws = np.array(ws)
    lc = LineCollection(segs, colors=GRIS, linewidths=0.4 + 2.2 * (ws - ws.min()) / (np.ptp(ws) + 1e-9),
                        alpha=alfa_aristas * 0.5, zorder=1)
    ax.add_collection(lc)
    nodos = list(G.nodes)
    destacar = set(destacar or [])
    if etiquetas is None:
        grupos = {0: nodos}
    else:
        grupos = {c: [n for n in nodos if etiquetas[n] == c] for c in sorted(set(etiquetas[nodos]))}
    for c, ns in grupos.items():
        col = COLORES_COMUNIDAD[c % len(COLORES_COMUNIDAD)] if etiquetas is not None else AZUL
        mk = MARCADORES_COMUNIDAD[c % len(MARCADORES_COMUNIDAD)] if etiquetas is not None else "o"
        xs = [pos[n][0] for n in ns]
        ys = [pos[n][1] for n in ns]
        s = [tam[n] if tam is not None else 90 for n in ns]
        ec = [NARANJA if n in destacar else "white" for n in ns]
        lw = [2.8 if n in destacar else 0.8 for n in ns]
        ax.scatter(xs, ys, s=s, c=col, marker=mk, edgecolors=ec, linewidths=lw, zorder=3)
    for n in etiquetar:
        ax.annotate(n.split("_", 1)[1].replace("_", " ").title() + ", " + n[:2], pos[n], xytext=(6, 6), textcoords="offset points",
                    fontsize=11, color=TINTA, zorder=5,
                    bbox=dict(boxstyle="round,pad=0.15", fc=FONDO, ec="none", alpha=0.8))


def leyenda_comunidades(ax, etiquetas, loc="center left", ncol=1, titulo="Comunidad"):
    """Leyenda con color y forma de cada comunidad y su número de estaciones."""
    cuentas = etiquetas.value_counts().sort_index()
    h = [Line2D([], [], marker=MARCADORES_COMUNIDAD[c % 8], color="none", markerfacecolor=COLORES_COMUNIDAD[c % 8],
                markeredgecolor="white", markersize=11, label=f"{c + 1} · {n} estaciones") for c, n in cuentas.items()]
    return ax.legend(handles=h, loc=loc, title=titulo, ncol=ncol, fontsize=12, title_fontsize=12)


def nombre_corto(est):
    """'AZ_phoenix' -> 'Phoenix, AZ'."""
    return est.split("_", 1)[1].replace("_", " ").title() + ", " + est[:2]
