"""Descarga las capas ambientales y territoriales de la IDE de la Comunidad de Madrid (WFS, shapefile).

Todas vienen en ETRS89 UTM 30N (EPSG:25830). Se recortan al rectángulo de la zona de estudio
para no bajar toda la comunidad.
"""
from pathlib import Path
import urllib.request, urllib.parse, zipfile, io, sys

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos" / "idem"
# Rectángulo amplio del sureste de Madrid (comarca de Las Vegas), con margen para distancias
BBOX = (425000, 4410000, 505000, 4470000)

CAPAS = {
    # nombre local          : (espacio de trabajo, capa WFS)
    "municipios":             ("UnidadesAdministrativas", "IDEM_CM_UNID_ADMIN"),
    "nucleos":                ("UnidadesAdministrativas", "IDEM_GDIE_G_NUCLEO"),
    "enp":                    ("LugaresProtegidos", "IDEM_MA_ENP"),
    "pr_sureste":             ("LugaresProtegidos", "IDEM_MA_PR_SURESTE"),
    "zec":                    ("LugaresProtegidos", "IDEM_MA_RED_NATURA_LIC_ZEC"),
    "zepa":                   ("LugaresProtegidos", "IDEM_MA_RED_NATURA_ZEPA"),
    "humedales":              ("Zonas", "IDEM_MA_CEH_HUMEDALES"),
    "montes_up":              ("Zonas", "IDEM_MA_MONTES_UP"),
    "montes_preservados":     ("Zonas", "IDEM_MA_MONTES_PRESERVADOS"),
    "vias_pecuarias":         ("Zonas", "IDEM_MA_VIAS_PECUARIAS"),
    "corredores":             ("Zonas", "IDEM_CORREDORES_ECO"),
    "habitats":               ("Habitats", "IDEM_MA_HABITATS"),
    "rios":                   ("Hidrografia", "IDEM_BTA_10M_HIDROGRAF_LIN_11"),
    "agua_pol":               ("Hidrografia", "IDEM_BTA_10M_HIDROGRAF_POL_11"),
    "carreteras":             ("RedesTransporte", "IDEM_EIEL_TRAMO_CARRETERA_23"),
    "clasificacion_suelo":    ("UsoDelSuelo", "VPLA_V_CLASIFICACION_REF_25"),
}


def bajar(nombre, ws, capa):
    destino = DATOS / nombre
    if any(destino.glob("*.shp")):
        print(f"  {nombre}: ya estaba"); return
    q = {"service": "WFS", "version": "1.0.0", "request": "GetFeature",
         "typeName": f"{ws}:{capa}", "outputFormat": "SHAPE-ZIP",
         "format_options": "charset:UTF-8", "bbox": ",".join(map(str, BBOX))}
    url = f"https://idem.comunidad.madrid/geoidem/{ws}/ows?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(url, timeout=600) as r:
        datos = r.read()
    if datos[:2] != b"PK":
        print(f"  {nombre}: ERROR -> {datos[:300]!r}"); return
    destino.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        for m in z.namelist():  # solo archivos del shapefile, sin rutas
            if Path(m).suffix.lower() in {".shp", ".shx", ".dbf", ".prj", ".cpg"}:
                (destino / f"{nombre}{Path(m).suffix.lower()}").write_bytes(z.read(m))
    print(f"  {nombre}: {len(datos)/1e6:.1f} MB")


if __name__ == "__main__":
    solo = sys.argv[1:]
    for n, (ws, c) in CAPAS.items():
        if not solo or n in solo:
            try:
                bajar(n, ws, c)
            except Exception as e:
                print(f"  {n}: ERROR {e}")
