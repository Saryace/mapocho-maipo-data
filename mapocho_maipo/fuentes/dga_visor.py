"""Visor ciudadano de calidad de aguas (MOP): respaldo de todas sus mediciones.

El visor se arma con planillas Excel que no están publicadas; `meta.json` solo da sus nombres. Su contenido sí se
publica, en un JSON por estación, y eso es lo que se guarda aquí.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from ..comun import DATOS, ErrorFuente, descargar_json, escribir_csv, escribir_si_cambia

SITIO = "https://snia.mop.gob.cl/calidad-de-las-aguas/"
MEDICIONES = DATOS / "calidad" / "visor_mediciones.csv"
ESTACIONES = DATOS / "calidad" / "visor_estaciones.csv"
ORIGEN = DATOS / "calidad" / "visor_origen.json"
COL_MEDICIONES = ["estacion", "organismo", "parametro", "fecha", "hora", "calificador", "valor", "unidad", "texto"]
COL_ESTACIONES = ["estacion", "organismo", "tipo", "longitud", "latitud", "mediciones", "desde", "hasta"]
CALIFICADORES = ("", "<", ">")
SIMULTANEAS = 4  # pocas a la vez, para no apurar al servidor


def fecha_hora(dias: float) -> tuple[str, str]:
    """El visor cuenta días desde 1970, con la hora como fracción. Sin fracción, la hora no fue informada."""
    entero, minutos = divmod(round(dias * 1440), 1440)
    hora = f"{minutos // 60:02d}:{minutos % 60:02d}" if minutos else ""
    return (date(1970, 1, 1) + timedelta(days=entero)).isoformat(), hora


def convertir(estacion: dict, historia: dict, parametros: dict[int, dict]) -> list[dict]:
    filas = []
    for serie in historia["p"]:
        parametro = parametros[serie["k"]]
        for dias, valor, comparador, *texto in serie["r"]:
            fecha, hora = fecha_hora(dias)
            filas.append({
                "estacion": estacion["n"], "organismo": estacion["o"], "parametro": parametro["label"],
                "fecha": fecha, "hora": hora,
                "calificador": "sin_dato" if valor is None else CALIFICADORES[comparador],
                "valor": "" if valor is None else valor, "unidad": parametro["unit"],
                "texto": (texto[0] or "") if texto else "",
            })
    return filas


def actualizar() -> str:
    meta = descargar_json(SITIO + "data/meta.json")
    parametros = {p["i"]: p for p in meta["params"]}
    estaciones = sorted(meta["stations"], key=lambda e: (e["n"], e["o"]))
    with ThreadPoolExecutor(SIMULTANEAS) as grupo:
        historias = list(grupo.map(lambda e: descargar_json(f"{SITIO}data/h/{e['id']}.json"), estaciones))
    filas = [f for e, h in zip(estaciones, historias) for f in convertir(e, h, parametros)]
    esperadas = meta["totals"]["rows"]
    if not filas or len(filas) != esperadas:  # descarga a medias: mejor conservar el respaldo anterior
        raise ErrorFuente(f"el visor declara {esperadas} mediciones y se leyeron {len(filas)}")
    # orden propio y estable, para que el historial de git muestre solo lo que cambió
    filas.sort(key=lambda f: (*(f[c] for c in COL_MEDICIONES[:5]), str(f["valor"]), f["calificador"], f["texto"]))
    escribir_csv(MEDICIONES, COL_MEDICIONES, filas)
    escribir_csv(ESTACIONES, COL_ESTACIONES, [{
        "estacion": e["n"], "organismo": e["o"], "tipo": e["b"],
        "longitud": e.get("x", "") if e["loc"] else "", "latitud": e.get("y", "") if e["loc"] else "",
        "mediciones": e["r"], "desde": fecha_hora(e["f"])[0], "hasta": fecha_hora(e["l"])[0]} for e in estaciones])
    origen = {
        "planillas": [p.strip() for p in meta["source"].split(" + ")],
        "mediciones": len(filas), "parametros": len(parametros), "estaciones": len(estaciones),
        "desde": min(f["fecha"] for f in filas), "hasta": max(f["fecha"] for f in filas),
        "organismos": {o["label"]: o["n"] for o in meta["origins"]},
    }
    escribir_si_cambia(ORIGEN, json.dumps(origen, ensure_ascii=False, indent=1) + "\n")
    return f"{len(estaciones)} estaciones, {len(filas)} mediciones, última muestra {origen['hasta']}"
