"""Catálogo de datos.gob.cl: qué publican SISS, MINSAL, MINAGRI, MOP/DGA y MMA sobre agua.

Se escribe un CSV por organismo en datos/catalogo/. Si un organismo no publica nada, su CSV queda solo con encabezado.
"""
from __future__ import annotations

import re
import unicodedata
import urllib.parse
from pathlib import Path

from ..comun import DATOS, ErrorFuente, descargar_json, escribir_csv

API = "https://datos.gob.cl/api/3/action/package_search"
DIRECTORIO = DATOS / "catalogo"
COLUMNAS = ["conjunto", "recurso", "formato", "modificado", "url", "pagina"]
CONSULTAS = ("organization:superintendencia_de_servicios_sanitarios", "organization:ministerio_de_salud",
             "organization:subsecretaria_del_medio_ambiente", "calidad agua", "agua potable", "aguas servidas",
             "riego", "recursos hídricos", "Dirección General de Aguas")
ORGANISMOS = {"SISS": r"servicios sanitarios", "DGA/MOP": r"direccion general de aguas|obras publicas",
              "MINSAL": r"^ministerio de salud|salud publica", "MINAGRI": r"agricultura|agrari|agricola|riego|ciren|odepa|recursos naturales|indap|conaf", "MMA": r"medio ambiente"}
TEMA = re.compile(r"\bagua|\briles\b|\bptas\b|sanitari|riego|agrodata|hidri|hidro|cuenca|embalse|canales|acuifero|vegas")
PAGINA = 500


def _plano(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()


def organismo(titulo: str) -> str | None:
    return next((o for o, patron in ORGANISMOS.items() if re.search(patron, _plano(titulo))), None)


def ruta(organismo: str) -> Path:
    return DIRECTORIO / f"{organismo.lower().replace('/', '_')}.csv"


def convertir(paquetes: list[dict]) -> dict[str, list[dict]]:
    """Archivos sobre agua, agrupados por organismo."""
    filas = {o: [] for o in ORGANISMOS}
    for p in paquetes:
        quien = organismo((p.get("organization") or {}).get("title", ""))
        if not quien or not TEMA.search(_plano(p["title"])):
            continue
        for r in p.get("resources") or []:
            if not r.get("url"):
                continue
            filas[quien].append({
                "conjunto": " ".join(p["title"].split()),
                "recurso": " ".join((r.get("name") or "").split()), "formato": (r.get("format") or "").upper(),
                "modificado": (r.get("last_modified") or r.get("created") or p.get("metadata_modified") or "")[:10],
                "url": r.get("url") or "", "pagina": f"https://datos.gob.cl/dataset/{p['name']}",
            })
    for lista in filas.values():
        lista.sort(key=lambda f: [f[c] for c in COLUMNAS])
    return filas


def actualizar() -> str:
    paquetes = {}
    for consulta in CONSULTAS:
        inicio = 0
        while True:
            r = descargar_json(f"{API}?" + urllib.parse.urlencode({"q": consulta, "rows": PAGINA, "start": inicio}))
            if not r.get("success"):
                raise ErrorFuente(f"datos.gob.cl: {r.get('error')}")
            lote = r["result"]["results"]
            paquetes |= {p["id"]: p for p in lote}
            inicio += len(lote)
            if not lote or inicio >= r["result"]["count"]:
                break
    filas = convertir(list(paquetes.values()))
    if not any(filas.values()):
        raise ErrorFuente("datos.gob.cl no devolvió conjuntos de los organismos buscados")
    for quien, lista in filas.items():
        escribir_csv(ruta(quien), COLUMNAS, lista)
    return "; ".join(f"{quien}: {len({f['pagina'] for f in lista})}" for quien, lista in filas.items()) + " (conjuntos)"
