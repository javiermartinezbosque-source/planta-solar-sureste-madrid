"""Paso 3: capas de exclusión (donde no se puede construir) en una grilla de 25 m.

La grilla está alineada con el ráster de zonificación del MITECO (origen -14150 / 4859400, 25 m)
para poder comparar celda a celda en la validación.
Salidas: resultados/exclusiones_25m.tif (una banda por criterio + total) y exclusiones_resumen.csv
"""
from pathlib import Path
import json
import numpy as np
from osgeo import gdal, ogr, osr
gdal.UseExceptions(); ogr.UseExceptions()

RAIZ = Path(__file__).resolve().parents[1]
IDEM = RAIZ / "datos" / "idem"
RES = RAIZ / "resultados"; RES.mkdir(exist_ok=True)

# --- Grilla -----------------------------------------------------------------------------------
X0, Y1, X1, Y0, T = 425000, 4463000, 495500, 4415000, 25
NC, NF = (X1 - X0) // T, (Y1 - Y0) // T
SRS = osr.SpatialReference(); SRS.ImportFromEPSG(25830)
GT = (X0, T, 0, Y1, 0, -T)

MUNIS = ["Aranjuez", "Belmonte de Tajo", "Brea de Tajo", "Carabaña", "Chinchón", "Ciempozuelos",
         "Colmenar de Oreja", "Estremera", "Fuentidueña de Tajo", "Morata de Tajuña", "Orusco de Tajuña",
         "Perales de Tajuña", "San Martín de la Vega", "Tielmes", "Titulcia", "Valdaracete", "Valdelaguna",
         "Villaconejos", "Villamanrique de Tajo", "Villarejo de Salvanés"]


def lienzo(tipo=gdal.GDT_Byte):
    ds = gdal.GetDriverByName("MEM").Create("", NC, NF, 1, tipo)
    ds.SetGeoTransform(GT); ds.SetProjection(SRS.ExportToWkt())
    return ds


def rasterizar(capa, donde=None, todo_tocado=False):
    """1 donde hay elemento de la capa (opcionalmente filtrado con SQL)."""
    ds = lienzo()
    src = ogr.Open(str(IDEM / capa / f"{capa}.shp"))
    L = src.GetLayer()
    if donde:
        L.SetAttributeFilter(donde)
    gdal.RasterizeLayer(ds, [1], L, burn_values=[1], options=["ALL_TOUCHED=TRUE"] if todo_tocado else [])
    return ds.ReadAsArray().astype(bool)


def distancia(mascara):
    """Distancia (m) de cada celda a la celda marcada más cercana."""
    src = lienzo(); src.GetRasterBand(1).WriteArray(mascara.astype(np.uint8))
    dst = lienzo(gdal.GDT_Float32)
    gdal.ComputeProximity(src.GetRasterBand(1), dst.GetRasterBand(1), ["VALUES=1", "DISTUNITS=GEO"])
    return dst.ReadAsArray()


def guardar(nombre, arrays, nombres, tipo=gdal.GDT_Byte, nodata=None):
    ds = gdal.GetDriverByName("GTiff").Create(str(RES / nombre), NC, NF, len(arrays), tipo,
                                              ["COMPRESS=DEFLATE", "PREDICTOR=2" if tipo != gdal.GDT_Byte else "PREDICTOR=1"])
    ds.SetGeoTransform(GT); ds.SetProjection(SRS.ExportToWkt())
    for i, (a, n) in enumerate(zip(arrays, nombres), 1):
        b = ds.GetRasterBand(i); b.WriteArray(a); b.SetDescription(n)
        if nodata is not None: b.SetNoDataValue(nodata)
    ds = None


# --- Zona de estudio ---------------------------------------------------------------------------
lista = ",".join("'" + m.replace("'", "''") + "'" for m in MUNIS)
zona = rasterizar("municipios", f"DS_NOMBRE IN ({lista})")
print(f"Zona de estudio: {zona.sum() * T * T / 1e6:,.0f} km²")

# --- Pendiente (MDT 25 m del IGN) ---------------------------------------------------------------
mdt = gdal.Warp("", str(RAIZ / "datos" / "mdt" / "mdt25.tif"), format="MEM", outputBounds=(X0, Y0, X1, Y1),
                xRes=T, yRes=T, dstSRS="EPSG:25830", resampleAlg="bilinear")
pend = gdal.DEMProcessing("", mdt, "slope", format="MEM", slopeFormat="percent").ReadAsArray()
guardar("mdt_25m.tif", [mdt.ReadAsArray()], ["altitud_m"], gdal.GDT_Float32, -9999)
guardar("pendiente_25m.tif", [pend], ["pendiente_pct"], gdal.GDT_Float32, -9999)

# --- Criterios de exclusión ---------------------------------------------------------------------
# Cada uno: (clave, descripción para tablas, máscara)
nucleos = rasterizar("nucleos", "DSNUCLEO NOT LIKE '%Diseminado%'", True)
urbano = rasterizar("clasificacion_suelo",
                    "DS_CLASIF0 LIKE 'Suelo Urbano%' OR DS_CLASIF0 LIKE 'Suelo Urbanizable%'")
