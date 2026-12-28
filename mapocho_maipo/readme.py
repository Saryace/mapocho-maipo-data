"""Arma README.md a partir de los archivos de datos/. No editar README.md a mano."""
from __future__ import annotations

from collections import Counter, defaultdict

from . import mapa
from .comun import DATOS, RAIZ, ahora, cauce_principal, escribir_si_cambia, leer_csv, leer_geojson
from .fuentes import ciren_erosion, datos_gob, dga_laboratorio, dga_linea, geo

ROTULOS = {
    "cuencas": ("Cuenca y subcuencas", "DGA, Mapoteca Digital"),
    "red_hidrica": ("Red hídrica", "MOP"),
    "estaciones_dga": ("Red hidrométrica", "DGA"),
    "canales_riego": ("Canales de riego", "MINAGRI (CNR), vía MOP"),
    "agua_potable_rural": ("Agua potable rural", "MOP (DOH/SSR)"),
    "indice_calidad": ("Índice de Calidad de Aguas", "DGA, Mapoteca Digital"),
    "erosion": ("Erosión de suelos", "CIREN (MINAGRI)"),
    "dga_laboratorio": ("Laboratorio Ambiental", "DGA"),
    "dga_en_linea": ("Sistema Hidrométrico en Línea", "DGA, datos preliminares"),
    "datos_gob_cl": ("Catálogo datos.gob.cl", "SISS, MINSAL, MINAGRI, DGA/MOP, MMA"),
}
LAB = [("ph", "pH"), ("conductividad", "CE (µS/cm)"), ("SO4-2", "SO₄²⁻ (mg/L)"), ("Cu", "Cu total (mg/L)"),
       ("Mn", "Mn total (mg/L)"), ("Fe", "Fe total (mg/L)"), ("As", "As total (mg/L)")]
LINEA = [("caudal_m3s", "Caudal (m³/s)"), ("ph", "pH"), ("conductividad_us_cm", "CE (µS/cm)"),
         ("turbiedad_ntu", "Turbiedad (NTU)"), ("temperatura_agua_c", "Temp. agua (°C)")]
MAX_MUESTRAS = 15


def tabla(encabezado: list[str], filas: list[list]) -> str:
    def fila(celdas):
        return "| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") or "–" for c in celdas) + " |"
    return "\n".join([fila(encabezado), "|" + " --- |" * len(encabezado), *map(fila, filas)])


def _estado(estado: dict, estaticas) -> str:
    filas = []
    for clave, (nombre, origen) in ROTULOS.items():
        e = estado.get(clave)
        if not e:
            filas.append([nombre, origen, "⏳ pendiente", "", ""])
            continue
        bien = "📌 estática" if clave in estaticas else "✅ al día"
        filas.append([nombre, origen, bien if e["ok"] else "⚠️ falló",
                      e.get("ultima_ok", "nunca")[:16].replace("T", " "), e.get("resumen", "")])
    return tabla(["Fuente", "Origen", "Estado", "Última descarga correcta", "Contenido"], filas)


def _laboratorio() -> str:
    muestras = defaultdict(dict)
    for f in leer_csv(dga_laboratorio.RUTA):
        muestras[f["fecha"], f["hora"], f["lugar"], f["informe"], f["codigo_bna"]][f["clave"]] = f["resultado"]
    if not muestras:
        return "_Sin datos todavía._"
    filas = []
    for (fecha, hora, lugar, informe, _), valores in sorted(muestras.items(), reverse=True)[:MAX_MUESTRAS]:
        filas.append([f"{fecha} {hora}", lugar, *(valores.get(c, "") for c, _ in LAB), informe])
    return tabla(["Fecha", "Lugar", *(r for _, r in LAB), "Informe"], filas)


def _linea() -> str:
    ultimo = defaultdict(dict)  # última lectura de cada variable: no todas llegan a la misma hora
    for archivo in sorted(dga_linea.DIRECTORIO.glob("*.csv"))[-2:]:
        for f in leer_csv(archivo):
            for v, _ in LINEA:
                if f[v]:
                    ultimo[f["codigo_bna"]][v] = (f[v], f["fecha_hora"])
    if not ultimo:
        return "_Sin datos todavía._"
    filas = []
    for codigo, nombre in dga_linea.ESTACIONES.items():
        if lecturas := ultimo.get(codigo):
            reciente = max(h for _, h in lecturas.values())
            celdas = []
            for v, _ in LINEA:
                valor, hora = lecturas.get(v, ("", ""))
                celdas.append(f"{valor} ({hora[:10]})" if valor and hora[:10] != reciente[:10] else valor)
            filas.append([f"{nombre} ({codigo})", reciente.replace("T", " "), *celdas])
    return tabla(["Estación", "Última lectura", *(r for _, r in LINEA)], filas)


