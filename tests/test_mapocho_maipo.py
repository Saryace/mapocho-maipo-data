import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from shapely.geometry import box, shape

from mapocho_maipo import __main__ as principal
from mapocho_maipo import arcgis, comun, importar_suelos, mapa, recorte
from mapocho_maipo.fuentes import datos_gob, dga_laboratorio, dga_linea, dga_visor, geo


class Resultados(unittest.TestCase):
    def test_interpretar(self):
        for texto, esperado in {
            "7,99": (7.99, ""), "< 0,080": (0.08, "<"), "1567,0": (1567.0, ""), "1.567,0": (1567.0, ""),
            "7,6°C": (7.6, ""), "0.5": (0.5, ""), "**": (None, "sin_dato"), "Sin lectura": (None, "sin_dato"),
            "": (None, "sin_dato"),
        }.items():
            self.assertEqual(comun.interpretar_resultado(texto), esperado, texto)

    def test_cauce(self):
        self.assertEqual(comun.cauce_principal("05722002-3"), "Mapocho")
        self.assertEqual(comun.cauce_principal("05710001-K"), "Maipo")

    def test_laboratorio(self):
        catalogo = {"informes": [{
            "numero": "1/26", "fechaEmision": "13-02-2026",
            "estaciones": [{"nombre": "A ", "codigo": "05737005-K", "fecha": "28-01-2026", "hora": "9:20"},
                           {"nombre": "B", "fecha": "27-01-2026", "hora": "10:20"}],
            "parametros": [{"clave": "Mn", "nombre": "Manganeso", "unidad": "mg/L", "valores": ["5,55", "< 0,007"]}]}]}
        b, a = dga_laboratorio.convertir(catalogo)
        self.assertEqual((a["fecha"], a["hora"], a["lugar"], a["valor"]), ("2026-01-28", "09:20", "A", 5.55))
        self.assertEqual((b["codigo_bna"], b["calificador"], b["valor"]), ("", "<", 0.007))


