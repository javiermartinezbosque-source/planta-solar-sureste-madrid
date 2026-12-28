"""Grilla y funciones compartidas por los scripts 04 en adelante (misma grilla que 03_exclusiones.py)."""
from pathlib import Path
import numpy as np
from osgeo import gdal, ogr, osr
gdal.UseExceptions(); ogr.UseExceptions()

RAIZ = Path(__file__).resolve().parents[1]
IDEM = RAIZ / "datos" / "idem"
RES = RAIZ / "resultados"
FIG = RAIZ / "figuras"

X0, Y1, X1, Y0, T = 425000, 4463000, 495500, 4415000, 25
NC, NF = (X1 - X0) // T, (Y1 - Y0) // T
SRS = osr.SpatialReference(); SRS.ImportFromEPSG(25830)
GT = (X0, T, 0, Y1, 0, -T)
HA = T * T / 1e4          # hectáreas por celda
EXTENT = (X0, X1, Y0, Y1)  # para imshow


def lienzo(tipo=gdal.GDT_Byte):
    ds = gdal.GetDriverByName("MEM").Create("", NC, NF, 1, tipo)
    ds.SetGeoTransform(GT); ds.SetProjection(SRS.ExportToWkt())
    return ds


def rasterizar(capa, donde=None, todo_tocado=False):
    ds = lienzo()
    src = ogr.Open(str(IDEM / capa / f"{capa}.shp")); L = src.GetLayer()
    if donde:
        L.SetAttributeFilter(donde)
    gdal.RasterizeLayer(ds, [1], L, burn_values=[1], options=["ALL_TOUCHED=TRUE"] if todo_tocado else [])
    return ds.ReadAsArray().astype(bool)


def distancia(mascara):
    src = lienzo(); src.GetRasterBand(1).WriteArray(mascara.astype(np.uint8))
    dst = lienzo(gdal.GDT_Float32)
    gdal.ComputeProximity(src.GetRasterBand(1), dst.GetRasterBand(1), ["VALUES=1", "DISTUNITS=GEO"])
    return dst.ReadAsArray()


def leer(nombre):
    """Devuelve {descripción de banda: array} de un tif de resultados/."""
    ds = gdal.Open(str(RES / nombre))
    return {ds.GetRasterBand(i).GetDescription() or str(i): ds.GetRasterBand(i).ReadAsArray()
            for i in range(1, ds.RasterCount + 1)}


def guardar(nombre, arrays, nombres, tipo=gdal.GDT_Float32, nodata=None):
    ds = gdal.GetDriverByName("GTiff").Create(str(RES / nombre), NC, NF, len(arrays), tipo, ["COMPRESS=DEFLATE"])
    ds.SetGeoTransform(GT); ds.SetProjection(SRS.ExportToWkt())
    for i, (a, n) in enumerate(zip(arrays, nombres), 1):
        b = ds.GetRasterBand(i); b.WriteArray(a); b.SetDescription(n)
        if nodata is not None:
            b.SetNoDataValue(nodata)
    ds = None


def celda(x, y):
    """(fila, columna) de una coordenada, o None si cae fuera de la grilla."""
    c, f = int((x - X0) // T), int((Y1 - y) // T)
    return (f, c) if 0 <= f < NF and 0 <= c < NC else None
