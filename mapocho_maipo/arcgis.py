"""Lectura de capas ArcGIS REST y conversión de Esri JSON a GeoJSON."""
from __future__ import annotations

import json
import urllib.parse

from .comun import ErrorFuente, descargar_json

LOTE = 200


def _consultar(capa: str, campos: dict) -> dict:
    r = descargar_json(capa + "/query", {"f": "json", **campos})
    if "error" in r:
        raise ErrorFuente(f"{capa}: {r['error']}")
    return r


def leer_capa(capa: str, donde: str = "1=1", campos: str = "*", caja: tuple | None = None,
              tolerancia: float | None = None, lote: int = LOTE) -> list[dict]:
    """Descarga una capa completa como elementos GeoJSON en WGS84.

    Pide primero los identificadores y luego los registros por lotes: el servidor del MOP
    ignora `resultOffset`, así que la paginación normal repetiría siempre la primera página.
    """
    filtro = {"where": donde, "returnIdsOnly": "true"}
    if caja:
        filtro |= {"geometry": ",".join(map(str, caja)), "geometryType": "esriGeometryEnvelope",
                   "inSR": "4326", "spatialRel": "esriSpatialRelIntersects"}
    ids = sorted(_consultar(capa, filtro).get("objectIds") or [])
    if not ids:
        raise ErrorFuente(f"{capa}: la consulta {donde!r} no devolvió elementos")
    elementos = []
    for i in range(0, len(ids), lote):
        pedido = {"objectIds": ",".join(map(str, ids[i:i + lote])), "outFields": campos,
                  "returnGeometry": "true", "outSR": "4326", "geometryPrecision": "5"}
        if tolerancia:
            pedido["maxAllowableOffset"] = str(tolerancia)
        elementos += [a_geojson(e) for e in _consultar(capa, pedido)["features"]]
    if len(elementos) != len(ids):
        raise ErrorFuente(f"{capa}: llegaron {len(elementos)} de {len(ids)} elementos")
    return elementos


def a_geojson(e: dict) -> dict:
    g = e.get("geometry") or {}
    if "x" in g:
        geometria = {"type": "Point", "coordinates": [g["x"], g["y"]]}
    elif g.get("paths"):
        geometria = {"type": "MultiLineString", "coordinates": g["paths"]}
    elif g.get("rings"):
        geometria = _poligonos(g["rings"])
    else:
        geometria = None
    propiedades = {k: v.strip() if isinstance(v, str) else v for k, v in e["attributes"].items()}
    return {"type": "Feature", "properties": propiedades, "geometry": geometria}


def _area(anillo: list) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(anillo, anillo[1:])) / 2


def _poligonos(anillos: list) -> dict:
    """En Esri los anillos exteriores van en sentido horario y los agujeros al revés."""
    exteriores = [[a] for a in anillos if _area(a) <= 0]
    agujeros = [a for a in anillos if _area(a) > 0]
    if not exteriores:
        exteriores, agujeros = [[a] for a in agujeros], []
    for h in agujeros:
        dueno = next((p for p in exteriores if en_anillo(h[0], p[0])), exteriores[0])
        dueno.append(h)
    # GeoJSON (RFC 7946) usa la orientación contraria
    return {"type": "MultiPolygon", "coordinates": [[r[::-1] for r in p] for p in exteriores]}


def en_anillo(punto: list, anillo: list) -> bool:
    x, y = punto[:2]
    dentro = False
    for (x1, y1, *_), (x2, y2, *_) in zip(anillo, anillo[1:]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            dentro = not dentro
    return dentro


def en_poligonos(punto: list, elementos: list[dict]) -> bool:
    return any(en_anillo(punto, p[0]) and not any(en_anillo(punto, h) for h in p[1:])
               for e in elementos for p in e["geometry"]["coordinates"])