class Visor(unittest.TestCase):
    META = {"source": "a.xlsx + b.xlsx", "totals": {"rows": 3}, "origins": [{"label": "DGA", "n": 1}],
            "params": [{"i": 7, "label": "Cobre Total", "unit": "mg/L"}],
            "stations": [{"id": "1", "n": "A", "o": "DGA", "b": "Otro", "loc": False, "r": 3, "f": -1314, "l": 20809}]}
    HISTORIA = {"id": "1", "p": [{"k": 7, "r": [[20809.5, 1.5, 0], [-1314, 0.02, 1], [20775.4174, None, 0, "s/i"]]}]}

    def actualizar(self, meta, carpeta):
        rutas = {n: Path(carpeta) / n for n in ("MEDICIONES", "ESTACIONES", "ORIGEN")}
        with mock.patch.multiple(dga_visor, **rutas), mock.patch.object(
                dga_visor, "descargar_json", lambda url: meta if url.endswith("meta.json") else self.HISTORIA):
            dga_visor.actualizar()
        return rutas

    def test_respalda(self):
        with tempfile.TemporaryDirectory() as d:
            rutas = self.actualizar(self.META, d)
            filas = [(f["fecha"], f["hora"], f["calificador"], f["valor"], f["texto"])
                     for f in comun.leer_csv(rutas["MEDICIONES"])]
            self.assertEqual(filas, [("1966-05-28", "", "<", "0.02", ""), ("2026-11-18", "10:01", "sin_dato", "", "s/i"),
                                     ("2026-12-22", "12:00", "", "1.5", "")])
            self.assertEqual(json.loads(rutas["ORIGEN"].read_text())["planillas"], ["a.xlsx", "b.xlsx"])

    def test_descarga_incompleta_no_reemplaza(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(comun.ErrorFuente):
                self.actualizar(self.META | {"totals": {"rows": 4}}, d)
            self.assertEqual(list(Path(d).iterdir()), [])


class ArcGIS(unittest.TestCase):
    def test_poligono_con_agujero(self):
        fuera = [[0, 0], [0, 10], [10, 10], [10, 0], [0, 0]]  # horario
        hoyo = [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]
        e = arcgis.a_geojson({"attributes": {"n": " x "}, "geometry": {"rings": [fuera, hoyo]}})
        self.assertEqual(e["properties"], {"n": "x"})
        self.assertTrue(arcgis.en_poligonos([1, 1], [e]))
        self.assertFalse(arcgis.en_poligonos([5, 5], [e]))
        self.assertFalse(arcgis.en_poligonos([11, 5], [e]))

    def test_lee_por_lotes_de_identificadores(self):
        def servidor(url, campos):
            if campos.get("returnIdsOnly"):
                return {"objectIds": list(range(450))}
            return {"features": [{"attributes": {"id": i}, "geometry": {"x": 1, "y": 2}}
                                 for i in campos["objectIds"].split(",")]}
        with mock.patch.object(arcgis, "descargar_json", servidor):
            self.assertEqual(len(arcgis.leer_capa("http://x")), 450)

    def test_error_del_servidor(self):
        with mock.patch.object(arcgis, "descargar_json", lambda *a: {"error": {"code": 500}}):
            self.assertRaises(comun.ErrorFuente, arcgis.leer_capa, "http://x")


class Suelos(unittest.TestCase):
    ZONAS = {"Mapocho": box(300000, 6300000, 301000, 6301000), "Maipo": box(301000, 6300000, 302000, 6301000)}

    def test_recorte_y_superficie(self):
        with mock.patch.object(recorte, "cauces", lambda: self.ZONAS):
            e, = recorte.recortar([{"n": 1}, {"n": 2}], [box(300500, 6300000, 303000, 6301000), box(0, 0, 9, 9)], 10)
        self.assertEqual(e["properties"], {"n": 1, "superficie_ha": 150.0, "ha_maipo": 100.0, "ha_mapocho": 50.0})
        lon, lat = e["geometry"]["coordinates"][0][0]
        self.assertTrue(-71.2 < lon < -71 and -33.5 < lat < -33.3, (lon, lat))

    def test_kmz(self):
        def kmz(ruta, x):
            filas = "".join(f"<tr><td>{k}</td><td>{k}</td></tr>" for k in ("FID", *importar_suelos.CAMPOS))
            anillo = f"{x},6300000,0 {x + 9},6300000,0 {x + 9},6300009,0 {x},6300000,0"
            with zipfile.ZipFile(ruta, "w") as z:
                z.writestr("doc.kml", f"""<kml xmlns="http://www.opengis.net/kml/2.2"><Placemark>
                    <description><![CDATA[<td>t</td>{filas}]]></description><MultiGeometry><Polygon><outerBoundaryIs>
                    <LinearRing><coordinates>{anillo}</coordinates></LinearRing></outerBoundaryIs></Polygon>
                    </MultiGeometry></Placemark></kml>""")
        with tempfile.TemporaryDirectory() as d:
            kmz(Path(d) / "a.kmz", 300000)
            propiedades, geometrias = importar_suelos.leer(Path(d) / "a.kmz")
            self.assertEqual((propiedades[0]["serie"], geometrias[0].area), ("nombseri", 40.5))
            kmz(Path(d) / "b.kmz", 5)
            self.assertRaises(comun.ErrorFuente, importar_suelos.leer, Path(d) / "b.kmz")


class Mapa(unittest.TestCase):
    @staticmethod
    def elementos(texto):
        assert texto.startswith("```geojson\n") and texto.endswith("\n```")
        return json.loads(texto[11:-4])["features"]

    def test_puntos_sin_otras_geometrias(self):
        """En GitHub, una línea o un polígono junto a los puntos hace que estos desaparezcan."""
        for texto in (mapa.visor(), mapa.en_linea(), mapa.infraestructura()):
            self.assertEqual({e["geometry"]["type"] for e in self.elementos(texto)}, {"Point"})
            self.assertLess(len(texto), 200_000)  # GitHub corta el README a los 512 KB

    def test_infraestructura_sin_calidad(self):
        elementos = self.elementos(mapa.infraestructura())
        self.assertEqual({e["properties"]["Qué es"] for e in elementos}, {"Bocatoma", "Estación DGA", "Agua potable rural"})
        self.assertFalse({k for e in elementos for k in e["properties"]} & {*mapa.VISOR.values(), *mapa.LINEA.values()})

    def test_cauces_y_canales(self):
        texto = mapa.cauces_y_canales()
        elementos = self.elementos(texto)
        self.assertLessEqual({e["geometry"]["type"] for e in elementos}, {"LineString", "Polygon", "MultiPolygon"})
        self.assertTrue(all(shape(e["geometry"]).is_valid for e in elementos))
        self.assertLess(len(texto), 200_000)

    def test_bocatoma_usa_las_coordenadas_del_registro(self):
        propiedades = {"cod_boc": "0574001", "nom_can": "A", "tip_boc": "S/I", "tip_cap": "Gravitacional", "huso": "19S",
                       "datum": "PSAD56", "este": 383663.0, "norte": 6288200.0}
        capa = [{"type": "Feature", "properties": propiedades, "geometry": {"type": "Point", "coordinates": [-70.88, -33.77]}}]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(geo, "leer_capa", lambda *a, **k: capa), \
                mock.patch.object(geo, "_cuenca", lambda c=geo._cuenca(): c), mock.patch.object(geo, "GEO", Path(d)):
            geo.bocatomas()
            e, = comun.leer_geojson(Path(d) / "bocatomas.geojson")
            x, y = e["geometry"]["coordinates"]
            self.assertAlmostEqual(x, -70.257, places=1)
            self.assertAlmostEqual(y, -33.540, places=2)
            self.assertIsNone(e["properties"]["tipo"])
            propiedades["datum"] = "WGS84"
            self.assertRaises(comun.ErrorFuente, geo.bocatomas)

    def test_un_mapa_por_fuente(self):
        for texto, fuente in ((mapa.visor(), "Visor ciudadano"), (mapa.en_linea(), "Sistema Hidrométrico en Línea")):
            puntos = [e for e in json.loads(texto[11:-4])["features"] if e["geometry"]["type"] == "Point"]
            self.assertEqual({p["properties"]["Fuente"] for p in puntos}, {fuente})
        self.assertEqual(len(puntos), len(dga_linea.ESTACIONES))


class EnLinea(unittest.TestCase):
    TABLA = """Pagina 1 de 1<table><tr><th>Nro.</th><th>Fecha</th><th>PH (ph)</th><th>Caudal (m3/seg)</th></tr>
      <tr><td>1</td><td>26/12/2026 10:44</td><td>7.1</td><td>&nbsp;</td></tr>
      <tr><td>2</td><td>26/12/2026 11:14</td><td></td><td></td></tr></table>"""

    def test_tabla(self):
        registros = dga_linea.normalizar("05722002-3", *dga_linea.leer_tabla(self.TABLA))
        self.assertEqual(len(registros), 1)  # la fila sin lecturas se descarta
        self.assertEqual((registros[0]["fecha_hora"], registros[0]["ph"], registros[0]["caudal_m3s"]),
                         ("2026-12-26T10:44", "7.1", ""))

    def test_encabezado_real(self):
        """Encabezados copiados del sitio el 30-12-2026: traen el nombre del río antes de la variable."""
        casos = {
            "RIO MAPOCHO Temp.del Agua (ºC)": "temperatura_agua_c", "RIO MAPOCHO Caudal (m3/seg)": "caudal_m3s",
            "PC RIO MAPOC Caudal (m3/seg)": "caudal_m3s", "RIO MAPOCHO PH (ph)": "ph",
            "RIO MAIPO EN Conductividad especif.25° (us/cm)": "conductividad_us_cm",
            "RIO MAPOCHO Turbiedad (NTU)": "turbiedad_ntu", "Nro.": None, "Fecha-Hora de Medicion": None,
            "Temp.del Aire (ºC)": None, "Temp. Sonda (ºC)": None, "Q Pronost - 3ra Ecuación (m3/seg)": None,
        }
        self.assertEqual({r: dga_linea.variable(r) for r in casos}, casos)
        filas = [["1", "28/12/2026 00:14", "14.700", "11.774", "204.000", "7.580", "426.000"]]
        encabezado = ["Nro.", "Fecha-Hora de Medicion", "RIO MAPOCHO Temp.del Agua (ºC)", "RIO MAPOCHO Caudal (m3/seg)",
                      "RIO MAPOCHO Conductividad especif.25° (us/cm)", "RIO MAPOCHO PH (ph)", "RIO MAPOCHO Turbiedad (NTU)"]
        self.assertEqual(dga_linea.normalizar("05722002-3", encabezado, filas), [{
            "codigo_bna": "05722002-3", "fecha_hora": "2026-12-28T00:14", "caudal_m3s": "11.774",
            "conductividad_us_cm": "204.000", "ph": "7.580", "turbiedad_ntu": "426.000", "temperatura_agua_c": "14.700"}])

    def test_decodifica(self):
        self.assertEqual([dga_linea.decodificar("ºC".encode(c)) for c in ("utf-8", "latin-1")], ["ºC", "ºC"])

    def test_formulario(self):
        ocultos, casillas = dga_linea.leer_formulario(
            '<form name="frm_param_estac"><input type="hidden" name="UserID" value="nobody">'
            '<input type="checkbox" name="parametros" value="05710001-K_24_PH (ph)"><input type="button" name="b">')
        self.assertEqual((ocultos, casillas), ([("UserID", "nobody")], ["05710001-K_24_PH (ph)"]))
        self.assertEqual(dga_linea.variable("PH (ph)"), "ph")
        self.assertIsNone(dga_linea.variable("Precipitación (mm)"))

    def test_guardar_une_sin_duplicar(self):
        def lectura(hora, ph):
            return dict.fromkeys(dga_linea.COLUMNAS, "") | {"codigo_bna": "1", "fecha_hora": hora, "ph": ph}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(dga_linea, "DIRECTORIO", Path(d)):
            dga_linea.guardar([lectura("2026-11-30T23:30", "7"), lectura("2026-12-01T00:00", "7")])
            dga_linea.guardar([lectura("2026-12-01T00:00", "8"), lectura("2026-12-01T00:30", "9")])
            self.assertEqual([r["ph"] for r in comun.leer_csv(Path(d) / "2026-12.csv")], ["8", "9"])
            self.assertEqual(len(comun.leer_csv(Path(d) / "2026-11.csv")), 1)


class Catalogo(unittest.TestCase):
    def test_filtra_organismo_y_tema(self):
        def paquete(org, titulo):
            return {"id": titulo, "name": "n", "title": titulo, "organization": {"title": org},
                    "resources": [{"name": "r", "format": "xlsx", "url": "u", "created": "2024-01-02T00:00"}]}
        filas = datos_gob.convertir([paquete("Superintendencia de Servicios Sanitarios", "Aguas servidas"),
                                     paquete("Ministerio de Salud", "Camas de hospital"),
                                     paquete("Municipalidad de Arica", "Agua")])
        self.assertEqual({o: [(f["formato"], f["modificado"]) for f in l] for o, l in filas.items() if l},
                         {"SISS": [("XLSX", "2024-01-02")]})
        self.assertEqual(filas["MINSAL"], [])  # organismo sin conjuntos: CSV solo con encabezado
        self.assertEqual(datos_gob.ruta("DGA/MOP").name, "dga_mop.csv")


class Orquestador(unittest.TestCase):
    def test_una_falla_no_detiene_ni_borra_lo_anterior(self):
        def falla():
            raise comun.ErrorFuente("caída")
        with tempfile.TemporaryDirectory() as d:
            estado = Path(d) / "estado.json"
            estado.write_text('{"mala": {"ok": true, "ultima_ok": "2026-01-01", "resumen": "antes"}}')
            with mock.patch.object(principal, "ESTADO", estado), mock.patch.object(principal.readme, "generar"), \
                    mock.patch.object(principal, "FUENTES", {"mala": falla, "buena": lambda: "listo"}):
                self.assertEqual(principal.main([]), 0)
                self.assertEqual(principal.main(["mala"]), 1)
            final = json.loads(estado.read_text())
            self.assertFalse(final["mala"]["ok"])
            self.assertEqual((final["mala"]["ultima_ok"], final["mala"]["resumen"]), ("2026-01-01", "antes"))
            self.assertTrue(final["buena"]["ok"])

    def test_estatica_reciente_no_se_descarga(self):
        hoy = comun.ahora().isoformat()
        with tempfile.TemporaryDirectory() as d:
            estado = Path(d) / "estado.json"
            estado.write_text(json.dumps({"fija": {"ok": True, "ultima_ok": hoy},
                                          "vieja": {"ok": True, "ultima_ok": "2020-01-01T00:00-03:00"}}))
            f = {"fija": mock.Mock(return_value=""), "vieja": mock.Mock(return_value="")}
            with mock.patch.object(principal, "ESTADO", estado), mock.patch.object(principal.readme, "generar"), \
                    mock.patch.object(principal, "FUENTES", f), mock.patch.object(principal, "ESTATICAS", set(f)):
                principal.main([])
                self.assertEqual((f["fija"].call_count, f["vieja"].call_count), (0, 1))
                principal.main(["fija"])
                self.assertEqual(f["fija"].call_count, 1)


if __name__ == "__main__":
    unittest.main()
