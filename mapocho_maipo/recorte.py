"""Recorte de polígonos a la cuenca, simplificación y superficies."""
from __future__ import annotations

import json

import pyproj
import shapely
from shapely.geometry import shape

from .comun import DATOS, ErrorFuente, leer_geojson

UTM19 = "EPSG:32719"
MINIMO_HA = 0.01


def proyectar(geometrias, origen: str, destino: str):
    t = pyproj.Transformer.from_crs(origen, destino, always_xy=True)
    return shapely.transform(geometrias, t.transform, interleaved=False)


def _solo_poligonos(g):
    return shapely.union_all([p for p in shapely.get_parts(g) if p.geom_type in ("Polygon", "MultiPolygon")])


def cauces() -> dict:
    """Contorno en UTM 19S de las subcuencas del Mapocho y del Maipo; juntas forman la cuenca."""
    grupos = {}
    for e in leer_geojson(DATOS / "geo" / "subcuencas.geojson"):
        grupos.setdefault(e["properties"]["cauce"], []).append(shape(e["geometry"]))
    if not grupos:
        raise ErrorFuente("falta datos/geo/subcuencas.geojson: la fuente «cuencas» no se ha descargado")
    return {c: shapely.make_valid(proyectar(shapely.union_all(shapely.make_valid(g)), "EPSG:4326", UTM19))
            for c, g in grupos.items()}


def recortar(propiedades: list[dict], geometrias, tolerancia_m: float) -> list[dict]:
    """Recorta polígonos en UTM 19S a la cuenca y agrega la superficie, medida antes de simplificar.

    `ha_mapocho` y `ha_maipo` reparten la superficie entre ambos cauces.
    """
    zonas = cauces()
    cuenca = shapely.union_all(list(zonas.values()))
    shapely.prepare(cuenca)
    dentro, atributos = [], []
    for p, g in zip(propiedades, shapely.make_valid(geometrias)):
        if not cuenca.intersects(g):
            continue
        g = _solo_poligonos(g if cuenca.contains(g) else cuenca.intersection(g))
        if g.area / 1e4 < MINIMO_HA:
            continue
        superficies = {f"ha_{c.lower()}": round(z.intersection(g).area / 1e4, 2) for c, z in sorted(zonas.items())}
        dentro.append(g)
        atributos.append(p | {"superficie_ha": round(g.area / 1e4, 2)} | superficies)
    if not dentro:
        raise ErrorFuente("ningún polígono cae dentro de la cuenca")
    # simplifica los bordes compartidos una sola vez, para no abrir huecos entre polígonos vecinos
    simples = proyectar(shapely.coverage_simplify(dentro, tolerancia_m), UTM19, "EPSG:4326")
    simples = shapely.set_precision(simples, 1e-5, mode="pointwise")
    return [{"type": "Feature", "properties": p, "geometry": json.loads(shapely.to_geojson(g))}
            for p, g in zip(atributos, simples)]
