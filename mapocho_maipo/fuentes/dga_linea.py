"""Sistema Hidrométrico en Línea de la DGA: valores instantáneos, preliminares.

No tiene API: se envía el formulario público y se leen las tablas HTML paginadas.
"""
from __future__ import annotations

import html
import http.cookiejar
import re
import time
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from ..comun import DATOS, ErrorFuente, ahora, descargar, escribir_csv, leer_csv

BASE = "https://snia.mop.gob.cl/dgasat/pages/dgasat_param/"
DIRECTORIO = DATOS / "calidad" / "dga_en_linea"
DIAS_INICIALES, DIAS_DIARIOS = 60, 10  # el traslape cubre caídas de varios días; lo repetido se reemplaza
SIMULTANEAS = 2  # estaciones a la vez
ESTACIONES = {
    "05722002-3": "Río Mapocho en Los Almendros",
    "05737029-7": "Río Mapocho en Rinconada de Maipú",
    "05710001-K": "Río Maipo en El Manzano",
    "05748001-7": "Río Maipo en Cabimbao",
}
# en las tablas el rótulo viene precedido por el nombre del río: «RIO MAPOCHO PH (ph)»
VARIABLES = {"caudal_m3s": r"\bcaudal\b", "conductividad_us_cm": r"\bconductiv", "ph": r"\bph\b",
             "turbiedad_ntu": r"\bturb", "temperatura_agua_c": r"\btemp\S*\s*agua"}
COLUMNAS = ["codigo_bna", "fecha_hora", *VARIABLES]


