"""Capas geoespaciales de la DGA, el MOP y la CNR, recortadas a la cuenca del Maipo (BNA 057)."""
from __future__ import annotations

import io
import zipfile
from datetime import datetime, timezone

import shapefile
from pyproj import Transformer

from ..arcgis import en_poligonos, leer_capa
from ..comun import (DATOS, ErrorFuente, cauce_principal, descargar, escribir_geojson,
                     interpretar_resultado, leer_geojson)

GEO = DATOS / "geo"
MAPOTECA = "https://dga.mop.gob.cl/uploads/sites/13/2024/07/"
MOP = "https://rest-sit.mop.gob.cl/arcgis/rest/services/"
RED_HIDRICA = MOP + "MAPA_BASE/RED_HIDROGRAFICA/MapServer/10"
ESTACIONES = MOP + "DGA/Red_Hidrometrica/MapServer/0"
CANALES = MOP + "DOH/Canales_CNR/MapServer/0"
BOCATOMAS = "https://esri.ciren.cl/server/rest/services/IDEMINAGRI/INFRAESTRUCTURA_RIEGO/MapServer/0"
AGUA_RURAL = MOP + "DOH/APR/MapServer/0"
CAJA = (-71.75, -34.35, -69.7, -32.85)  # oeste, sur, este, norte


def leer_shapefile(crudo: bytes) -> list[dict]:
    """Elementos de la cuenca 057 en un ZIP con shapefile en coordenadas geográficas."""
    with zipfile.ZipFile(io.BytesIO(crudo)) as z:
        partes = {n[-4:].lower(): n for n in z.namelist()}
        if not z.read(partes[".prj"]).startswith(b"GEOGCS"):
            raise ErrorFuente("el shapefile no está en coordenadas geográficas")
        lector = shapefile.Reader(shp=io.BytesIO(z.read(partes[".shp"])), dbf=io.BytesIO(z.read(partes[".dbf"])),
                                  encoding="utf-8")
        elementos = []
        for i, registro in enumerate(lector.iterRecords()):
            r = registro.as_dict()
            if str(r.get("COD_CUEN") or r.get("COD_BNA")).startswith("057"):
                elementos.append({"type": "Feature", "properties": r,
                                  "geometry": _redondear(lector.shape(i).__geo_interface__)})
    if not elementos:
        raise ErrorFuente("el shapefile no trae elementos de la cuenca 057")
    return elementos


def _redondear(geometria: dict) -> dict:
    def r(c):
        if isinstance(c[0], (int, float)):
            return [round(c[0], 5), round(c[1], 5)]
        puntos = [r(x) for x in c]
        return [p for i, p in enumerate(puntos) if i == 0 or p != puntos[i - 1]]
    coordenadas = r(geometria["coordinates"])
    if geometria["type"] == "Polygon":
        return {"type": "MultiPolygon", "coordinates": [coordenadas]}
    return {"type": geometria["type"], "coordinates": coordenadas}


def _cuenca() -> list[dict]:
    contorno = leer_geojson(GEO / "cuenca_maipo.geojson")
    if not contorno:
        raise ErrorFuente("falta datos/geo/cuenca_maipo.geojson: la fuente «cuencas» no se ha descargado")
    return contorno


def cuencas() -> str:
    """Cuenca del Maipo y sus subcuencas, de la Mapoteca Digital de la DGA."""
    contorno = leer_shapefile(descargar(MAPOTECA + "Cuencas_BNA-1.zip"))
    subcuencas = leer_shapefile(descargar(MAPOTECA + "SubCuencas_BNA-1.zip"))
    for e in contorno:
        e["properties"] = {"codigo": e["properties"]["COD_CUEN"], "nombre": e["properties"]["NOM_CUEN"]}
    for e in subcuencas:
        p = e["properties"]
        e["properties"] = {"codigo": p["COD_SUBC"], "nombre": p["NOM_SUBC"], "cauce": cauce_principal(p["COD_SUBC"])}
    subcuencas.sort(key=lambda e: e["properties"]["codigo"])
    escribir_geojson(GEO / "cuenca_maipo.geojson", contorno)
    escribir_geojson(GEO / "subcuencas.geojson", subcuencas)
    return f"{len(subcuencas)} subcuencas"


def indice_calidad() -> str:
    """Índice de Calidad de Aguas subterráneas 2014–2017 en sistemas de agua potable rural (DGA)."""
    puntos = leer_shapefile(descargar(MAPOTECA + "Indice_de_Calidad_de_Aguas.zip"))
    for e in puntos:
        p = e["properties"]
        e["properties"] = {
            "codigo_bna": p["COD_BNA"], "nombre": p["NOMBRE_BNA"], "comuna": p["COMUNA"], "acuifero": p["NOM_ACUIF"],
            "parametros": p["PARAMETROS"], "cauce": cauce_principal(p["COD_BNA"]),
            **{f"ica_{a}": interpretar_resultado(p[f"VAL_ICA_{a % 100}"])[0] for a in range(2014, 2018)},
            "ultima_categoria": p["CATEGORIA"],
        }
    puntos.sort(key=lambda e: e["properties"]["codigo_bna"])
    escribir_geojson(GEO / "indice_calidad_aguas.geojson", puntos)
    return f"{len(puntos)} puntos (2014–2017)"


