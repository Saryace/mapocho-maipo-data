"""Mapas del README: bloques ```geojson, que GitHub dibuja como mapas interactivos. Hay uno por fuente de calidad del agua y
otro con la infraestructura de la cuenca.

Van embebidos en el README, por lo que se mantienen livianos: geometrías muy simplificadas y pocas propiedades.
"""
from __future__ import annotations

import json

import shapely
from shapely.geometry import Point, shape

from .comun import leer_csv, leer_geojson
from .fuentes import dga_linea, dga_visor, geo

TOLERANCIA = 0.005  # grados, unos 500 m
KM_CANAL = 5  # en el mapa van solo los canales más largos; el archivo los trae todos
COLORES = {"canal": "#2a9d8f", "bocatoma": "#d1495b", "estacion": "#1d3557", "apr": "#e9a13b"}
VISOR = {"Potencial de Hidrógeno": "pH", "Conductividad Eléctrica": "CE (µS/cm)", "Cobre Total": "Cobre total (mg/L)",
         "Manganeso Total": "Manganeso total (mg/L)"}
LINEA = {"caudal_m3s": "Caudal (m³/s)", "ph": "pH", "conductividad_us_cm": "CE (µS/cm)",
         "turbiedad_ntu": "Turbiedad (NTU)", "temperatura_agua_c": "Temp. agua (°C)"}
# estaciones en línea que no están en la capa de la DGA: se ubican con otra del mismo lugar
UBICACION_APROXIMADA = {"05737029": "05737002"}


def _elemento(geometria, propiedades: dict) -> dict:
    grilla = 0.0001 if geometria.geom_type == "Point" else 0.001
    return {"type": "Feature", "properties": propiedades,
            "geometry": json.loads(shapely.to_geojson(shapely.set_precision(geometria, grilla)))}


def _rios() -> list[dict]:
    salida = []
    for rio in ("Río Maipo", "Río Mapocho"):
        tramos = [shape(r["geometry"]) for r in leer_geojson(geo.GEO / "red_hidrica.geojson") if r["properties"]["nombre"] == rio]
        if tramos:
            linea = shapely.line_merge(shapely.union_all(tramos)).simplify(TOLERANCIA / 2)
            salida.append(_elemento(linea, {"Río": rio}))
    return salida


def _bloque(elementos: list[dict]) -> str:
    coleccion = {"type": "FeatureCollection", "features": elementos}
    return "```geojson\n" + json.dumps(coleccion, ensure_ascii=False, separators=(",", ":")) + "\n```"


def visor() -> str:
    """Estaciones del visor ciudadano con su última medición. Omite las que el visor publica sin ubicación."""
    ultimas: dict[tuple, dict] = {}
    for f in leer_csv(dga_visor.MEDICIONES):
        if f["parametro"] in VISOR and f["valor"]:
            propias = ultimas.setdefault((f["estacion"], f["organismo"]), {})
            if f["fecha"] >= propias.get(f["parametro"], ("",))[0]:
                propias[f["parametro"]] = (f["fecha"], f"{f['calificador']} {f['valor']}".strip().replace(".", ","))
    puntos = []
    for e in leer_csv(dga_visor.ESTACIONES):
        if e["longitud"]:
            valores = ultimas.get((e["estacion"], e["organismo"]), {})
            puntos.append(_elemento(Point(float(e["longitud"]), float(e["latitud"])), {
                "Fuente": "Visor ciudadano", "Estación": e["estacion"], "Informa": e["organismo"], "Tipo": e["tipo"],
                "Última muestra": e["hasta"],
                **{n: f"{valores[p][1]} ({valores[p][0]})" for p, n in VISOR.items() if p in valores}}))
    return _bloque(_rios() + puntos) if puntos else "_Sin datos todavía._"


def en_linea() -> str:
    """Estaciones del Sistema Hidrométrico en Línea con la última lectura de cada variable."""
    red = {e["properties"]["codigo_bna"]: e["geometry"] for e in leer_geojson(geo.GEO / "estaciones_dga.geojson")}
    ultimas: dict[str, dict] = {}
    for archivo in sorted(dga_linea.DIRECTORIO.glob("*.csv"))[-2:]:
        for f in leer_csv(archivo):  # viene ordenado por fecha
            for v, n in LINEA.items():
                if f[v]:
                    ultimas.setdefault(f["codigo_bna"], {})[n] = f"{f[v].replace('.', ',')} ({f['fecha_hora'].replace('T', ' ')})"
    puntos = []
    for codigo, nombre in dga_linea.ESTACIONES.items():
        corto = codigo[:8]
        geometria = red.get(corto) or red.get(UBICACION_APROXIMADA.get(corto))
        if geometria and codigo in ultimas:
            aviso = {} if corto in red else {"Ubicación": "aproximada, de una estación anterior del mismo lugar"}
            puntos.append(_elemento(shape(geometria), {"Fuente": "Sistema Hidrométrico en Línea", "Estación": nombre,
                                                       "Código BNA": codigo, **aviso, **ultimas[codigo]}))
    return _bloque(_rios() + puntos) if puntos else "_Sin datos todavía._"


def cuenca() -> str:
    """Infraestructura y límites de la cuenca, sin mediciones de calidad del agua."""
    subcuencas = leer_geojson(geo.GEO / "subcuencas.geojson")
    if not subcuencas:
        return "_Sin datos todavía._"
    bordes = shapely.coverage_simplify([shape(s["geometry"]) for s in subcuencas], TOLERANCIA)
    elementos = [_elemento(g, {"Subcuenca": " ".join(s["properties"]["nombre"].split()), "Cauce": s["properties"]["cauce"],
                               "fill-opacity": 0.05})
                 for s, g in zip(subcuencas, bordes)] + _rios()
    for e in leer_geojson(geo.GEO / "canales_riego.geojson"):
        if (e["properties"]["longitud_m"] or 0) >= KM_CANAL * 1000:
            elementos.append(_elemento(shape(e["geometry"]).simplify(TOLERANCIA / 2),
                                       {"Canal de riego": e["properties"]["nombre"], "stroke": COLORES["canal"]}))
    for e in leer_geojson(geo.GEO / "bocatomas.geojson"):
        tipo = {"Tipo": e["properties"]["tipo"]} if e["properties"]["tipo"] else {}
        elementos.append(_elemento(shape(e["geometry"]), {"Bocatoma": e["properties"]["canal"], **tipo,
                                                          "marker-color": COLORES["bocatoma"]}))
    estaciones: dict[str, tuple] = {}  # una estación figura una vez por cada tipo de medición
    for e in leer_geojson(geo.GEO / "estaciones_dga.geojson"):
        if e["properties"]["vigente"]:
            estaciones.setdefault(e["properties"]["codigo_bna"], (e, []))[1].append(e["properties"]["tipo"] or "Sin tipo")
    for codigo, (e, tipos) in estaciones.items():
        elementos.append(_elemento(shape(e["geometry"]), {"Estación DGA": e["properties"]["nombre"], "Código BNA": codigo,
                                                          "Tipo": ", ".join(tipos), "marker-color": COLORES["estacion"]}))
    for e in leer_geojson(geo.GEO / "agua_potable_rural.geojson"):
        elementos.append(_elemento(shape(e["geometry"]), {"Agua potable rural": e["properties"]["nombre"],
                                                          "marker-color": COLORES["apr"]}))
    return _bloque(elementos)
