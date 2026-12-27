"""Mapas de erosión de suelos de CIREN (MINAGRI), publicados en IDE Minagri."""
from __future__ import annotations

from collections import defaultdict

from shapely.geometry import shape

from ..arcgis import leer_capa
from ..comun import DATOS, escribir_csv, escribir_geojson, leer_geojson
from ..recorte import UTM19, proyectar, recortar
from .geo import CAJA

SERVICIO = "https://esri.ciren.cl/server/rest/services/IDEMINAGRI/EROSION/MapServer/"
DIRECTORIO = DATOS / "suelo"
# mapa: capas de Valparaíso, Metropolitana y O'Higgins, y campos de código y clase
MAPAS = {
    "erosion_actual": ((6, 7, 8), "codigo", "clase_eros"),
    "riesgo_erosion_actual": ((23, 24, 25), "riesgo", "clase"),
    "riesgo_erosion_potencial": ((40, 41, 42), "riesgo", "clase"),
}
TOLERANCIA_M = 60
COLUMNAS = ["mapa", "codigo", "clase", "superficie_ha", "ha_mapocho", "ha_maipo"]


def descargar_mapa(mapa: str) -> None:
    capas, codigo, clase = MAPAS[mapa]
    elementos = [e for c in capas
                 for e in leer_capa(f"{SERVICIO}{c}", campos=f"{codigo},{clase}", caja=CAJA, lote=500) if e["geometry"]]
    geometrias = proyectar([shape(e["geometry"]) for e in elementos], "EPSG:4326", UTM19)
    propiedades = [{"codigo": e["properties"][codigo], "clase": e["properties"][clase]} for e in elementos]
    escribir_geojson(DIRECTORIO / f"{mapa}.geojson", recortar(propiedades, geometrias, TOLERANCIA_M))


def resumir() -> list[dict]:
    """Superficie por mapa y clase, en toda la cuenca y por cauce."""
    filas = []
    for mapa in MAPAS:
        sumas = defaultdict(lambda: [0.0, 0.0, 0.0])
        for e in leer_geojson(DIRECTORIO / f"{mapa}.geojson"):
            p = e["properties"]
            for i, c in enumerate(COLUMNAS[3:]):
                sumas[p["codigo"], p["clase"]][i] += p[c]
        filas += [dict(zip(COLUMNAS, (mapa, *k, *(round(x, 1) for x in v)))) for k, v in sorted(sumas.items(), key=str)]
    return filas


def actualizar() -> str:
    for mapa in MAPAS:
        descargar_mapa(mapa)
    escribir_csv(DIRECTORIO / "erosion_resumen.csv", COLUMNAS, resumir())
    return f"{len(MAPAS)} mapas"
