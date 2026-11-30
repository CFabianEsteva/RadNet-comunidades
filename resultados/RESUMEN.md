# Resultados y guía de figuras para la exposición

Todos los números salen de los notebooks de `notebooks/` (ya ejecutados) y de las tablas de `resultados/tablas/`. Las figuras están en `resultados/figuras/` como **PNG a 300 dpi** (unos 4 000 px de ancho, listos para proyectar o imprimir) y como **SVG** (vectorial, para escalar sin perder calidad). Las de lámina tienen proporción 16:9.

## Respuesta a la pregunta

> ¿Qué estaciones RadNet forman comunidades de comportamiento similar en su radiación gamma diaria, y cuáles se desvían de su comunidad de forma persistente sin que la precipitación lo explique?

**Comunidades.** Las 127 estaciones analizadas forman **7 comunidades** (modularidad 0.73, estabilidad entre 30 corridas ARI 0.89). Siguen la geografía y el clima sin ser regiones administrativas:

| # | Estaciones | Zona (estados principales) |
|---|---|---|
| 1 | 21 | Sureste (FL, AL, NC, GA). Aquí quedan unidas Alaska y Hawái, con vínculos débiles |
| 2 | 19 | Suroeste y California (CA, NM, AZ, NV) |
| 3 | 19 | Noreste (NY, MA, ME, NH, PA) |
| 4 | 18 | Valle de Ohio y centro-este (OH, KY, TN, IN) |
| 5 | 17 | Texas y planicies del sur (TX, MO, OK, KS) |
| 6 | 17 | Medio oeste y Grandes Lagos (WI, IL, IA, MI, MN) |
| 7 | 16 | Noroeste y Montañas Rocosas (WA, CO, ID, MT, OR) |

**Centralidad (PageRank).** Las más centrales son Madison (WI), San Bernardino County (CA), Idaho Falls (ID), Toledo (OH) y Columbia (SC). Las más periféricas son Yaphank (NY), Honolulu (HI), Juneau y Fairbanks (AK) y Miami (FL): estaciones aisladas o en el borde de la red.

**Desvíos persistentes.** Con el control de lluvia, **23 estaciones** se desvían de su comunidad al menos 6 ventanas seguidas (unos 165 días):
- **6 estructurales** (casi nunca se parecen a su comunidad): Anchorage, Fairbanks y Juneau (AK), Honolulu (HI), Little Rock (AR) y Yaphank (NY).
- **17 episodios** (un periodo acotado), por ejemplo Rapid City (SD), Carlsbad (NM), Eureka (CA), Amarillo (TX), Las Vegas (NV), Seattle (WA) y Tampa (FL).
- **La lluvia explica poco.** De las 27 estaciones marcadas en alguna de las dos versiones, 20 siguen marcadas con y sin control de lluvia; en 4 (Miami, Greensboro, Corvallis, Corpus Christi) el desvío desaparece al quitar los días lluviosos; y en 3 (Hartford, Raleigh, Virginia Beach) aparece solo al quitarlos.
- **Centralidad y desvío van juntos:** las estaciones periféricas de la red son las que más tiempo pasan fuera de su comunidad (`F06_pagerank_vs_desvio`).

## Datos y decisiones clave

- 140 estaciones descargadas; **127** se analizan (13 excluidas por tener menos del 60 % de días válidos).
- Ventana común: 2018-10-01 a 2026-11-29. Valores negativos en los canales gamma: ninguno.
- PCA: la componente 1 explica en promedio **69 %** de la varianza de los 8 canales (la 2, 20 %; la 3, 6 %).
- Se correlacionan las **anomalías diarias** (serie menos media móvil de 31 días), porque son las únicas que muestran el patrón físico esperado: la similitud decae con la distancia (0.54 a menos de 150 km, cerca de 0 a más de 1 000 km).
- Grafo: 127 nodos, 421 vínculos, una sola componente conexa. PageRank converge en 91 iteraciones y coincide con `networkx` hasta 2e-12; la red dirigida se descarta (Spearman con la fuerza = 0.89).

## Límites que conviene decir en la exposición

