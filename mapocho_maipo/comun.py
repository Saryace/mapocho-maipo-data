"""Red, escritura de archivos y utilidades compartidas por las fuentes."""
from __future__ import annotations

import csv
import io
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos"
CHILE = ZoneInfo("America/Santiago")
AGENTE = "mapocho-maipo-data/0.1 (descarga diaria de datos publicos)"
ESPERAS = (3, 10)


class ErrorFuente(RuntimeError):
    """La fuente respondió algo que no se puede usar."""


def ahora() -> datetime:
    return datetime.now(CHILE)


def descargar(url: str, campos: dict | None = None, abridor=None, tiempo: int = 90) -> bytes:
    """GET (o POST si hay `campos`) con reintentos ante fallas de red y errores 5xx."""
    cuerpo = urllib.parse.urlencode(campos).encode() if campos is not None else None
    abrir = abridor.open if abridor else urllib.request.urlopen
    for espera in (*ESPERAS, None):
        try:
            pedido = urllib.request.Request(url, cuerpo, {"User-Agent": AGENTE})
            with abrir(pedido, timeout=tiempo) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 or espera is None:
                raise
        except OSError:
            if espera is None:
                raise
        time.sleep(espera)
    raise AssertionError("inalcanzable")


def descargar_json(url: str, campos: dict | None = None):
    crudo = descargar(url, campos)
    try:
        return json.loads(crudo)
    except ValueError as e:
        raise ErrorFuente(f"{url} no devolvió JSON: {crudo[:80]!r}") from e


def escribir_si_cambia(ruta: Path, texto: str) -> bool:
    """Escribe solo si el contenido cambió, para no ensuciar el historial de git."""
    if ruta.exists() and ruta.read_text(encoding="utf-8") == texto:
        return False
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(texto, encoding="utf-8", newline="")
    temporal.replace(ruta)
    return True


def escribir_csv(ruta: Path, columnas: list[str], filas: list[dict]) -> bool:
    salida = io.StringIO()
    w = csv.DictWriter(salida, columnas, lineterminator="\n")
    w.writeheader()
    w.writerows(filas)
    return escribir_si_cambia(ruta, salida.getvalue())


def leer_csv(ruta: Path) -> list[dict]:
    if not ruta.exists():
        return []
    with open(ruta, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def escribir_geojson(ruta: Path, elementos: list[dict]) -> bool:
    """Un elemento por línea: los cambios se leen bien en un diff."""
    lineas = ",\n".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in elementos)
    return escribir_si_cambia(ruta, '{"type":"FeatureCollection","features":[\n' + lineas + "\n]}\n")


def leer_geojson(ruta: Path) -> list[dict]:
    return json.loads(ruta.read_text(encoding="utf-8"))["features"] if ruta.exists() else []


def interpretar_resultado(texto: str) -> tuple[float | None, str]:
    """Convierte un resultado de laboratorio («< 0,080», «1.567,0») en (valor, calificador).

    Con calificador «<» el valor es el límite de detección, no una concentración medida.
    """
    t = str(texto).strip()
    m = re.fullmatch(r"([<>]?)\s*(-?[\d.]*,?\d+)\s*(?:°C)?", t)
    if not m:
        return None, "sin_dato"
    numero = m.group(2)
    if "," in numero:
        numero = numero.replace(".", "").replace(",", ".")
    try:
        return float(numero), m.group(1)
    except ValueError:
        return None, "sin_dato"


def cauce_principal(codigo_bna: str) -> str:
    """Mapocho = subcuencas BNA 0572 (alto) y 0573 (bajo); el resto de la cuenca 057 es Maipo."""
    return "Mapocho" if str(codigo_bna)[:4] in ("0572", "0573") else "Maipo"
