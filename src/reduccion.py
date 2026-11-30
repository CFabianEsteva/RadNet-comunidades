"""F1. Reducción de dimensionalidad con PCA.

Cada estación tiene una matriz diaria (días × 8 canales). Se estandariza cada canal
(z-score por estación) y se ajusta PCA. La serie reducida de la estación es el score
diario de la componente 1.
"""
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA

from . import config as C


def pca_estacion(X, k=C.K_COMPONENTES):
    """PCA de una estación.

    X: DataFrame (fechas × 8 canales) sin vacíos.
    Devuelve (scores, varianza_explicada, cargas):
      scores   DataFrame (fechas × k) con columnas c1..ck
      varianza arreglo de k fracciones
      cargas   arreglo (k × 8) con el peso de cada canal en cada componente
    El signo de cada componente se fija para que la suma de sus cargas sea positiva
    (así "c1 alta" significa "más conteo", y el signo no cambia entre estaciones).
    """
    Z = (X - X.mean()) / X.std(ddof=0)
    pca = PCA(n_components=k, svd_solver="full").fit(Z.values)
    scores = pca.transform(Z.values)
    cargas = pca.components_.copy()
    signo = np.sign(cargas.sum(axis=1))
    signo[signo == 0] = 1
    scores = scores * signo
    cargas = cargas * signo[:, None]
    cols = [f"c{i + 1}" for i in range(k)]
    return pd.DataFrame(scores, index=X.index, columns=cols), pca.explained_variance_ratio_, cargas


def reducir_todas(diario, k=C.K_COMPONENTES):
    """Aplica PCA a cada estación del DataFrame diario (estacion, fecha, R02..R09, horas).

    Devuelve:
      series    dict {"c1": DataFrame (fecha × estación), "c2": ..., ...}
      varianza  DataFrame (estación × k) con la varianza explicada
      cargas    DataFrame largo (estacion, componente, canal, carga)
    """
    series = {f"c{i + 1}": {} for i in range(k)}
    var, cargas = {}, []
    for est, g in diario.groupby("estacion"):
        X = g.set_index("fecha")[C.CANALES]
        sc, v, ca = pca_estacion(X, k)
        for c in sc.columns:
            series[c][est] = sc[c]
        var[est] = v
        for i in range(k):
            for j, canal in enumerate(C.CANALES):
                cargas.append((est, f"c{i + 1}", canal, ca[i, j]))
    series = {c: pd.DataFrame(d).sort_index() for c, d in series.items()}
    varianza = pd.DataFrame(var, index=[f"c{i + 1}" for i in range(k)]).T
    cargas = pd.DataFrame(cargas, columns=["estacion", "componente", "canal", "carga"])
    return series, varianza, cargas
