"""python -m mapocho_maipo.importar_suelos Suelos_RM_V.kmz

Convierte el KMZ del Estudio Agrológico de CIREN (RM y Valparaíso) en datos/suelo/estudio_agrologico_ciren.*
Es una importación manual, de una sola vez. El KMZ original (61 MB) no se guarda en el repositorio.

El archivo no cumple el estándar KML: sus coordenadas están en metros (UTM 19S, WGS84) y no en grados, por lo que
Google Earth y otros visores no lo ubican bien.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from shapely.geometry import MultiPolygon, Polygon

from .comun import DATOS, ErrorFuente, ahora, escribir_csv, escribir_geojson, escribir_si_cambia
from .recorte import recortar

DIRECTORIO = DATOS / "suelo"
TOLERANCIA_M = 20
KML = "{http://www.opengis.net/kml/2.2}"
CAMPOS = {"mslink": "id", "simbseri": "simbolo", "nombseri": "serie", "descvari": "variante",
          "descprof": "profundidad", "textprof": "profundidad_rango", "descpend": "pendiente",
          "textpend": "pendiente_rango", "desceros": "erosion", "textcaus": "clase_uso",
          "textsuca": "subclase_uso", "descsuca": "limitante", "porcpoli": "porcentaje"}


def _anillo(e) -> list[tuple[float, float]]:
    return [tuple(map(float, p.split(",")[:2])) for p in e.find(f".//{KML}coordinates").text.split()]


def leer(kmz) -> tuple[list[dict], list]:
    propiedades, geometrias = [], []
    with zipfile.ZipFile(kmz) as z, z.open("doc.kml") as f:
        for _, e in ET.iterparse(f):
            if e.tag != KML + "Placemark":
                continue
            celdas = [html.unescape(c).strip() for c in re.findall(r"<td>([^<]*)</td>", e.find(KML + "description").text)]
            tabla = celdas[celdas.index("FID"):]
            atributos = dict(zip(tabla[::2], tabla[1::2]))
            propiedades.append({nuevo: atributos[viejo] for viejo, nuevo in CAMPOS.items()})
            geometrias.append(MultiPolygon([
                Polygon(_anillo(p.find(KML + "outerBoundaryIs")), [_anillo(h) for h in p.findall(KML + "innerBoundaryIs")])
                for p in e.iter(KML + "Polygon")]))
            e.clear()
    x, y = geometrias[0].geoms[0].exterior.coords[0]
    if not (150_000 < x < 850_000 and 6_000_000 < y < 7_000_000):
        raise ErrorFuente("las coordenadas del KMZ no parecen UTM 19S")
    return propiedades, geometrias


def main(ruta: str) -> None:
    propiedades, geometrias = leer(ruta)
    elementos = recortar(propiedades, geometrias, TOLERANCIA_M)
    elementos.sort(key=lambda e: e["properties"]["id"])
    escribir_geojson(DIRECTORIO / "estudio_agrologico_ciren.geojson", elementos)
    escribir_csv(DIRECTORIO / "estudio_agrologico_ciren.csv", list(elementos[0]["properties"]), [e["properties"] for e in elementos])
    escribir_si_cambia(DIRECTORIO / "estudio_agrologico_ciren.meta.json", json.dumps({
        "fuente": "Estudio Agrológico, CIREN", "archivo": Path(ruta).name, "sha256": hashlib.sha256(Path(ruta).read_bytes()).hexdigest(),
        "importado": f"{ahora():%Y-%m-%d}", "poligonos_originales": len(propiedades), "poligonos_en_la_cuenca": len(elementos),
    }, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(elementos)} de {len(propiedades)} polígonos dentro de la cuenca")


if __name__ == "__main__":
    main(sys.argv[1])
