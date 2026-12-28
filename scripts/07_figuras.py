"""Paso 7: mapas finales (figuras/1_exclusiones.png y figuras/2_candidatas.png)."""
import csv
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from scipy.ndimage import distance_transform_edt
from comun import *

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": "#191919"})
TINTA2 = "#666666"
halo = [pe.withStroke(linewidth=2.5, foreground="white")]
FUENTE = "Fuentes: IDE de la Comunidad de Madrid, IGN (MDT25), OpenStreetMap. Elaboración propia. ETRS89 / UTM 30N."
ex = {k: v.astype(bool) for k, v in leer("exclusiones_25m.tif").items()}
zona = ex["zona_estudio"]
subs = list(csv.DictReader(open(RES / "subestaciones_usadas.csv", encoding="utf-8-sig")))
filas = list(csv.DictReader(open(RES / "candidatas.csv", encoding="utf-8-sig")))
# etiquetas de subestaciones que caen dentro del mapa y ayudan a leerlo: nombre original -> (texto, dx, dy)
SE = {"Subestación de Morata": ("SE Morata", 700, 900), "Belinchon": ("SE Belinchón", -900, -1500),
      "Subestación de Valdemoro": ("SE Valdemoro", -600, 700), "Subestación Arganda": ("SE Arganda", 700, 0)}


def base(titulo, subtitulo):
    fig, ax = plt.subplots(figsize=(11.5, 8.3))
    ax.set_xlim(X0, X1 + 1500); ax.set_ylim(Y0, Y1); ax.set_aspect("equal"); ax.axis("off")
    fig.text(.03, .965, titulo, fontsize=15, fontweight="bold")
    fig.text(.03, .933, subtitulo, fontsize=10, color=TINTA2)
    fig.text(.03, .02, FUENTE, fontsize=7.5, color=TINTA2)
    fig.subplots_adjust(left=.03, right=.98, top=.91, bottom=.05)
    return fig, ax


def remates(ax):
    ax.contour(np.arange(X0 + T / 2, X1, T)[::3], np.arange(Y1 - T / 2, Y0, -T)[::3], zona[::3, ::3], levels=[.5], colors="#555555", linewidths=.7)
    for r in subs:
        if r["nombre"] in SE:
            t, dx, dy = SE[r["nombre"]]; x, y = float(r["x"]), float(r["y"])
            ax.plot(x, y, "^", color="#191919", ms=8, mec="white", zorder=6)
            ax.text(x + dx, y + dy, t, fontsize=8.5, path_effects=halo, zorder=7, ha="right" if dx < 0 else "left", va="center")
    ax.plot([X0 + 48000, X0 + 58000], [Y0 + 2500] * 2, color="#191919", lw=2.5, solid_capstyle="butt")
    ax.text(X0 + 53000, Y0 + 3000, "10 km", ha="center", va="bottom", fontsize=9)
    ax.annotate("N", (X0 + 62000, Y0 + 5600), (X0 + 62000, Y0 + 2000), ha="center", fontsize=11, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color="#191919"))


# --- 1. Exclusiones --------------------------------------------------------------------------------
g = np.zeros((NF, NC), np.uint8); g[zona] = 1
g[ex["pendiente"]] = 2
g[ex["urbano"] | ex["carreteras"] | ex["agua"] | ex["vias_pec"]] = 3
g[ex["hab_prior"] | ex["montes"] | ex["humedales"]] = 4
g[ex["zepa"] | ex["zec"] | ex["enp"]] = 5
COL = ["#ffffff", "#F2C94C", "#DAD5CC", "#8F8F8F", "#8CC084", "#2E6B3F"]
libre_pct = 100 * (zona & ~ex["exclusion_total"]).sum() / zona.sum()
fig, ax = base("Solo un tercio de la comarca queda libre de exclusiones",
               f"Comarca de Las Vegas (Madrid): {zona.sum()*HA/100:,.0f} km²; {libre_pct:.0f} % sin exclusiones".replace(",", "."))
