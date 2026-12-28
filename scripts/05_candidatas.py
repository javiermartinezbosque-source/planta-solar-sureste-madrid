"""Paso 5: zonas candidatas (>= 100 ha continuas de aptitud alta) y validación con el MITECO.

- Se toma la aptitud >= 0,70, se quita lo que mide menos de 75 m de ancho (apertura morfológica 3x3)
  y se agrupan las celdas conectadas. Se quedan las zonas de al menos 100 ha (planta de ~50 MWp).
- Validación: clase de sensibilidad ambiental del MITECO 2024 (0 máxima ... 4 baja) en cada categoría
  de nuestro resultado. El MITECO no es dato de entrada, pero comparte criterios con este análisis (Red Natura,
  hábitats...): mide coherencia con la referencia oficial, no es una validación independiente.
Salidas: resultados/candidatas.gpkg, candidatas.csv, validacion_miteco.csv, miteco_25m.tif
"""
import csv
import numpy as np
from scipy import ndimage
from comun import *

ex = leer("exclusiones_25m.tif")
zona = ex["zona_estudio"].astype(bool)
excl = ex["exclusion_total"].astype(bool) & zona
apt = leer("aptitud_25m.tif")
aptitud = apt["aptitud"]
dsub = leer("distancia_subestacion_25m.tif")["dist_sub_m"]
pend = leer("pendiente_25m.tif")["pendiente_pct"]
UMBRAL, MIN_HA = 0.70, 100

# --- Zonas candidatas -----------------------------------------------------------------------------
alta = np.nan_to_num(aptitud) >= UMBRAL
alta = ndimage.binary_opening(alta, np.ones((3, 3)))
etq, n = ndimage.label(alta, np.ones((3, 3)))
tam = ndimage.sum(np.ones_like(etq), etq, np.arange(1, n + 1)) * HA
grandes = np.where(tam >= MIN_HA)[0] + 1
cand = np.where(np.isin(etq, grandes), etq, 0)
# renumerar por aptitud media descendente
medias = {z: float(np.nanmean(aptitud[cand == z])) for z in grandes}
orden = sorted(grandes, key=lambda z: -medias[z])
nuevo = np.zeros_like(cand)
for i, z in enumerate(orden, 1):
    nuevo[cand == z] = i
cand = nuevo

# --- MITECO remuestreado a la grilla (misma malla de 25 m: lectura directa por ventana) ------------
src = gdal.Open(str(RAIZ / "datos" / "miteco" / "Clas_ISA_ftv_pb.tiff"))
g = src.GetGeoTransform()
c0, f0 = round((X0 - g[0]) / g[1]), round((Y1 - g[3]) / g[5])
assert abs(g[0] + c0 * g[1] - X0) < 1e-6 and abs(g[3] + f0 * g[5] - Y1) < 1e-6, "grilla no alineada"
mit = src.GetRasterBand(1).ReadAsArray(c0, f0, NC, NF).astype(float)
mit[mit == 65535] = np.nan
guardar("miteco_25m.tif", [np.where(zona, mit, np.nan).astype(np.float32)], ["clase_isa"], nodata=np.nan)
CLASES = ["Máxima", "Muy alta", "Alta", "Moderada", "Baja"]

# --- Municipios para nombrar las zonas ------------------------------------------------------------
ds_m = ogr.Open(str(IDEM / "municipios" / "municipios.shp")); Lm = ds_m.GetLayer()
muni = np.zeros((NF, NC), np.int16); nombres = {}
mem = lienzo(gdal.GDT_Int16)
gdal.RasterizeLayer(mem, [1], Lm, options=["ATTRIBUTE=CD_MUNICIP"])
muni = mem.ReadAsArray()
Lm.ResetReading()
for f in Lm:
    nombres[int(f["CD_MUNICIP"])] = f["DS_NOMBRE"]

# --- Tabla de candidatas --------------------------------------------------------------------------
filas = []
for z in range(1, cand.max() + 1):
    m = cand == z
    f, c = np.argwhere(m).mean(0)
    mm = muni[m]; principal = nombres.get(int(np.bincount(mm[mm > 0]).argmax()), "?")
    mi = mit[m]; mi = mi[~np.isnan(mi)]
    filas.append({
        "zona": z, "municipio": principal, "ha": round(m.sum() * HA),
        "aptitud_media": round(float(np.nanmean(aptitud[m])), 3),
        "dist_sub_km": round(float(dsub[m].min()) / 1000, 1),
        "pendiente_media_pct": round(float(pend[m].mean()), 1),
        "pct_miteco_baja_moderada": round(100 * np.isin(mi, [3, 4]).mean(), 1),
        "pct_miteco_maxima_muyalta": round(100 * np.isin(mi, [0, 1]).mean(), 1),
        "x": round(X0 + (c + .5) * T), "y": round(Y1 - (f + .5) * T),
    })
