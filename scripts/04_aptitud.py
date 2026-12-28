"""Paso 4: condicionantes y aptitud multicriterio sobre el suelo libre de exclusiones.

Cada condicionante se transforma en una puntuación de 0 (desfavorable) a 1 (favorable) y se combinan
con una suma ponderada. Los pesos están en PESOS y se ponen a prueba en 06_sensibilidad (Monte Carlo).
Salidas: resultados/aptitud_25m.tif (puntuaciones + aptitud) y subestaciones_usadas.csv
"""
import csv
import numpy as np
from comun import *

ex = leer("exclusiones_25m.tif")
zona = ex["zona_estudio"].astype(bool)
libre = zona & ~ex["exclusion_total"].astype(bool)
pend = leer("pendiente_25m.tif")["pendiente_pct"]


def rampa(x, bueno, malo):
    """1 cuando x <= bueno, 0 cuando x >= malo, lineal entre medio (o al revés si bueno > malo)."""
    return np.clip((malo - x) / (malo - bueno), 0, 1)


# 1. Conexión: distancia a subestaciones de transporte (>= 220 kV, sin las de tracción de Adif)
subs = [r for r in csv.DictReader(open(RES / "subestaciones_220kV.csv", encoding="utf-8-sig"))
        if "Adif" not in r["operador"] and "Eólico" not in r["nombre"]]
m = np.zeros((NF, NC), bool)
for r in subs:
    p = celda(float(r["x"]), float(r["y"]))
    if p: m[p] = True
d_sub = distancia(m)
# las subestaciones fuera de la grilla también cuentan: distancia euclídea directa
yy, xx = np.mgrid[0:NF, 0:NC]
cx, cy = X0 + (xx + .5) * T, Y1 - (yy + .5) * T
for r in subs:
    if not celda(float(r["x"]), float(r["y"])):
        d_sub = np.minimum(d_sub, np.hypot(cx - float(r["x"]), cy - float(r["y"])))
s_conexion = rampa(d_sub, 3000, 20000)       # < 3 km ideal; >= 20 km puntúa 0 (más costo e impacto de la línea, no imposible)

# 2. Pendiente dentro de lo admitido (< 10 %): plano es mejor
s_pendiente = rampa(pend, 3, 10)

# 3. Hábitats de interés comunitario no prioritarios (no excluidos, pero requieren compensación)
s_habitat = np.where(rasterizar("habitats", "CD_PRIORIT = 'Np'"), 0.0, 1.0)

# 4. Suelo no urbanizable protegido por el planeamiento municipal (exige justificar interés público)
snup = rasterizar("clasificacion_suelo", "DS_CLASIF0 LIKE '%Protegido%'")
s_planeamiento = np.where(snup, 0.2, 1.0)

# 5. Cercanía a Red Natura 2000: zona de campeo de aves esteparias y efecto borde
rn = rasterizar("zepa") | rasterizar("zec")
s_natura = rampa(-distancia(rn), -2000, 0)   # 0 en el límite, 1 a partir de 2 km

# 6. Paisaje: cercanía a núcleos habitados (ya excluidos los primeros 500 m)
nuc = rasterizar("nucleos", "DSNUCLEO NOT LIKE '%Diseminado%'", True)
s_paisaje = rampa(-distancia(nuc), -2000, -500)

PESOS = {"conexion": 0.30, "pendiente": 0.15, "habitat": 0.20,
         "planeamiento": 0.15, "natura": 0.10, "paisaje": 0.10}
capas = {"conexion": s_conexion, "pendiente": s_pendiente, "habitat": s_habitat,
         "planeamiento": s_planeamiento, "natura": s_natura, "paisaje": s_paisaje}
aptitud = sum(PESOS[k] * capas[k] for k in PESOS)
aptitud = np.where(libre, aptitud, np.nan).astype(np.float32)

guardar("aptitud_25m.tif", [np.where(libre, capas[k], np.nan).astype(np.float32) for k in PESOS] + [aptitud],
        [f"s_{k}" for k in PESOS] + ["aptitud"], nodata=np.nan)
guardar("distancia_subestacion_25m.tif", [np.where(zona, d_sub, np.nan).astype(np.float32)], ["dist_sub_m"], nodata=np.nan)
with open(RES / "subestaciones_usadas.csv", "w", encoding="utf-8-sig") as f:
    f.write("nombre,tension,operador,x,y\n")
    for r in subs:
        f.write(f'"{r["nombre"]}","{r["tension"]}","{r["operador"]}",{r["x"]},{r["y"]}\n')

a = aptitud[libre]
print(f"Suelo libre: {libre.sum()*HA:,.0f} ha · aptitud media {a.mean():.2f} (p10 {np.percentile(a,10):.2f}, p90 {np.percentile(a,90):.2f})")
for k in PESOS:
    print(f"  {k:13s} media {capas[k][libre].mean():.2f}")
for lo, hi, n in [(0, .5, "baja"), (.5, .7, "media"), (.7, 1.01, "alta")]:
    s = ((a >= lo) & (a < hi)).sum() * HA
    print(f"  aptitud {n:5s} {s:9,.0f} ha ({100*s/(libre.sum()*HA):4.1f} %)")
print("Subestaciones usadas:", len(subs))