ax.imshow(g, cmap=ListedColormap(COL), vmin=0, vmax=5, extent=EXTENT, interpolation="nearest")
remates(ax)
ax.legend(handles=[Patch(color=COL[i], label=t) for i, t in [
    (1, "Sin exclusiones"), (5, "Red Natura 2000 y espacios protegidos"), (4, "Hábitat prioritario, montes y humedales"),
    (3, "Urbano, carreteras, agua y vías pecuarias"), (2, "Pendiente > 10 %")]]
    + [Line2D([], [], marker="^", color="#191919", ls="", ms=8, label="Subestación ≥ 220 kV")],
    loc="upper left", bbox_to_anchor=(.33, .27), fontsize=9, frameon=False)
fig.savefig(FIG / "1_exclusiones.png", dpi=150); plt.close(fig)

# --- 2. Aptitud y candidatas ------------------------------------------------------------------------
apt, cand = leer("aptitud_25m.tif")["aptitud"], leer("candidatas_25m.tif")["zona"]
tot = sum(int(r["ha"]) for r in filas)
fig, ax = base("Las mejores zonas se agrupan junto a la subestación de Morata",
               f"Aptitud del suelo libre y {len(filas)} zonas de al menos 100 ha ({tot:,} ha). La 1 es la de mayor aptitud.".replace(",", "."))
ax.imshow(np.where(zona, 1., np.nan), cmap=ListedColormap(["#ECECEC"]), extent=EXTENT, interpolation="nearest")
im = ax.imshow(apt, cmap="YlGn", vmin=.3, vmax=1, extent=EXTENT, interpolation="nearest")
xs, ys = np.arange(X0 + T / 2, X1, T), np.arange(Y1 - T / 2, Y0, -T)
conf = [int(r["zona"]) for r in filas if float(r["pct_miteco_maxima_muyalta"]) > 20]
ax.contour(xs, ys, (cand > 0) & ~np.isin(cand, conf), levels=[.5], colors="#B5541C", linewidths=1.3)
ax.contour(xs, ys, np.isin(cand, conf), levels=[.5], colors="#5B3A8C", linewidths=1.6)
for r in filas:
    # etiqueta en la celda de la zona más alejada de su borde (siempre cae dentro)
    m = cand == int(r["zona"]); f0, c0 = np.argwhere(m).min(0); f1, c1 = np.argwhere(m).max(0) + 1
    d = distance_transform_edt(np.pad(m[f0:f1, c0:c1], 1)); i, j = np.unravel_index(d.argmax(), d.shape)
    dy = {"23": 900, "24": -700}.get(r["zona"], 0)   # estas dos etiquetas se pisaban
    ax.text(X0 + (c0 + j - .5) * T, Y1 - (f0 + i - .5) * T + dy, r["zona"], fontsize=8.5, fontweight="bold", ha="center",
            va="center", color="#5B3A8C" if int(r["zona"]) in conf else "#7a2e0b", path_effects=halo, zorder=8)
remates(ax)
ax.legend(handles=[Patch(color="#ECECEC", label="Excluido"), Line2D([], [], color="#B5541C", lw=1.8, label="Zona candidata"),
                   Line2D([], [], color="#5B3A8C", lw=1.8, label="Candidata en conflicto con el MITECO"),
                   Line2D([], [], marker="^", color="#191919", ls="", ms=8, label="Subestación ≥ 220 kV")],
          loc="upper left", bbox_to_anchor=(.33, .27), fontsize=9, frameon=False)
cax = ax.inset_axes([.345, .05, .2, .018]); cb = fig.colorbar(im, cax=cax, orientation="horizontal", ticks=[.3, .65, 1])
cb.ax.set_xticklabels(["0,3", "0,65", "1"], fontsize=8); cb.set_label("Aptitud", fontsize=8.5); cb.outline.set_visible(False)
fig.savefig(FIG / "2_candidatas.png", dpi=150); plt.close(fig)
print("conflicto con MITECO:", conf)