with open(RES / "candidatas.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0])); w.writeheader(); w.writerows(filas)

# vector de las zonas
mem = lienzo(gdal.GDT_Int16); mem.GetRasterBand(1).WriteArray(cand); mem.GetRasterBand(1).SetNoDataValue(0)
drv = ogr.GetDriverByName("GPKG"); p = RES / "candidatas.gpkg"
# Polygonize une celdas por los lados (4 vecinos), pero las zonas se agruparon con 8 vecinos:
# una zona puede salir en varios trozos que solo se tocan por una esquina. Se juntan en una
# sola entidad multiparte por zona.
tmp = ogr.GetDriverByName("MEM").CreateDataSource(""); Lt = tmp.CreateLayer("t", SRS, ogr.wkbPolygon)
Lt.CreateField(ogr.FieldDefn("zona", ogr.OFTInteger))
gdal.Polygonize(mem.GetRasterBand(1), mem.GetRasterBand(1), Lt, 0)
partes = {}
for f in Lt:
    partes.setdefault(f["zona"], ogr.Geometry(ogr.wkbMultiPolygon)).AddGeometry(f.GetGeometryRef())
# si el archivo existe (por ejemplo, abierto en QGIS) se reemplaza solo la capa, no el archivo
out = ogr.Open(str(p), 1) if p.exists() else drv.CreateDataSource(str(p))
L = out.CreateLayer("candidatas", SRS, ogr.wkbMultiPolygon, ["OVERWRITE=YES"])
CAMPOS = [("zona", ogr.OFTInteger), ("municipio", ogr.OFTString), ("ha", ogr.OFTInteger),
          ("aptitud_media", ogr.OFTReal), ("dist_sub_km", ogr.OFTReal), ("pct_miteco_baja_moderada", ogr.OFTReal)]
for campo, tipo in CAMPOS:
    L.CreateField(ogr.FieldDefn(campo, tipo))
for r in filas:
    f = ogr.Feature(L.GetLayerDefn())
    for k, _ in CAMPOS:
        f.SetField(k, r[k])
    f.SetGeometry(partes[r["zona"]]); L.CreateFeature(f)
out = None
guardar("candidatas_25m.tif", [cand.astype(np.int16)], ["zona"], gdal.GDT_Int16, 0)

print(f"Zonas candidatas (>= {MIN_HA} ha, aptitud >= {UMBRAL}): {len(filas)}, total {sum(r['ha'] for r in filas):,} ha")
for r in filas[:15]:
    print(f"  {r['zona']:2d} {r['municipio']:24s} {r['ha']:6,} ha  apt {r['aptitud_media']:.2f}  "
          f"sub {r['dist_sub_km']:4.1f} km  MITECO baja/mod {r['pct_miteco_baja_moderada']:5.1f} %  máx/muy alta {r['pct_miteco_maxima_muyalta']:5.1f} %")

# --- Validación ---------------------------------------------------------------------------------
apt_ok = ~np.isnan(aptitud)
grupos = {
    "Excluido": excl,
    "Libre, aptitud baja (< 0,5)": apt_ok & (aptitud < .5),
    "Libre, aptitud media": apt_ok & (aptitud >= .5) & (aptitud < UMBRAL),
    "Libre, aptitud alta (>= 0,7)": apt_ok & (aptitud >= UMBRAL),
    "Zonas candidatas": cand > 0,
}
with open(RES / "validacion_miteco.csv", "w", encoding="utf-8-sig") as f:
    f.write("grupo,ha," + ",".join(f"pct_{c}" for c in CLASES) + "\n")
    print("\nValidación: % de cada grupo en cada clase de sensibilidad del MITECO")
    print(f"  {'':30s}" + "".join(f"{c:>10s}" for c in CLASES))
    for gname, m in grupos.items():
        v = mit[m & zona]; v = v[~np.isnan(v)]
        pct = [100 * (v == k).mean() for k in range(5)]
        f.write(f'"{gname}",{m.sum()*HA:.0f},' + ",".join(f"{p:.1f}" for p in pct) + "\n")
        print(f"  {gname:30s}" + "".join(f"{p:9.1f}%" for p in pct))
# concordancia binaria: excluido vs MITECO máxima
v_ex = mit[zona & ~np.isnan(mit)]; e = excl[zona & ~np.isnan(mit)]
print(f"\nDe lo que el MITECO marca como sensibilidad máxima, nosotros excluimos el {100*e[v_ex==0].mean():.1f} %")
print(f"De lo que excluimos, el MITECO lo marca máxima o muy alta en el {100*np.isin(v_ex[e],[0,1]).mean():.1f} %")
