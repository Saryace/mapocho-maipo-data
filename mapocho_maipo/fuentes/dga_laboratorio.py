"""Informes de ensayo del Laboratorio Ambiental de la DGA (agua superficial y canales)."""
from __future__ import annotations

from ..comun import DATOS, ErrorFuente, descargar_json, escribir_csv, interpretar_resultado

SITIO = "https://sniaqa.mop.gob.cl/informes-laboratorio-ambiental/"
CATALOGO = SITIO + "api/datos/informes.json"
RUTA = DATOS / "calidad" / "dga_laboratorio.csv"
COLUMNAS = ["informe", "fecha_emision", "fecha", "hora", "codigo_bna", "lugar", "clave", "parametro",
            "resultado", "calificador", "valor", "unidad"]


def _iso(fecha: str) -> str:
    d, m, a = fecha.split("-")
    return f"{a}-{m}-{d}"


def convertir(catalogo: dict) -> list[dict]:
    filas = []
    for inf in catalogo["informes"]:
        for i, est in enumerate(inf["estaciones"]):
            for p in inf["parametros"]:
                valor, calificador = interpretar_resultado(p["valores"][i])
                filas.append({
                    "informe": inf["numero"], "fecha_emision": _iso(inf["fechaEmision"]),
                    "fecha": _iso(est["fecha"]), "hora": est["hora"].zfill(5),
                    "codigo_bna": est.get("codigo") or "", "lugar": est["nombre"].strip(),
                    "clave": p["clave"], "parametro": p["nombre"], "resultado": p["valores"][i],
                    "calificador": calificador, "valor": "" if valor is None else valor, "unidad": p["unidad"],
                })
    filas.sort(key=lambda f: (f["fecha"], f["hora"], f["informe"], f["lugar"], f["clave"]))
    return filas


def actualizar() -> str:
    catalogo = descargar_json(CATALOGO)
    filas = convertir(catalogo)
    if not filas:
        raise ErrorFuente("el catálogo del laboratorio llegó vacío")
    escribir_csv(RUTA, COLUMNAS, filas)
    return f"{len(catalogo['informes'])} informes, {len(filas)} resultados, última muestra {filas[-1]['fecha']}"
