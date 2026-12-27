<!-- Generado por mapocho_maipo/readme.py. No editar a mano. -->
# mapocho-maipo-data

Datos abiertos de las cuencas de los ríos **Mapocho** y **Maipo** (Chile): información geoespacial, suelos
y calidad de agua, descargada todos los días desde fuentes públicas con GitHub Actions.

**Última actualización: 2026-12-27 20:50 (hora de Chile).** Versión preliminar.

> [!IMPORTANT]
> Este repositorio reúne datos publicados por organismos del Estado, pero no es un sitio oficial. Los datos en línea
> de la DGA son preliminares. Una muestra de río no indica si el agua de la llave es potable: para eso, consulte al
> [Ministerio de Salud](https://www.minsal.cl) y a la [SISS](https://www.siss.gob.cl).

## Estado de las fuentes

| Fuente | Origen | Estado | Última descarga correcta | Contenido |
| --- | --- | --- | --- | --- |
| Cuenca y subcuencas | DGA, Mapoteca Digital | 📌 estática | 2026-12-27 20:35 | 5 subcuencas |
| Red hídrica | MOP | 📌 estática | 2026-12-27 20:35 | 588 tramos de cauce |
| Red hidrométrica | DGA | ✅ al día | 2026-12-27 20:35 | 519 estaciones (385 vigentes) |
| Canales de riego | MINAGRI (CNR), vía MOP | 📌 estática | 2026-12-27 20:35 | 1037 canales |
| Agua potable rural | MOP (DOH/SSR) | ✅ al día | 2026-12-27 20:36 | 123 sistemas |
| Índice de Calidad de Aguas | DGA, Mapoteca Digital | 📌 estática | 2026-12-27 20:36 | 100 puntos (2014–2017) |
| Erosión de suelos | CIREN (MINAGRI) | 📌 estática | 2026-12-27 20:50 | 3 mapas |
| Laboratorio Ambiental | DGA | ✅ al día | 2026-12-27 20:35 | 33 informes, 3028 resultados, última muestra 2026-12-17 |
| Sistema Hidrométrico en Línea | DGA, datos preliminares | ⚠️ falló | nunca | – |
| Catálogo datos.gob.cl | SISS, MINSAL, MINAGRI, DGA/MOP, MMA | ✅ al día | 2026-12-27 20:40 | SISS: 0; DGA/MOP: 7; MINSAL: 0; MINAGRI: 3; MMA: 3 (conjuntos) |

Si una fuente falla, se conservan los últimos datos descargados. Las fuentes estáticas (📌) cambian rara vez y se
vuelven a descargar cada 30 días.

## Calidad de agua: últimas lecturas en línea

_Sin datos todavía._

Una fecha entre paréntesis indica que esa variable no se ha actualizado desde ese día.

## Calidad de agua: últimas muestras de laboratorio

| Fecha | Lugar | pH | CE (µS/cm) | SO₄²⁻ (mg/L) | Cu total (mg/L) | Mn total (mg/L) | Fe total (mg/L) | As total (mg/L) | Informe |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-17 11:54 | ECO NSCA OBS- CANAL COLINA EN COMPUERTA VARGAS | 7,51 | 97,3 | 10,4 | 0,007 | 0,076 | 1,760 | 0,004 | 424/26 |
| 2026-12-17 11:05 | MP1 - NSCA C - RIO MAPOCHO EN LOS ALMENDROS | 7,01 | 269,3 | 83,7 | 1,380 | 1,180 | 5,120 | 0,005 | 423/26 |
| 2026-12-17 10:23 | EA NSCA OBS- ESTERO DEL ARRAYAN EN LA MONTOSA | 6,87 | 174,0 | 39,6 | 0,013 | 0,131 | 2,840 | 0,005 | 424/26 |
| 2026-12-17 09:50 | MP-2.1 NSCA OBS- RIO MAPOCHO DESP DE JUNTA CON ESTERO HUALTATAS | 6,46 | 247,0 | 74,5 | 0,913 | 0,875 | 4,090 | 0,006 | 424/26 |
| 2026-12-15 14:48 | P7 Rio Molina antes de Junta San Francisco | 7,20 | 116,8 | 12,6 | < 0,007 | 0,073 | 1,740 | 0,002 | 418/26 |
| 2026-12-15 14:26 | P6 Estero Yerba loca antes de Junta San Francisco | 6,40 | 358,8 | 167,1 | 2,610 | 0,525 | 0,601 | 0,006 | 418/26 |
| 2026-12-15 14:04 | P5 Rio San Francisco antes de Yerba Loca | 5,80 | 510,0 | 370,7 | 4,920 | 5,610 | 2,380 | 0,003 | 418/26 |
| 2026-12-15 13:01 | P4 Confluencia/ La Disputada | 5,10 | 867,0 | 852,3 | 11,400 | 12,800 | 2,060 | 0,002 | 418/26 |
| 2026-12-15 12:17 | P3 Plomito/Dolores | 6,70 | 547,0 | 235,4 | 3,260 | 4,390 | 1,440 | 0,006 | 418/26 |
| 2026-12-15 11:31 | P2 Estero Dolores | 6,50 | 1317,0 | 634,1 | 10,000 | 13,600 | 4,460 | < 0,001 | 418/26 |
| 2026-12-15 11:11 | P1 Estero Plomito | 6,50 | 165,4 | 56,6 | 0,018 | 0,139 | 0,097 | 0,002 | 418/26 |
| 2026-12-10 11:35 | RIO MAPOCHO EN LOS ALMENDROS | 7,20 | 275,6 | 87,1 | 1,570 | 1,460 | 3,580 | 0,006 | 411-A/26 |
| 2026-12-10 11:05 | MZ-1 NSCA OBS- ESTERO MANZANITO EN PUENTE MANZANITO | 7,48 | 77,3 | 6,3 | 0,011 | – | 3,580 | 0,002 | 412/26 |
| 2026-12-10 10:50 | Estero Yerba Loca antes de junta Río San Francisco | 6,20 | 318,9 | 137,3 | 3,000 | 0,541 | 2,400 | 0,004 | 412-A/26 |
| 2026-12-10 10:50 | EYL NSCA OBS- ESTERO YERBA LOCA ANTES JUNTA RÍO SAN FRANCISCO | 6,15 | 318,9 | 137,3 | 3,000 | – | 2,400 | 0,004 | 412/26 |

Se muestran las 15 más recientes, tal como figuran en el informe. «<» indica un valor bajo el límite de
detección. La serie completa, con todos los parámetros, está en
[`dga_laboratorio.csv`](datos/calidad/dga_laboratorio.csv).

## Estaciones de monitoreo de la DGA

| Tipo de estación vigente | Mapocho | Maipo |
| --- | --- | --- |
| Calidad de Aguas | 60 | 103 |
| Control de Nivel | 62 | 33 |
| Fluviométricas | 11 | 23 |
| Glaciológicas | 2 | 16 |
| Lagos y Embalses | 1 | 4 |
| Meteorológicas | 18 | 36 |
| Nivométricas | 2 | 8 |
| Sedimentometricas | 2 | 4 |

GitHub muestra los archivos `.geojson` como mapa: abra las
[estaciones](datos/geo/estaciones_dga.geojson) o las [subcuencas](datos/geo/subcuencas.geojson).

## Suelos y erosión

| Erosión actual | Mapocho (ha) | Maipo (ha) | Total (ha) |
| --- | --- | --- | --- |
| Sin erosión | 116.714 (26,1 %) | 216.859 (20,1 %) | 333.573 (21,9 %) |
| Erosión ligera | 21.053 (4,7 %) | 83.450 (7,7 %) | 104.503 (6,9 %) |
| Erosión moderada | 55.293 (12,3 %) | 119.494 (11,1 %) | 174.788 (11,5 %) |
| Erosión severa | 86.501 (19,3 %) | 127.038 (11,8 %) | 213.538 (14,0 %) |
| Erosión muy severa | 57.658 (12,9 %) | 132.922 (12,3 %) | 190.580 (12,5 %) |
| Erosión no aparente | 6.738 (1,5 %) | 53.253 (4,9 %) | 59.991 (3,9 %) |
| Otros usos | 103.825 (23,2 %) | 344.256 (32,0 %) | 448.081 (29,4 %) |

Mapa de CIREN recortado a la cuenca. Es información estática: describe el estado del suelo en la fecha del estudio, no el
actual. También hay mapas de [riesgo de erosión actual](datos/suelo/riesgo_erosion_actual.geojson) y
[potencial](datos/suelo/riesgo_erosion_potencial.geojson), y el detalle de
[suelos agrológicos](datos/suelo/suelos.csv) (serie, profundidad, pendiente y clase de uso).

## Qué publican los organismos en datos.gob.cl

| Organismo | Conjuntos | Modificados más recientemente | Archivo |
| --- | --- | --- | --- |
| SISS | 0 | Sin conjuntos sobre agua | [`siss.csv`](datos/catalogo/siss.csv) |
| DGA/MOP | 7 | [Derechos de aprovechamiento de aguas a nivel nacional registrados en DGA 2025](https://datos.gob.cl/dataset/https-dga-mop-gob-cl-derechos-de-agua-derechos-registrados) (2025-06-06)<br>[Listado de Sistemas de Agua Potable Rural en Chile](https://datos.gob.cl/dataset/listado-de-sistemas-de-agua-potable-rural-en-chile) (2021-08-18)<br>[Mapoteca Dirección General de Aguas](https://datos.gob.cl/dataset/https-dga-mop-gob-cl-mapoteca-digital) (2021-06-18) | [`dga_mop.csv`](datos/catalogo/dga_mop.csv) |
| MINSAL | 0 | Sin conjuntos sobre agua | [`minsal.csv`](datos/catalogo/minsal.csv) |
| MINAGRI | 3 | [Agrodata CNR](https://datos.gob.cl/dataset/agrodata-cnr) (2026-12-03)<br>[Canales de riego](https://datos.gob.cl/dataset/28006) (2013-11-27)<br>[Canales de riego](https://datos.gob.cl/dataset/28005) (2013-11-27) | [`minagri.csv`](datos/catalogo/minagri.csv) |
| MMA | 3 | [Generación de lodos de PTAS](https://datos.gob.cl/dataset/generacion-de-lodos-de-plantas-de-tratamiento-de-aguas-servidas) (2026-10-14)<br>[Emisiones al agua](https://datos.gob.cl/dataset/emisiones-al-agua) (2026-05-05)<br>[Transferencia de riles al alcantarillado](https://datos.gob.cl/dataset/transferencia-de-riles-al-alcantarillado) (2021-12-31) | [`mma.csv`](datos/catalogo/mma.csv) |

## Archivos

| Archivo | Contenido |
| --- | --- |
| [`datos/geo/cuenca_maipo.geojson`](datos/geo/cuenca_maipo.geojson) | Contorno de la cuenca del Maipo (BNA 057), que incluye al Mapocho |
| [`datos/geo/subcuencas.geojson`](datos/geo/subcuencas.geojson) | Subcuencas, con la columna `cauce` (Mapocho o Maipo) |
| [`datos/geo/red_hidrica.geojson`](datos/geo/red_hidrica.geojson) | Ríos y esteros |
| [`datos/geo/estaciones_dga.geojson`](datos/geo/estaciones_dga.geojson) | Estaciones de la DGA de todo tipo, vigentes y suspendidas |
| [`datos/geo/canales_riego.geojson`](datos/geo/canales_riego.geojson) | Canales de riego de la Comisión Nacional de Riego |
| [`datos/geo/agua_potable_rural.geojson`](datos/geo/agua_potable_rural.geojson) | Servicios sanitarios rurales, con arranques y beneficiarios |
| [`datos/geo/indice_calidad_aguas.geojson`](datos/geo/indice_calidad_aguas.geojson) | Índice de calidad de aguas subterráneas en APR, 2014–2017 |
| [`datos/suelo/suelos.geojson`](datos/suelo/suelos.geojson) | Suelos agrológicos: serie, profundidad, pendiente, erosión y clase de uso |
| [`datos/suelo/suelos.csv`](datos/suelo/suelos.csv) | La misma información de suelos, sin geometría |
| [`datos/suelo/erosion_actual.geojson`](datos/suelo/erosion_actual.geojson) | Erosión actual |
| [`datos/suelo/riesgo_erosion_actual.geojson`](datos/suelo/riesgo_erosion_actual.geojson) | Riesgo de erosión actual |
| [`datos/suelo/riesgo_erosion_potencial.geojson`](datos/suelo/riesgo_erosion_potencial.geojson) | Riesgo de erosión potencial |
| [`datos/suelo/erosion_resumen.csv`](datos/suelo/erosion_resumen.csv) | Superficie por clase de erosión, para cada mapa y cauce |
| [`datos/calidad/dga_laboratorio.csv`](datos/calidad/dga_laboratorio.csv) | Resultados de laboratorio, una fila por muestra y parámetro |
| `datos/calidad/dga_en_linea/` (pendiente) | Lecturas instantáneas, un CSV por mes |
| [`datos/catalogo/`](datos/catalogo/) | Archivos sobre agua en datos.gob.cl, un CSV por organismo |
| [`datos/estado.json`](datos/estado.json) | Resultado de la última descarga de cada fuente |

El Mapocho es afluente del Maipo, así que ambos comparten la cuenca BNA 057. Aquí se asignan al Mapocho las
subcuencas 0572 (Mapocho alto) y 0573 (Mapocho bajo), y al Maipo todas las demás.

## Uso

```python
import pandas as pd

lab = pd.read_csv("datos/calidad/dga_laboratorio.csv", dtype={"codigo_bna": str})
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