cauces = rasterizar("rios", "DS_FENOMEN = 'Corriente natural'", True)
agua = rasterizar("agua_pol", "DS_FENOMEN <> 'Piscina'", True)
carreteras = rasterizar("carreteras", None, True)
humedales = rasterizar("humedales", None, True)

criterios = [
    ("zepa",       "Red Natura 2000: ZEPA",                          rasterizar("zepa")),
    ("zec",        "Red Natura 2000: ZEC",                           rasterizar("zec")),
    ("enp",        "Espacios naturales protegidos",                  rasterizar("enp") | rasterizar("pr_sureste")),
    ("humedales",  "Humedales catalogados + 100 m",                  distancia(humedales) <= 100),
    ("montes",     "Montes de utilidad pública y preservados",       rasterizar("montes_up") | rasterizar("montes_preservados")),
    ("vias_pec",   "Vías pecuarias",                                 rasterizar("vias_pecuarias", None, True)),
    ("hab_prior",  "Hábitats de interés comunitario prioritarios",   rasterizar("habitats", "CD_PRIORIT = '*'")),
    ("agua",       "Cauces (25 m) y láminas de agua",                (distancia(cauces) <= 25) | agua),
    ("urbano",     "Suelo urbano y urbanizable; núcleos + 500 m",    urbano | (distancia(nucleos) <= 500)),
    ("carreteras", "Carreteras + 50 m",                              distancia(carreteras) <= 50),
    ("pendiente",  "Pendiente > 10 %",                               pend > 10),
]

total = np.zeros_like(zona)
filas = []
ha = T * T / 1e4
zona_ha = zona.sum() * ha
for clave, desc, m in criterios:
    m = m & zona
    total |= m
    filas.append((clave, desc, m.sum() * ha, 100 * m.sum() * ha / zona_ha, 100 * total.sum() * ha / zona_ha))
    print(f"  {desc:50s} {m.sum()*ha:9,.0f} ha  ({filas[-1][3]:4.1f} %)  acumulado {filas[-1][4]:4.1f} %")

libre = zona & ~total
print(f"\nSuelo sin exclusiones: {libre.sum()*ha:,.0f} ha ({100*libre.sum()*ha/zona_ha:.1f} % de la zona)")

guardar("exclusiones_25m.tif",
        [m & zona for _, _, m in criterios] + [total, zona],
        [c for c, _, _ in criterios] + ["exclusion_total", "zona_estudio"])
with open(RES / "exclusiones_resumen.csv", "w", encoding="utf-8-sig") as f:
    f.write("criterio,descripcion,ha,pct_zona,pct_acumulado\n")
    for c, d, h, p, pa in filas:
        f.write(f'{c},"{d}",{h:.0f},{p:.1f},{pa:.1f}\n')
    f.write(f'libre,"Suelo sin exclusiones",{libre.sum()*ha:.0f},{100*libre.sum()*ha/zona_ha:.1f},\n')

# --- Subestaciones de transporte (>= 220 kV) de OSM, para el paso siguiente ----------------------
el = json.loads((RAIZ / "datos" / "osm" / "red_electrica.json").read_text(encoding="utf-8"))["elements"]
wgs = osr.SpatialReference(); wgs.ImportFromEPSG(4326); wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tr = osr.CoordinateTransformation(wgs, SRS)
subs = []
for x in el:
    t = x["tags"]
    if t.get("power") != "substation":
        continue
    kv = [int(v) for v in t.get("voltage", "").split(";") if v.isdigit()]
    if not kv or max(kv) < 220000:
        continue
    if "lat" in x:
        lon, lat = x["lon"], x["lat"]
    else:
        pts = x.get("geometry") or [p for m in x.get("members", []) for p in (m.get("geometry") or [])]
        if not pts:
            pts = [{"lon": (x["bounds"]["minlon"] + x["bounds"]["maxlon"]) / 2,
                    "lat": (x["bounds"]["minlat"] + x["bounds"]["maxlat"]) / 2}]
        lon = np.mean([p["lon"] for p in pts]); lat = np.mean([p["lat"] for p in pts])
    xx, yy, _ = tr.TransformPoint(lon, lat)
    subs.append((t.get("name", "(sin nombre)"), t.get("voltage"), t.get("operator", ""), xx, yy))
with open(RES / "subestaciones_220kV.csv", "w", encoding="utf-8-sig") as f:
    f.write("nombre,tension,operador,x,y\n")
    for s in subs:
        f.write(f'"{s[0]}","{s[1]}","{s[2]}",{s[3]:.0f},{s[4]:.0f}\n')
print(f"\nSubestaciones >= 220 kV: {len(subs)}")
for s in subs:
    if X0 - 5000 < s[3] < X1 + 5000 and Y0 - 5000 < s[4] < Y1 + 5000:
        print(f"  {s[0]} ({s[1]}) {s[2]}")
