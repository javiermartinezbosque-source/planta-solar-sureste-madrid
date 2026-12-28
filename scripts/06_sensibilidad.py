"""Paso 6: ¿cambian las mejores zonas si cambian los pesos? (Monte Carlo)

Dos escenarios de 2000 sorteos cada uno:
  A) moderado: cada peso varía +-50 % respecto del elegido y se vuelve a normalizar a 1.
  B) extremo:  pesos totalmente al azar (Dirichlet uniforme), sin respetar los elegidos.
Además se quita un criterio por vez. Las zonas candidatas (05) quedan fijas: se estudia su orden.
Salidas: sensibilidad_zonas.csv, robustez_25m.tif (% de sorteos con aptitud >= 0,7), figuras/3_sensibilidad.png
"""
import csv
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from comun import *

CLAVES = ["conexion", "pendiente", "habitat", "planeamiento", "natura", "paisaje"]
BASE = np.array([.30, .15, .20, .15, .10, .10])
N, UMBRAL, TOP = 2000, 0.70, 5
rng = np.random.default_rng(42)

b = leer("aptitud_25m.tif")
libre = ~np.isnan(b["aptitud"])
S = np.stack([b[f"s_{k}"][libre] for k in CLAVES], 1).astype(np.float32)
assert np.allclose(S @ BASE, b["aptitud"][libre], atol=1e-4), "los pesos no coinciden con 04_aptitud.py"
cand = leer("candidatas_25m.tif")["zona"][libre]
zonas = np.arange(1, cand.max() + 1)
Z = np.stack([S[cand == z].mean(0) for z in zonas])       # puntuación media por zona y criterio
filas = {int(r["zona"]): r for r in csv.DictReader(open(RES / "candidatas.csv", encoding="utf-8-sig"))}


def puestos(W):
    """Puesto (1 = mejor) de cada zona en cada sorteo: matriz sorteos x zonas."""
    return (-(W @ Z.T)).argsort(1).argsort(1) + 1


A = BASE * rng.uniform(.5, 1.5, (N, 6)); A /= A.sum(1, keepdims=True)
B = rng.dirichlet(np.ones(6), N)
pA, pB, p0 = puestos(A), puestos(B), puestos(BASE[None])[0]

with open(RES / "sensibilidad_zonas.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["zona", "municipio", "ha", "puesto_base", "A_p5", "A_mediana", "A_p95", "A_pct_top5",
                "B_p5", "B_mediana", "B_p95", "B_pct_top5"])
    print("zona municipio                 base |  A: p5 med p95  top5 |  B: p5 med p95  top5")
    for i, z in enumerate(zonas):
        q = lambda P: [int(round(v)) for v in np.percentile(P[:, i], [5, 50, 95])] + [round(100 * (P[:, i] <= TOP).mean(), 1)]
        a, e = q(pA), q(pB)
        w.writerow([z, filas[z]["municipio"], filas[z]["ha"], p0[i], *a, *e])
        print(f"{z:3d}  {filas[z]['municipio']:24s} {p0[i]:3d} | {a[0]:5d} {a[1]:3d} {a[2]:3d} {a[3]:5.1f}% | {e[0]:5d} {e[1]:3d} {e[2]:3d} {e[3]:5.1f}%")

print("\nQuitando un criterio (el resto se normaliza):")
for j, k in enumerate(CLAVES):
    w1 = BASE.copy(); w1[j] = 0; w1 /= w1.sum()
    p = puestos(w1[None])[0]
    print(f"  sin {k:13s} top 5: {[int(z) for z in zonas[np.argsort(p)][:TOP]]}")

# Robustez por celda (escenario A)
cuenta = np.zeros(len(S), np.int32)
for w_ in A.astype(np.float32):
    cuenta += (S @ w_) >= UMBRAL
rob = np.full(libre.shape, np.nan, np.float32); rob[libre] = 100 * cuenta / N
guardar("robustez_25m.tif", [rob], ["pct_sorteos_aptitud_alta"], nodata=np.nan)
r, base_alta = rob[libre], (S @ BASE) >= UMBRAL
print(f"\nAptitud alta con los pesos base: {base_alta.sum()*HA:,.0f} ha")
print(f"  sigue alta en >= 90 % de los sorteos: {(r[base_alta] >= 90).sum()*HA:,.0f} ha ({100*(r[base_alta] >= 90).mean():.0f} %)")
print(f"  dentro de las candidatas: {100*(r[cand > 0] >= 90).mean():.0f} %")

# Figura: rango de puestos por zona
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "text.color": "#191919"})
fig, ejes = plt.subplots(1, 2, figsize=(11, 7.6), sharey=True, gridspec_kw={"wspace": .06})
y = np.arange(len(zonas))
for ax, P, t in [(ejes[0], pA, "Pesos ±50 %"), (ejes[1], pB, "Pesos totalmente al azar")]:
    lo, me, hi = np.percentile(P, [5, 50, 95], axis=0)
    col = np.where(np.arange(1, len(zonas) + 1) <= TOP, "#B5541C", "#8a8a8a")
    ax.axvspan(.5, TOP + .5, color="#f6ece6", zorder=0)
    ax.hlines(y, lo, hi, color=col, lw=2.2); ax.scatter(me, y, c=col, s=42, edgecolor="white", linewidth=1.3, zorder=3)
    ax.set_title(t, loc="left", fontweight="bold", fontsize=11)
    ax.set_xlabel("Puesto en la clasificación (1 = mejor)", color="#666666")
    ax.set_xlim(.5, len(zonas) + .5); ax.set_xticks([1, 5, 10, 15, 20, 25])
    ax.grid(axis="x", color="#ececec", lw=.8); ax.set_axisbelow(True)
    ax.tick_params(length=0, colors="#444444")
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#cccccc")
ejes[0].set_yticks(y, [f"{z}  {filas[z]['municipio']}" for z in zonas]); ejes[0].invert_yaxis()
fig.suptitle("Puesto de cada zona candidata al cambiar los pesos", x=.02, ha="left", fontsize=13, fontweight="bold")
fig.text(.02, .01, f"Punto: mediana. Barra: 90 % central de {N} sorteos por escenario. Naranja: las 5 primeras con los pesos base. "
         "Franja: puestos 1 a 5.", fontsize=8, color="#666666")
fig.savefig(FIG / "3_sensibilidad.png", dpi=170, bbox_inches="tight")