def _texto(celda: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", celda)).split())


def decodificar(crudo: bytes) -> str:
    try:
        return crudo.decode("utf-8")
    except UnicodeDecodeError:
        return crudo.decode("latin-1")


def variable(rotulo: str) -> str | None:
    return next((v for v, patron in VARIABLES.items() if re.search(patron, rotulo.strip(), re.I)), None)


def _atributos(etiqueta: str) -> dict:
    return {k.lower(): html.unescape(v) for k, v in re.findall(r'(\w+)\s*=\s*"([^"]*)"', etiqueta)}


def leer_formulario(pagina: str) -> tuple[list[tuple[str, str]], list[str]]:
    """Campos ocultos del formulario y casillas de parámetros que ofrece la estación."""
    inicio = pagina.find('name="frm_param_estac"')
    if inicio < 0:
        raise ErrorFuente("DGASAT: cambió el formulario de parámetros")
    ocultos, casillas = [], []
    for etiqueta in re.findall(r"<input([^>]*)>", pagina[inicio:], re.I):
        a = _atributos(etiqueta)
        nombre, valor, tipo = a.get("name"), a.get("value", ""), a.get("type", "text").lower()
        if nombre == "parametros":
            casillas.append(valor)
        elif nombre and tipo in ("hidden", "text") and nombre not in ("fechaInicioTabla", "fechaFinTabla", "accion"):
            ocultos.append((nombre, valor))
    return ocultos, casillas


def leer_tabla(pagina: str) -> tuple[list[str], list[list[str]]]:
    encabezado = [_texto(c) for c in re.findall(r"<th[^>]*>(.*?)</th>", pagina, re.S | re.I)]
    filas = []
    for fila in re.findall(r"<tr[^>]*>(.*?)</tr>", pagina, re.S | re.I):
        celdas = [_texto(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", fila, re.S | re.I)]
        if len(celdas) >= 3 and celdas[0].isdigit() and re.match(r"\d\d/\d\d/\d{4} \d\d:\d\d", celdas[1]):
            filas.append(celdas)
    return encabezado, filas


def normalizar(codigo: str, encabezado: list[str], filas: list[list[str]]) -> list[dict]:
    variables = [variable(e) for e in encabezado]
    if not any(variables):
        raise ErrorFuente(f"DGASAT: encabezado no reconocido {encabezado}")
    salida = []
    for celdas in filas:
        if len(celdas) != len(encabezado):
            raise ErrorFuente(f"DGASAT: {len(celdas)} celdas para {len(encabezado)} columnas")
        d, m, resto = celdas[1].split("/")
        registro = dict.fromkeys(COLUMNAS, "") | {"codigo_bna": codigo, "fecha_hora": f"{resto[:4]}-{m}-{d}T{resto[5:10]}"}
        registro |= {v: c for v, c in zip(variables, celdas) if v}
        if any(registro[v] for v in VARIABLES):
            salida.append(registro)
    return salida


def consultar(codigo: str, desde, hasta) -> list[dict]:
    abridor = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def pagina(ruta, campos=None):
        return decodificar(descargar(BASE + ruta, campos, abridor, tiempo=60))

    estaciones = {"estacion1": codigo, "estacion2": "-1", "estacion3": "-1", "accion": "refresca"}
    pagina("dgasat_param.jsp?param=1")
    ocultos, casillas = leer_formulario(pagina("dgasat_param_1.jsp", list((estaciones | {
        "param": "1", "tipo": "ANO", "UserID": "nobody", "EsDL1": "0", "EsDL2": "0", "EsDL3": "0"}).items())))
    elegidas = [c for c in casillas if variable(c.split("_", 2)[-1])]
    if not elegidas:
        raise ErrorFuente(f"DGASAT {codigo}: sin variables de interés entre {casillas}")
    campos = [(n, v) for n, v in ocultos if n not in estaciones]
    campos += [("parametros", c) for c in elegidas]
    campos += [*estaciones.items(), ("tiporep", "I"), ("period", "rango"),
               ("fechaInicioTabla", f"{desde:%d/%m/%Y}"), ("fechaFinTabla", f"{hasta:%d/%m/%Y}")]
    primera = pagina("dgasat_param_tablas.jsp", campos)
    total = re.search(r"P[aá]gina\s+1\s+de\s+(\d+)", primera)
    if not total:
        raise ErrorFuente(f"DGASAT {codigo}: la respuesta no trae una tabla")
    encabezado, filas = leer_tabla(primera)
    for n in range(2, int(total.group(1)) + 1):
        time.sleep(1)  # una página a la vez, sin apurar al servidor
        nuevas = leer_tabla(pagina(f"dgasat_param_tablas_instantaneos.jsp?pag={n}"))[1]
        if not nuevas:
            raise ErrorFuente(f"DGASAT {codigo}: la página {n} de {total.group(1)} llegó vacía")
        filas += nuevas
    return normalizar(codigo, encabezado, filas)


def guardar(registros: list[dict]) -> None:
    """Un archivo por mes. Una lectura nueva reemplaza a la anterior: la DGA corrige datos preliminares."""
    por_mes = defaultdict(list)
    for r in registros:
        por_mes[r["fecha_hora"][:7]].append(r)
    for mes, nuevos in por_mes.items():
        ruta = DIRECTORIO / f"{mes}.csv"
        unidos = {(r["codigo_bna"], r["fecha_hora"]): r for r in [*leer_csv(ruta), *nuevos]}
        escribir_csv(ruta, COLUMNAS, [unidos[k] for k in sorted(unidos)])


def actualizar() -> str:
    hoy = ahora().date()
    try:  # si el sitio no responde, no vale la pena intentarlo estación por estación
        descargar(BASE + "dgasat_param.jsp?param=1", tiempo=60)
    except OSError as e:
        raise ErrorFuente(f"DGASAT no responde ({e})") from e
    conocidas = {r["codigo_bna"] for a in DIRECTORIO.glob("*.csv") for r in leer_csv(a)}
    total, fallas = 0, []
    with ThreadPoolExecutor(SIMULTANEAS) as grupo:
        tareas = {c: grupo.submit(consultar, c, hoy - timedelta(days=DIAS_DIARIOS if c in conocidas else DIAS_INICIALES), hoy)
                  for c in ESTACIONES}
        for codigo, tarea in tareas.items():
            try:
                registros = tarea.result()
                guardar(registros)
                total += len(registros)
            except (OSError, ErrorFuente) as e:
                fallas.append(f"{codigo}: {e}")
    if fallas:
        raise ErrorFuente(f"{len(ESTACIONES) - len(fallas)} de {len(ESTACIONES)} estaciones; " + "; ".join(fallas))
    return f"{len(ESTACIONES)} estaciones, {total} registros consultados"
