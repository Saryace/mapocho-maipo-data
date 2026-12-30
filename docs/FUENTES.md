# Fuentes de datos

Revisión inicial: 27 de diciembre de 2026. El estado diario de cada fuente está en el [README](../README.md).

## Fuentes automatizadas

| Clave | Organismo | Origen | Notas |
| --- | --- | --- | --- |
| `cuencas` | DGA | [Mapoteca Digital](https://dga.mop.gob.cl/mapoteca-digital/), shapefiles BNA | Coordenadas SIRGAS-Chile, equivalentes a WGS84 a esta escala |
| `red_hidrica` | MOP | ArcGIS `MAPA_BASE/RED_HIDROGRAFICA`, capa 10 | Se conservan los tramos con el punto medio dentro de la cuenca; geometría simplificada |
| `estaciones_dga` | DGA | ArcGIS `DGA/Red_Hidrometrica`, capa 0 | Código sin dígito verificador; una estación puede aparecer una vez por tipo. «Vigente» = sin fecha de suspensión |
| `canales_riego` | CNR (MINAGRI) | ArcGIS `DOH/Canales_CNR`, capa 0 | Capa de la CNR republicada por el MOP; geometría simplificada |
| `bocatomas` | DGA, vía CNR | ArcGIS [`IDEMINAGRI/INFRAESTRUCTURA_RIEGO`](https://esri.ciren.cl/server/rest/services/IDEMINAGRI/INFRAESTRUCTURA_RIEGO/MapServer), capa 0 | La posición que entrega el servidor está cruzada entre registros; se usan las coordenadas UTM de cada registro (PSAD56, 19S), convertidas a WGS84. Revisado el 30-12-2026: 298 de 310 quedan a menos de 500 m del canal de igual nombre. CIREN tiene un catastro más nuevo solo para la RM (2025), sin tipo de bocatoma |
| `agua_potable_rural` | DOH/SSR (MOP) | ArcGIS `DOH/APR`, capa 0 | Ubicación y tamaño de los sistemas; no trae calidad del agua |
| `indice_calidad` | DGA | Mapoteca Digital, Índice de Calidad de Aguas | Aguas subterráneas en APR, 2014–2017. Es histórica |
| `erosion` | CIREN (MINAGRI) | ArcGIS [`IDEMINAGRI/EROSION`](https://esri.ciren.cl/server/rest/services/IDEMINAGRI/EROSION/MapServer) | Tres mapas: erosión actual, riesgo actual y riesgo potencial, para Valparaíso, la RM y O'Higgins |
| `dga_laboratorio` | DGA | [Laboratorio Ambiental](https://sniaqa.mop.gob.cl/informes-laboratorio-ambiental/), catálogo JSON | Informes de ensayo de 2026, incluida la red de la norma secundaria del Maipo |
| `dga_visor` | MOP | [Visor ciudadano](https://snia.mop.gob.cl/calidad-de-las-aguas/), un JSON por estación | Copia completa diaria. Las planillas Excel de origen no están publicadas; sus nombres quedan en `visor_origen.json` |
| `dga_en_linea` | DGA | [Sistema Hidrométrico en Línea](https://snia.mop.gob.cl/dgasat/pages/dgasat_main/dgasat_main.htm) | Datos preliminares. Se lee el formulario público, porque no hay API: si cambia, hay que ajustar el código. Cada 6 horas se piden los últimos 10 días (60 la primera vez) de cuatro estaciones; para agregar otra, sume su código BNA en `ESTACIONES`, en `dga_linea.py` |
| `datos_gob_cl` | Varios | [API de datos.gob.cl](https://datos.gob.cl) | Solo el catálogo: qué hay, dónde y cuándo se modificó. Un CSV por organismo en `datos/catalogo/` |

Las fuentes `cuencas`, `red_hidrica`, `canales_riego`, `bocatomas`, `indice_calidad` y `erosion` son estáticas: se renuevan cada 30 días.
Para forzar una descarga, nómbrela: `python -m mapocho_maipo erosion`.

## Estudio Agrológico de CIREN (importación manual)

`datos/suelo/estudio_agrologico_ciren.geojson` y `.csv` provienen del archivo `Suelos_RM_V.kmz` (2017), aportado por quien mantiene el
repositorio, con 11.579 polígonos de la Región Metropolitana y Valparaíso. Se importó una vez con
`python -m mapocho_maipo.importar_suelos Suelos_RM_V.kmz`; la huella del original está en `estudio_agrologico_ciren.meta.json`.

- **Origen.** Estudio Agrológico de CIREN, según indicó quien aportó el archivo; el KMZ no lo declara, pero sus campos
  coinciden con los de CIREN. Cite a CIREN y consulte con esa institución las condiciones de uso.
- **Coordenadas.** Están en metros y no en grados, como exige KML, y sin datum declarado. Se verificó que son UTM 19S en
  WGS84: la coincidencia de clases de uso con la capa CIREN 2024 es máxima sin desplazamiento.
- **Cobertura.** No incluye O'Higgins ni la alta cordillera, así que no cubre toda la cuenca.
- **Versión.** CIREN publica capas más nuevas ([RM 2024 y Valparaíso 2025](https://esri.ciren.cl/server/rest/services/IDEMINAGRI/SUELOS_AGROLOGICOS/MapServer)),
  pero solo con la clase de uso; este archivo agrega serie, profundidad, pendiente, erosión y limitante.

En suelos y erosión los polígonos se recortan a la cuenca y se simplifican sus bordes. Las superficies se calculan antes de
simplificar.

## Qué se encontró por organismo

- **DGA:** es la fuente principal, tanto en geografía como en calidad de agua.
- **SISS:** el 27-12-2026 su organización en datos.gob.cl no tenía conjuntos publicados. Sus resultados de agua potable
  se difunden en páginas y PDF. El catálogo se consulta a diario y mostrará lo que se publique.
- **MINSAL:** tiene conjuntos en datos.gob.cl, pero ninguno sobre agua. Publica un
  [informe de calidad del agua potable](https://www.minsal.cl/informedecalidaddelaguapotable_/), que falta revisar.
- **MINAGRI:** los canales de la CNR se obtienen a través del MOP, y la erosión, del servidor de CIREN. Ese servidor tiene
  además humedales, uso de la tierra, análisis de suelos, infraestructura de riego y catastro frutícola.

## Fuentes por agregar

| Fuente | Aporte | Qué falta |
| --- | --- | --- |
| RETC (MMA), «Emisiones al agua» y «Transferencia de riles» | Descargas declaradas por establecimiento y año | Ya están en el catálogo; falta descargar y filtrar por cuenca |
| Base histórica de calidad de la DGA ([mapas2.mop.gob.cl](https://mapas2.mop.gob.cl/)) | Serie desde los años sesenta | Confirmar una dirección de descarga estable |
| BNA, [reportes](https://snia.mop.gob.cl/BNAConsultas/reportes) | Series oficiales por estación | Exige reCAPTCHA: solo descarga manual |
| Límites del [D.S. 53/2013](https://www.bcn.cl/leychile/navegar?idNorma=1063954) (norma secundaria del Maipo) | Comparar cada muestra con la norma | Transcribir la tabla desde el texto oficial |
| CIREN: humedales, uso de la tierra y análisis de suelos | Contexto de la cuenca | Elegir capas y recortarlas |
| MINSAL y SISS | Ver sección anterior | Revisar sus páginas y formatos |

Se descartó la capa `DGA/ALERTAS` del MOP: entrega valor 0 en todas las estaciones de la cuenca.

## Cuidados al usar los datos

- **Límite de detección.** En `dga_laboratorio.csv`, `calificador` = `<` indica que `valor` es el límite de detección,
  no una concentración medida. `sin_dato` corresponde a resultados como «Sin lectura» o `**`.
- **Visor y laboratorio.** `visor_mediciones.csv` y `dga_laboratorio.csv` pueden repetir muestras: no los sume sin revisar.
- **Total y disuelto.** Las claves con `-d` son la fracción disuelta (`Mn-d`); sin sufijo, la total (`Mn`).
- **Muestras repetidas.** Algunas muestras figuran en más de un informe (por ejemplo, 412/26 y 412-A/26). Se conservan
  todas las filas; revise la columna `informe` antes de promediar.
- **Rótulo dudoso.** El proyecto [mapocho_sim](https://github.com/miguelcarcamov/mapocho_sim) advierte que las columnas
  de níquel del informe 412/26 repiten el manganeso del 412-A/26. Aquí se conservan como las publica la DGA.
- **Códigos BNA.** Léalos como texto, porque empiezan con cero. Para cruzar el laboratorio con las estaciones use los
  primeros 8 caracteres. Las muestras sin código vienen así del informe.
- **Hora.** Se conserva la hora que publica cada fuente, sin convertir.

## Agradecimientos

Para ubicar las direcciones de la DGA y conocer sus particularidades sirvieron
[mapocho_sim](https://github.com/miguelcarcamov/mapocho_sim), [monitors](https://github.com/sergiolucero/monitors) e
[hydrostations](https://github.com/rlrognstad/hydrostations). El código de este repositorio es propio y los datos se
descargan de las fuentes originales.
