"""Descarga el MDT 25 m del IGN (WCS), la zonificación ambiental fotovoltaica del MITECO (2024)
y la red eléctrica de OpenStreetMap (subestaciones y líneas de alta tensión)."""
from pathlib import Path
import urllib.request, urllib.parse, zipfile, json

RAIZ = Path(__file__).resolve().parents[1]
D = RAIZ / "datos"
BBOX = (425000, 4410000, 505000, 4470000)   # mismo rectángulo que 01_descargar.py
UA = {"User-Agent": "portfolio-sig/1.0"}


def get(url, data=None, timeout=900):
    req = urllib.request.Request(url, data=data, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# 1. MDT 25 m del IGN (ETRS89 UTM 30N)
mdt = D / "mdt" / "mdt25.tif"
if not mdt.exists():
    mdt.parent.mkdir(parents=True, exist_ok=True)
    q = [("SERVICE", "WCS"), ("VERSION", "2.0.1"), ("REQUEST", "GetCoverage"),
         ("COVERAGEID", "Elevacion25830_25"), ("FORMAT", "image/tiff"),
         ("SUBSET", f"x({BBOX[0]},{BBOX[2]})"), ("SUBSET", f"y({BBOX[1]},{BBOX[3]})")]
    b = get("https://servicios.idee.es/wcs-inspire/mdt?" + urllib.parse.urlencode(q))
    assert b[:2] in (b"II", b"MM"), b[:300]
    mdt.write_bytes(b); print(f"MDT: {len(b)/1e6:.1f} MB")

# 2. Zonificación ambiental FTV 2024 (MITECO): índice de sensibilidad clasificado, toda España
zz = D / "miteco" / "Zonificacion_FTV_clasificada_2024.zip"
if not zz.exists():
    zz.parent.mkdir(parents=True, exist_ok=True)
    zz.write_bytes(get("https://www.miteco.gob.es/content/dam/miteco/es/calidad-y-evaluacion-ambiental/"
                       "temas/evaluacion-ambiental-de-planes-programas-y-proyectos/Zonificacion_FTV_clasificada_2024.zip"))
    print(f"MITECO: {zz.stat().st_size/1e6:.1f} MB")
with zipfile.ZipFile(zz) as z:
    if not (zz.parent / "Clas_ISA_ftv_pb.tiff").exists():   # península y Baleares
        (zz.parent / "Clas_ISA_ftv_pb.tiff").write_bytes(z.read("Clas_ISA_ftv_pb.tiff"))

# 3. Red eléctrica de OSM (Overpass), en lat/lon: rectángulo que envuelve BBOX
osm = D / "osm" / "red_electrica.json"
if not osm.exists():
    osm.parent.mkdir(parents=True, exist_ok=True)
    s, w, n, e = 39.82, -3.90, 40.38, -2.93
    consulta = f"""[out:json][timeout:300];
    ( nwr["power"="substation"]({s},{w},{n},{e});
      way["power"="line"]({s},{w},{n},{e}); );
    out geom tags;"""
    b = get("https://overpass-api.de/api/interpreter", data=urllib.parse.urlencode({"data": consulta}).encode())
    osm.write_bytes(b)
    el = json.loads(b)["elements"]
    print(f"OSM: {sum(x['tags'].get('power') == 'substation' for x in el)} subestaciones, "
          f"{sum(x['tags'].get('power') == 'line' for x in el)} líneas")
