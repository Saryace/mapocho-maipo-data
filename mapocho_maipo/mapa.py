"""Mapa del README: un bloque ```geojson, que GitHub dibuja como mapa interactivo.

Va embebido en el README, por lo que se mantiene liviano: geometrías muy simplificadas y pocas propiedades.
"""
from __future__ import annotations

import json

import shapely
from shapely.geometry import shape

from .comun import cauce_principal, leer_csv, leer_geojson
from .fuentes import dga_laboratorio, geo

TOLERANCIA = 0.005  # grados, unos 500 m
PARAMETROS = {"ph": "pH", "conductividad": "CE (µS/cm)", "SO4-2": "Sulfato (mg/L)", "Cu": "Cobre total (mg/L)",
              "Mn": "Manganeso total (mg/L)", "Fe": "Hierro total (mg/L)", "As": "Arsénico total (mg/L)"}


def _elemento(geometria, propiedades: dict) -> dict:
    grilla = 0.0001 if geometria.geom_type == "Point" else 0.001
    return {"type": "Feature", "properties": propiedades,
            "geometry": json.loads(shapely.to_geojson(shapely.set_precision(geometria, grilla)))}


def estaciones() -> list[dict]:
    """Última medición por estación. Omite muestras sin código BNA: no se conoce su ubicación."""
    red = {}
    for e in leer_geojson(geo.GEO / "estaciones_dga.geojson"):
        red.setdefault(e["properties"]["codigo_bna"][:8], e)
    ultimas: dict[str, dict] = {}
    for f in leer_csv(dga_laboratorio.RUTA):  # viene ordenado por fecha
        codigo = f["codigo_bna"][:8]
        if codigo in red and f["valor"] and f["clave"] in PARAMETROS:
            ultimas.setdefault(codigo, {})[f["clave"]] = f"{f['resultado']} ({f['fecha']})"
    return [_elemento(shape(red[c]["geometry"]), {"Estación": red[c]["properties"]["nombre"], "Código BNA": c,
                                                  "Cauce": cauce_principal(c),
                                                  **{n: v[k] for k, n in PARAMETROS.items() if k in v}})
            for c, v in sorted(ultimas.items())]


def bloque() -> str:
    subcuencas = leer_geojson(geo.GEO / "subcuencas.geojson")
    if not subcuencas:
        return "_Sin datos todavía._"
    bordes = shapely.coverage_simplify([shape(s["geometry"]) for s in subcuencas], TOLERANCIA)
    elementos = [_elemento(g, {"Subcuenca": " ".join(s["properties"]["nombre"].split()), "Cauce": s["properties"]["cauce"]})
                 for s, g in zip(subcuencas, bordes)]
    for rio in ("Río Maipo", "Río Mapocho"):
        tramos = [shape(r["geometry"]) for r in leer_geojson(geo.GEO / "red_hidrica.geojson") if r["properties"]["nombre"] == rio]
        if tramos:
            linea = shapely.line_merge(shapely.union_all(tramos)).simplify(TOLERANCIA / 2)
            elementos.append(_elemento(linea, {"Río": rio}))
    coleccion = {"type": "FeatureCollection", "features": elementos + estaciones()}
    return "```geojson\n" + json.dumps(coleccion, ensure_ascii=False, separators=(",", ":")) + "\n```"