def canales() -> str:
    """Canales de riego de la Comisión Nacional de Riego (MINAGRI), servidos por el MOP."""
    capa = leer_capa(CANALES, "CODCUENCA='057'", "CODCAN,NOMCAN,NOMFUENHID,LONGITUD_M,NOMCOM,CODSUBCUEN", tolerancia=0.0002)
    for e in capa:
        p = e["properties"]
        e["properties"] = {"codigo": p["CODCAN"], "nombre": p["NOMCAN"], "fuente_hidrica": p["NOMFUENHID"],
                           "longitud_m": p["LONGITUD_M"], "comuna": p["NOMCOM"],
                           "cauce": cauce_principal(p["CODSUBCUEN"])}
    capa.sort(key=lambda e: e["properties"]["codigo"] or "")
    escribir_geojson(GEO / "canales_riego.geojson", capa)
    return f"{len(capa)} canales"


def bocatomas() -> str:
    """Bocatomas en ríos y esteros: catastro de la DGA, publicado por la CNR en el servidor de CIREN.

    La posición que entrega el servidor está cruzada entre registros (queda a decenas de km del canal que nombra), así que
    se usan las coordenadas UTM del propio registro, convertidas desde PSAD56.
    """
    contorno = _cuenca()
    a_wgs84 = Transformer.from_crs("EPSG:24879", "EPSG:4326", always_xy=True)
    salida = []
    for e in leer_capa(BOCATOMAS, "cod_cuen='057'"):
        p = {k: None if v == "S/I" else v for k, v in e["properties"].items()}
        if (p["huso"], p["datum"]) != ("19S", "PSAD56"):
            raise ErrorFuente(f"bocatoma {p['cod_boc']}: coordenadas en {p['huso']} {p['datum']}, se esperaba 19S PSAD56")
        punto = [round(c, 5) for c in a_wgs84.transform(p["este"], p["norte"])]
        if en_poligonos(punto, contorno):
            salida.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": punto}, "properties": {
                "codigo": p["cod_boc"], "canal": p["nom_can"], "tipo": p["tip_boc"], "captacion": p["tip_cap"],
                "cauce": cauce_principal(p["cod_boc"])}})
    if not salida:
        raise ErrorFuente("ninguna bocatoma cae dentro de la cuenca")
    salida.sort(key=lambda e: e["properties"]["codigo"])
    escribir_geojson(GEO / "bocatomas.geojson", salida)
    return f"{len(salida)} bocatomas"


def agua_potable_rural() -> str:
    """Servicios sanitarios rurales (APR) dentro de la cuenca, del catastro de la DOH/SSR."""
    contorno = _cuenca()
    capa = [e for e in leer_capa(AGUA_RURAL, campos="ID_IDE,NOMBRE_SSR,COMUNA,CANT_ARR,BENEF_EST,CLAS_OP", caja=CAJA)
            if e["geometry"] and en_poligonos(e["geometry"]["coordinates"], contorno)]
    for e in capa:
        p = e["properties"]
        e["properties"] = {"codigo": p["ID_IDE"], "nombre": p["NOMBRE_SSR"], "comuna": p["COMUNA"],
                           "arranques": p["CANT_ARR"], "beneficiarios_estimados": p["BENEF_EST"], "tamano": p["CLAS_OP"]}
    if not capa:
        raise ErrorFuente("ningún sistema de agua potable rural cae dentro de la cuenca")
    capa.sort(key=lambda e: e["properties"]["codigo"] or "")
    escribir_geojson(GEO / "agua_potable_rural.geojson", capa)
    return f"{len(capa)} sistemas"


def red_hidrica() -> str:
    """Cauces del MOP con algún vértice dentro de la cuenca."""
    contorno = _cuenca()
    cauces = []
    for c in leer_capa(RED_HIDRICA, campos="OBJECTID,NOMBRE,TIPO", caja=CAJA, tolerancia=0.0005):
        if c["geometry"] and any(en_poligonos(t[len(t) // 2], contorno) for t in c["geometry"]["coordinates"]):
            c["properties"] = {"nombre": c["properties"]["NOMBRE"], "tipo": c["properties"]["TIPO"]}
            cauces.append(c)
    if not cauces:
        raise ErrorFuente("ningún cauce cae dentro de la cuenca")
    escribir_geojson(GEO / "red_hidrica.geojson", cauces)
    return f"{len(cauces)} tramos de cauce"


def _fecha(ms) -> str | None:
    try:
        f = datetime.fromtimestamp(ms / 1000, timezone.utc).date()
    except (TypeError, ValueError, OverflowError, OSError):
        return None
    return f.isoformat() if f.year < 2100 else None


def estaciones() -> str:
    """Red hidrométrica de la DGA: calidad, caudal, meteorología, niveles de pozo, nieve y embalses."""
    capa = leer_capa(ESTACIONES, "COD_BNA LIKE '057%'",
                     "COD_BNA,NOM_ESTACION,TIPO_ESTACION,ALTITUD,AREA_DRENAJE_KM2,FECHA_INSTALACION,FECHA_SUSPENSION")
    salida = []
    for e in capa:
        p = e["properties"]
        suspension = _fecha(p["FECHA_SUSPENSION"])
        e["properties"] = {
            "codigo_bna": p["COD_BNA"], "nombre": p["NOM_ESTACION"], "tipo": p["TIPO_ESTACION"],
            "cauce": cauce_principal(p["COD_BNA"]), "vigente": p["FECHA_SUSPENSION"] is None,
            "altitud_m": p["ALTITUD"], "area_drenaje_km2": p["AREA_DRENAJE_KM2"],
            "instalacion": _fecha(p["FECHA_INSTALACION"]), "suspension": suspension,
        }
        salida.append(e)
    salida.sort(key=lambda e: (e["properties"]["codigo_bna"], e["properties"]["tipo"] or ""))
    escribir_geojson(GEO / "estaciones_dga.geojson", salida)
    vigentes = sum(e["properties"]["vigente"] for e in salida)
    return f"{len(salida)} estaciones ({vigentes} vigentes)"