def _erosion() -> str:
    filas = [f for f in leer_csv(ciren_erosion.DIRECTORIO / "erosion_resumen.csv") if f["mapa"] == "erosion_actual"]
    if not filas:
        return "_Sin datos todavía._"
    totales = {c: sum(float(f[c]) for f in filas) or 1 for c in ("ha_mapocho", "ha_maipo", "superficie_ha")}
    def celda(f, c):
        return f"{float(f[c]):,.0f}".replace(",", ".") + f" ({100 * float(f[c]) / totales[c]:.1f} %)".replace(".", ",")
    return tabla(["Erosión actual", "Mapocho (ha)", "Maipo (ha)", "Total (ha)"],
                 [[f["clase"].capitalize().replace("rosion", "rosión"), *(celda(f, c) for c in totales)] for f in filas])


def _estaciones() -> str:
    cuenta = Counter((e["properties"]["tipo"] or "Sin tipo", e["properties"]["cauce"])
                     for e in leer_geojson(geo.GEO / "estaciones_dga.geojson") if e["properties"]["vigente"])
    if not cuenta:
        return "_Sin datos todavía._"
    return tabla(["Tipo de estación vigente", "Mapocho", "Maipo"],
                 [[t, cuenta[t, "Mapocho"], cuenta[t, "Maipo"]] for t in sorted({t for t, _ in cuenta})])


def _catalogo() -> str:
    salida = []
    for organismo in datos_gob.ORGANISMOS:
        ruta = datos_gob.ruta(organismo)
        if not ruta.exists():
            continue
        paginas = {}
        for f in leer_csv(ruta):
            paginas[f["pagina"]] = max(paginas.get(f["pagina"], ("", "")), (f["modificado"], f["conjunto"]))
        recientes = sorted(((m, t, p) for p, (m, t) in paginas.items()), reverse=True)[:3]
        relativa = ruta.relative_to(RAIZ)
        salida.append([organismo, len(paginas), "<br>".join(f"[{t}]({p}) ({m})" for m, t, p in recientes)
                       or "Sin conjuntos sobre agua", f"[`{ruta.name}`]({relativa})"])
    return tabla(["Organismo", "Conjuntos", "Modificados más recientemente", "Archivo"], salida) if salida \
        else "_Sin datos todavía._"


def _archivos() -> str:
    descripciones = [
        ("datos/geo/cuenca_maipo.geojson", "Contorno de la cuenca del Maipo (BNA 057), que incluye al Mapocho"),
        ("datos/geo/subcuencas.geojson", "Subcuencas, con la columna `cauce` (Mapocho o Maipo)"),
        ("datos/geo/red_hidrica.geojson", "Ríos y esteros"),
        ("datos/geo/estaciones_dga.geojson", "Estaciones de la DGA de todo tipo, vigentes y suspendidas"),
        ("datos/geo/canales_riego.geojson", "Canales de riego de la Comisión Nacional de Riego"),
        ("datos/geo/agua_potable_rural.geojson", "Servicios sanitarios rurales, con arranques y beneficiarios"),
        ("datos/geo/indice_calidad_aguas.geojson", "Índice de calidad de aguas subterráneas en APR, 2014–2017"),
        ("datos/suelo/estudio_agrologico_ciren.geojson", "Estudio Agrológico de CIREN: serie, profundidad, pendiente, erosión y clase de uso"),
        ("datos/suelo/estudio_agrologico_ciren.csv", "Estudio Agrológico de CIREN, sin geometría"),
        ("datos/suelo/erosion_actual.geojson", "Erosión actual"),
        ("datos/suelo/riesgo_erosion_actual.geojson", "Riesgo de erosión actual"),
        ("datos/suelo/riesgo_erosion_potencial.geojson", "Riesgo de erosión potencial"),
        ("datos/suelo/erosion_resumen.csv", "Superficie por clase de erosión, para cada mapa y cauce"),
        ("datos/calidad/dga_laboratorio.csv", "Resultados de laboratorio, una fila por muestra y parámetro"),
        ("datos/calidad/dga_en_linea/", "Lecturas instantáneas, un CSV por mes"),
        ("datos/catalogo/", "Archivos sobre agua en datos.gob.cl, un CSV por organismo"),
        ("datos/estado.json", "Resultado de la última descarga de cada fuente"),
    ]
    return tabla(["Archivo", "Contenido"], [[f"[`{r}`]({r})" if (RAIZ / r).exists() else f"`{r}` (pendiente)", d]
                                             for r, d in descripciones])


