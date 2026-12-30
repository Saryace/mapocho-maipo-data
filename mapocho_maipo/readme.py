"""Arma README.md a partir de los archivos de datos/. No editar README.md a mano."""
from __future__ import annotations

import json
from collections import Counter, defaultdict

from . import mapa
from .comun import DATOS, RAIZ, ahora, cauce_principal, escribir_si_cambia, leer_csv, leer_geojson
from .fuentes import ciren_erosion, datos_gob, dga_laboratorio, dga_linea, dga_visor, geo

ROTULOS = {
    "cuencas": ("Cuenca y subcuencas", "DGA, Mapoteca Digital"),
    "red_hidrica": ("Red hídrica", "MOP"),
    "estaciones_dga": ("Red hidrométrica", "DGA"),
    "canales_riego": ("Canales de riego", "MINAGRI (CNR), vía MOP"),
    "bocatomas": ("Bocatomas", "DGA, vía CNR y CIREN (MINAGRI)"),
    "agua_potable_rural": ("Agua potable rural", "MOP (DOH/SSR)"),
    "indice_calidad": ("Índice de Calidad de Aguas", "DGA, Mapoteca Digital"),
    "erosion": ("Erosión de suelos", "CIREN (MINAGRI)"),
    "dga_laboratorio": ("Laboratorio Ambiental", "DGA"),
    "dga_visor": ("Visor ciudadano de calidad de aguas", "MOP; informan DGA, SISS y otros"),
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


def _visor() -> str:
    if not dga_visor.ORIGEN.exists():
        return "_Sin datos todavía._"
    o = json.loads(dga_visor.ORIGEN.read_text(encoding="utf-8"))
    planillas = "\n".join(f"- `{p}`" for p in o["planillas"])
    return f"""**¿De dónde salen los datos?** De muestras informadas por los organismos de la tabla y reunidas en planillas Excel, que el
visor declara como su origen. No es una medición en tiempo real.

{tabla(["Quién informa", "Estaciones"], [[n, c] for n, c in o["organismos"].items()])}

En total son {o["mediciones"]:,} mediciones de {o["parametros"]} parámetros (pH, metales, sales y nutrientes, entre otros) en
{o["estaciones"]} estaciones, tomadas entre el {o["desde"]} y el {o["hasta"]}. Incluye datos muy anteriores al derrame, que sirven
para comparar.

Planillas que declara la versión respaldada:

{planillas}

Las planillas mismas no están publicadas, pero el visor sí publica las mediciones, y eso es lo que se respalda aquí.""".replace(
        f"{o['mediciones']:,}", f"{o['mediciones']:,}".replace(",", "."))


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
                valor = valor.replace(".", ",")
                celdas.append(f"{valor} ({hora[:10]})" if valor and hora[:10] != reciente[:10] else valor)
            filas.append([f"{nombre} ({codigo})", reciente.replace("T", " "), *celdas])
    return tabla(["Estación", "Última lectura", *(r for _, r in LINEA)], filas)


def _variable_desde(lecturas: list[dict], variable: str, rotulo: str) -> str:
    """Avisa si una variable empieza después que las demás."""
    primera = min(f["fecha_hora"] for f in lecturas if f[variable])[:10]
    return rotulo if primera == min(f["fecha_hora"] for f in lecturas)[:10] else f"{rotulo} (desde {primera})"


def _linea_cobertura() -> str:
    lecturas = defaultdict(list)
    for archivo in sorted(dga_linea.DIRECTORIO.glob("*.csv")):
        for f in leer_csv(archivo):
            lecturas[f["codigo_bna"]].append(f)
    if not lecturas:
        return "_Sin datos todavía._"
    filas = []
    for codigo, nombre in dga_linea.ESTACIONES.items():
        if propias := lecturas.get(codigo):
            horas = [f["fecha_hora"] for f in propias]
            filas.append([nombre, f"{len(propias):,}".replace(",", "."), min(horas)[:10], max(horas)[:10],
                          ", ".join(_variable_desde(propias, v, r.split(" (")[0]) for v, r in LINEA if any(f[v] for f in propias))])
    return tabla(["Estación", "Lecturas", "Desde", "Hasta", "Variables con datos"], filas)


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


def _capas() -> str:
    def cuenta(nombre):
        return len(leer_geojson(geo.GEO / nombre))
    largos = sum((e["properties"]["longitud_m"] or 0) >= mapa.KM_CANAL * 1000 for e in leer_geojson(geo.GEO / "canales_riego.geojson"))
    vigentes = {e["properties"]["codigo_bna"] for e in leer_geojson(geo.GEO / "estaciones_dga.geojson") if e["properties"]["vigente"]}
    return tabla(["Capa", "Qué muestra", "Archivo completo"], [
        ["Bocatoma", f"{cuenta('bocatomas.geojson')} puntos donde se saca agua de un río o estero hacia un canal",
         "[`bocatomas.geojson`](datos/geo/bocatomas.geojson)"],
        ["Canal de riego", f"Los {largos} canales de {mapa.KM_CANAL} km o más, de un total de {cuenta('canales_riego.geojson')}",
         "[`canales_riego.geojson`](datos/geo/canales_riego.geojson)"],
        ["Estación DGA", f"{len(vigentes)} estaciones vigentes: solo su ubicación y tipo", "[`estaciones_dga.geojson`](datos/geo/estaciones_dga.geojson)"],
        ["Agua potable rural", f"{cuenta('agua_potable_rural.geojson')} sistemas", "[`agua_potable_rural.geojson`](datos/geo/agua_potable_rural.geojson)"],
        ["Subcuenca y ríos", "Límites de las subcuencas, río Maipo y río Mapocho", "[`subcuencas.geojson`](datos/geo/subcuencas.geojson), "
         "[`red_hidrica.geojson`](datos/geo/red_hidrica.geojson)"]])


def _archivos() -> str:
    descripciones = [
        ("datos/geo/cuenca_maipo.geojson", "Contorno de la cuenca del Maipo (BNA 057), que incluye al Mapocho"),
        ("datos/geo/subcuencas.geojson", "Subcuencas, con la columna `cauce` (Mapocho o Maipo)"),
        ("datos/geo/red_hidrica.geojson", "Ríos y esteros"),
        ("datos/geo/estaciones_dga.geojson", "Estaciones de la DGA de todo tipo, vigentes y suspendidas"),
        ("datos/geo/canales_riego.geojson", "Canales de riego de la Comisión Nacional de Riego"),
        ("datos/geo/bocatomas.geojson", "Bocatomas en ríos y esteros: canal, tipo y forma de captación"),
        ("datos/geo/agua_potable_rural.geojson", "Servicios sanitarios rurales, con arranques y beneficiarios"),
        ("datos/geo/indice_calidad_aguas.geojson", "Índice de calidad de aguas subterráneas en APR, 2014–2017"),
        ("datos/suelo/estudio_agrologico_ciren.geojson", "Estudio Agrológico de CIREN: serie, profundidad, pendiente, erosión y clase de uso"),
        ("datos/suelo/estudio_agrologico_ciren.csv", "Estudio Agrológico de CIREN, sin geometría"),
        ("datos/suelo/erosion_actual.geojson", "Erosión actual"),
        ("datos/suelo/riesgo_erosion_actual.geojson", "Riesgo de erosión actual"),
        ("datos/suelo/riesgo_erosion_potencial.geojson", "Riesgo de erosión potencial"),
        ("datos/suelo/erosion_resumen.csv", "Superficie por clase de erosión, para cada mapa y cauce"),
        ("datos/calidad/dga_laboratorio.csv", "Resultados de laboratorio, una fila por muestra y parámetro"),
        ("datos/calidad/visor_mediciones.csv", "Visor ciudadano: una fila por medición"),
        ("datos/calidad/visor_estaciones.csv", "Visor ciudadano: estaciones, organismo que informa y coordenadas"),
        ("datos/calidad/visor_origen.json", "Visor ciudadano: planillas de origen y totales"),
        ("datos/calidad/dga_en_linea/", "Lecturas instantáneas, un CSV por mes"),
        ("datos/catalogo/", "Archivos sobre agua en datos.gob.cl, un CSV por organismo"),
        ("datos/estado.json", "Resultado de la última descarga de cada fuente"),
    ]
    return tabla(["Archivo", "Contenido"], [[f"[`{r}`]({r})" if (RAIZ / r).exists() else f"`{r}` (pendiente)", d]
                                             for r, d in descripciones])


def generar(estado: dict, estaticas=()) -> None:
    escribir_si_cambia(RAIZ / "README.md", f"""<!-- Generado por mapocho_maipo/readme.py. No editar a mano. -->
# mapocho-maipo-data

Este repositorio es un esfuerzo por resumir los datos públicos disponibles en torno al **desastre de Los Bronces**: los
derrames de la mina de Anglo American al estero San Francisco, afluente del río Mapocho, que
[comenzaron a fines de noviembre de 2026](https://agronomia.uchile.cl/noticias/248759/descargas-de-los-bronces-al-rio-mapocho-implicancias-para-la-agricultura-).
Busca ser una fuente centralizada para la investigación de la **Fuerza de Trabajo UC y CEDEUS**, y cubre las cuencas de
los ríos **Mapocho** y **Maipo**.

| Sección | Qué contiene | Tipo |
| --- | --- | --- |
| [Calidad del Agua](#calidad-del-agua) | Mediciones en ríos, esteros y canales | Dinámicos: se consultan a diario |
| [Datos de Cuenca](#datos-de-cuenca) | Subcuencas, cauces, bocatomas, canales, estaciones y agua potable rural | Estáticos: cambian poco |
| [Datos Agronómicos](#datos-agronómicos) | Último censo agropecuario | Por agregar |
| [Datos de Suelo](#datos-de-suelo) | Estudio agrológico y erosión, de CIREN | Estáticos |

**Última actualización: {ahora():%Y-%m-%d %H:%M} (hora de Chile).** Versión preliminar.

> [!IMPORTANT]
> Este repositorio reúne datos publicados por organismos del Estado, pero no es un sitio oficial. Los datos en línea
> de la DGA son preliminares. Una muestra de río no indica si el agua de la llave es potable: para eso, consulte al
> [Ministerio de Salud](https://www.minsal.cl) y a la [SISS](https://www.siss.gob.cl).

## Calidad del Agua

_Datos dinámicos._

### Visor ciudadano de calidad de aguas

El [visor ciudadano](https://snia.mop.gob.cl/calidad-de-las-aguas/) es un mapa público alojado en el sitio del Ministerio de
Obras Públicas (MOP). Cada punto es un lugar donde se toman muestras de agua: un río, un pozo, una laguna u otra obra. Al
elegir un punto se ve cómo han cambiado sus mediciones en el tiempo.

{_visor()}

**¿Cómo leerlo?** El visor muestra los valores tal como fueron informados y no dice si el agua es «buena» o «mala», porque
sus datos no incluyen normas ni límites. Un resultado como «< 0,02» significa que el laboratorio informó un valor menor a 0,02.

**Mapa del visor ciudadano**

{mapa.visor()}

Este mapa muestra solo estaciones del visor. Haga clic en un punto para ver quién informa y la última medición de pH, CE, cobre
y manganeso, con su fecha, que puede ser de hace varios años. Las estaciones que el visor publica sin ubicación no aparecen.

### Respaldo en este repositorio

Una [GitHub Action](.github/workflows/diario.yml) (una tarea automática) consulta las fuentes todos los días y guarda una
copia aquí. Así queda un respaldo con historial, aunque la página original cambie o deje de funcionar.

- **Con respaldo:** todas las mediciones del visor ciudadano, en [`visor_mediciones.csv`](datos/calidad/visor_mediciones.csv),
  y sus estaciones, en [`visor_estaciones.csv`](datos/calidad/visor_estaciones.csv).
- **Con respaldo:** los informes del [Laboratorio Ambiental de la DGA](https://sniaqa.mop.gob.cl/informes-laboratorio-ambiental/),
  en [`dga_laboratorio.csv`](datos/calidad/dga_laboratorio.csv).
- **Con respaldo cada 6 horas:** las lecturas de cuatro estaciones del
  [Sistema Hidrométrico en Línea](#sistema-hidrométrico-en-línea) de la DGA, en
  [`dga_en_linea/`](datos/calidad/dga_en_linea/).

Si una fuente no responde, se indica en [Estado de las fuentes](#estado-de-las-fuentes).

### Sistema Hidrométrico en Línea

El [Sistema Hidrométrico en Línea](https://snia.mop.gob.cl/dgasat/pages/dgasat_main/dgasat_main.htm) de la DGA publica lo que
miden los sensores instalados en los ríos, con una lectura cada 30 minutos aproximadamente. A diferencia del visor y del
laboratorio, aquí no hay muestras de agua analizadas ni metales: son mediciones automáticas de caudal, pH, conductividad
eléctrica (CE), turbiedad y temperatura. Sirven para ver cambios rápidos en el río.

**Mapa del Sistema Hidrométrico en Línea**

{mapa.en_linea()}

Este mapa muestra solo las cuatro estaciones con sensores que respalda este repositorio. Es una fuente distinta del visor. La
ubicación de Rinconada de Maipú es aproximada: corresponde a una estación anterior del mismo lugar.

**Última lectura de cada estación**

{_linea()}

Una fecha entre paréntesis indica que esa variable no se ha actualizado desde ese día. «–» indica que la estación no entregó
esa variable.

**Qué hay guardado**

{_linea_cobertura()}

La serie completa está en [`datos/calidad/dga_en_linea/`](datos/calidad/dga_en_linea/), con un archivo CSV por mes.

> [!WARNING]
> Son datos preliminares: la DGA puede corregirlos, y un sensor puede fallar o descalibrarse. Cuando la DGA corrige una lectura
> de los últimos {dga_linea.DIAS_DIARIOS} días, la copia de este repositorio se actualiza.

### Laboratorio Ambiental de la DGA: últimas muestras

Esta tabla no viene del visor ciudadano ni del Sistema Hidrométrico en Línea. Sale de los
[informes del Laboratorio Ambiental de la DGA](https://sniaqa.mop.gob.cl/informes-laboratorio-ambiental/): personas toman
muestras de agua en terreno y el laboratorio las analiza, incluidos los metales. La columna «Informe» indica el número del
informe de origen.

Muchas de estas muestras también aparecen en el visor, que reúne datos de varios organismos. Por eso no conviene sumar ambas
fuentes sin revisar si hay repetidas.

{_laboratorio()}

Se muestran las {MAX_MUESTRAS} más recientes, tal como figuran en el informe. «<» indica un valor bajo el límite de
detección, y «*», que el informe no entrega un valor numérico. La serie completa, con todos los parámetros, está en
[`dga_laboratorio.csv`](datos/calidad/dga_laboratorio.csv).

## Datos de Cuenca

_Datos estáticos: cambian poco._

Aquí está el territorio y su infraestructura: por dónde corre el agua, quién la saca y dónde se mide. No incluye mediciones;
esas están en [Calidad del Agua](#calidad-del-agua).

**Mapa de bocatomas, estaciones y agua potable rural**

{mapa.infraestructura()}

Los números agrupan puntos cercanos: acérquese para separarlos y haga clic en uno para ver qué es.

**Mapa de subcuencas, ríos y canales de riego**

{mapa.cauces_y_canales()}

El área sombreada son las subcuencas; las líneas, los ríos Maipo y Mapocho y los canales de riego más largos.

**Qué contiene cada capa**

{_capas()}

GitHub también muestra como mapa cada archivo `.geojson` de esta tabla: ábralo para ver esa capa sola y más detalle.

El Mapocho es afluente del Maipo, así que ambos comparten la cuenca BNA 057. Aquí se asignan al Mapocho las
subcuencas 0572 (Mapocho alto) y 0573 (Mapocho bajo), y al Maipo todas las demás.

### Estaciones de monitoreo de la DGA

{_estaciones()}

## Datos Agronómicos

_Por agregar: el repositorio aún no incluye datos del último censo agropecuario._

## Datos de Suelo

_Datos estáticos de CIREN: describen el suelo en la fecha de cada estudio, no su estado actual ni los efectos del derrame._

El [Estudio Agrológico](datos/suelo/estudio_agrologico_ciren.csv) entrega serie, profundidad, pendiente y clase de uso.
La erosión proviene de un mapa recortado a la cuenca:

{_erosion()}

También hay mapas de [riesgo de erosión actual](datos/suelo/riesgo_erosion_actual.geojson) y
[potencial](datos/suelo/riesgo_erosion_potencial.geojson).

## Estado de las fuentes

{_estado(estado, estaticas)}

Si una fuente falla, se conservan los últimos datos descargados. Las fuentes estáticas (📌) cambian rara vez y se
vuelven a descargar cada 30 días.

## Qué publican los organismos en datos.gob.cl

{_catalogo()}

## Archivos

{_archivos()}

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