1. **La precipitación es aproximada.** Viene de un reanálisis (ERA5, vía Open-Meteo) para el centro de cada ciudad, no de un pluviómetro en la estación.
2. **El umbral es relativo a la red.** Se define como el percentil 5 de todas las correlaciones de ventana, así que siempre habrá estaciones en la cola. Lo que se interpreta es la *persistencia* (6 ventanas seguidas).
3. **El desvío no dice la causa.** Puede ser un cambio de equipo, mantenimiento o un evento local. No tenemos metadatos de los equipos para distinguirlo.
4. **Las estaciones de Alaska y Hawái no tienen una contraparte cercana.** Quedan en la comunidad 1 por vínculos débiles, y su desvío estructural refleja ese aislamiento.
5. **Centralidad y desvío no son independientes.** Ambos se calculan con la similitud entre estaciones, así que es esperable que se relacionen.
6. Las coordenadas son las del centro de la ciudad, no las del equipo.

## Guía de figuras

Orden sugerido siguiendo las secciones de la presentación (Datos, Metodología, Resultados).

| Sección | Figura | Qué mostrar | Frase corta |
|---|---|---|---|
| Datos | `F01_mapa_estaciones` | Las 140 estaciones y las 13 excluidas | "Red de monitoreo de la EPA en todo el país" |
| Datos | `F01_canales_ejemplo` | Los 8 canales de una estación | "Cada canal cuenta fotones en un rango de energía y todos se mueven juntos" |
| Datos | `F01_cobertura_estaciones` | Cobertura por estación y el mínimo de 60 % | "Los huecos son el problema real de los datos" |
| Metodología | `F00_flujo_metodologia` | Las seis fases con entrada y salida | "Del dato horario a las comunidades" |
| Metodología | `F02_ejemplo_pca` | 8 canales contra la componente 1 | "Una serie resume los 8 canales y quita el ruido de conteo" |
| Metodología | `F02_varianza_explicada` | Varianza por componente | "La componente 1 explica 69 %" |
| Metodología | `F03_correlacion_vs_distancia` | Correlación contra distancia en 3 versiones | "Solo las anomalías diarias muestran clima compartido por región" |
| Metodología | `F03_grafo_mapa` | El grafo sobre el mapa | "Cada estación se une a sus 5 vecinas más parecidas" |
| Resultados | `F04_pagerank_mapa` | Centralidad de cada estación | "Las periféricas son las aisladas" |
| Resultados | `F05_mapa_comunidades` | Las 7 comunidades | "Siete comunidades, no regiones administrativas" |
| Resultados | `F05_ejemplo_comunidades` | Series de una comunidad y su mediana | "Las estaciones de una comunidad suben y bajan juntas" |
| Resultados | `F06_mapa_desviadas` | Estaciones desviadas, por tipo | "Seis estructurales y diecisiete episodios" |
| Resultados | `F06_efecto_lluvia` | Racha con y sin control de lluvia | "La lluvia explica pocos desvíos" |
| Resultados | `F06_ejemplos_desvio` | Estación contra la mediana de su comunidad | "Así se ve una estación que deja de seguir a su comunidad" |
| Resultados | `F06_heatmap_ventanas` | Todas las estaciones por ventana | "Cada fila es una estación, cada columna 90 días" |
| Apoyo | `F02_cargas_componente1`, `F02_mapa_varianza`, `F03_distribucion_correlaciones`, `F03_sensibilidad_k`, `F04_ranking`, `F04_pagerank_vs_fuerza`, `F04_convergencia`, `F05_matriz_correlacion`, `F05_sensibilidad_resolucion`, `F06_pagerank_vs_desvio` | Validación y sensibilidad | Para responder preguntas |

## Tablas (en `resultados/tablas/`)

`calidad.csv`, `varianza_pca.csv`, `cargas_pca.csv`, `comparacion_variantes_serie.csv`, `sensibilidad_k.csv`, `pagerank.csv`, `sensibilidad_alfa.csv`, `comunidades.csv`, `perfil_comunidades.csv`, `sensibilidad_resolucion.csv`, `desviaciones.csv`.