def generar(estado: dict, estaticas=()) -> None:
    escribir_si_cambia(RAIZ / "README.md", f"""<!-- Generado por mapocho_maipo/readme.py. No editar a mano. -->
# mapocho-maipo-data

Datos abiertos de las cuencas de los ríos **Mapocho** y **Maipo** (Chile): información geoespacial, suelos
y calidad de agua, descargada todos los días desde fuentes públicas con GitHub Actions.

**Última actualización: {ahora():%Y-%m-%d %H:%M} (hora de Chile).** Versión preliminar.

> [!IMPORTANT]
> Este repositorio reúne datos publicados por organismos del Estado, pero no es un sitio oficial. Los datos en línea
> de la DGA son preliminares. Una muestra de río no indica si el agua de la llave es potable: para eso, consulte al
> [Ministerio de Salud](https://www.minsal.cl) y a la [SISS](https://www.siss.gob.cl).

## Mapa

{mapa.bloque()}

Haga clic en un punto para ver la última medición de laboratorio de cada parámetro y su fecha. Las muestras no son
simultáneas, y las que el informe entrega sin código de estación no aparecen en el mapa.

## Estado de las fuentes

{_estado(estado, estaticas)}

Si una fuente falla, se conservan los últimos datos descargados. Las fuentes estáticas (📌) cambian rara vez y se
vuelven a descargar cada 30 días.

## Calidad de agua: últimas lecturas en línea

{_linea()}

Una fecha entre paréntesis indica que esa variable no se ha actualizado desde ese día.

## Calidad de agua: últimas muestras de laboratorio

{_laboratorio()}

Se muestran las {MAX_MUESTRAS} más recientes, tal como figuran en el informe. «<» indica un valor bajo el límite de
detección. La serie completa, con todos los parámetros, está en
[`dga_laboratorio.csv`](datos/calidad/dga_laboratorio.csv).

## Estaciones de monitoreo de la DGA

{_estaciones()}

GitHub muestra los archivos `.geojson` como mapa: abra las
[estaciones](datos/geo/estaciones_dga.geojson) o las [subcuencas](datos/geo/subcuencas.geojson).

## Suelos y erosión

{_erosion()}

Mapa de CIREN recortado a la cuenca. Es información estática: describe el estado del suelo en la fecha del estudio, no el
actual. También hay mapas de [riesgo de erosión actual](datos/suelo/riesgo_erosion_actual.geojson) y
[potencial](datos/suelo/riesgo_erosion_potencial.geojson), y el
[Estudio Agrológico de CIREN](datos/suelo/estudio_agrologico_ciren.csv) (serie, profundidad, pendiente y clase de uso).

## Qué publican los organismos en datos.gob.cl

{_catalogo()}

## Archivos

{_archivos()}

El Mapocho es afluente del Maipo, así que ambos comparten la cuenca BNA 057. Aquí se asignan al Mapocho las
subcuencas 0572 (Mapocho alto) y 0573 (Mapocho bajo), y al Maipo todas las demás.

## Uso

```python
import pandas as pd

lab = pd.read_csv("datos/calidad/dga_laboratorio.csv", dtype={{"codigo_bna": str}})
manganeso = lab[(lab["clave"] == "Mn") & (lab["calificador"] != "<")]
```

```r
library(sf)
estaciones <- read_sf("datos/geo/estaciones_dga.geojson")
```

Para actualizar en su computador (Python 3.11 o superior):

```bash
pip install -r requirements.txt
python -m mapocho_maipo
```

El detalle de cada fuente, sus límites y las que faltan está en [`docs/FUENTES.md`](docs/FUENTES.md).

## Licencia y cita

El código se publica bajo licencia [MIT](LICENSE). Los datos conservan las condiciones de cada organismo: cite a la
fuente original (por ejemplo, «Dirección General de Aguas, MOP») y la fecha de descarga.
""")
