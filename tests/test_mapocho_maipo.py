import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mapocho_maipo import __main__ as principal
from mapocho_maipo import arcgis, comun
from mapocho_maipo.fuentes import datos_gob, dga_laboratorio, dga_linea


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


class EnLinea(unittest.TestCase):
    TABLA = """Pagina 1 de 1<table><tr><th>Nro.</th><th>Fecha</th><th>PH (ph)</th><th>Caudal (m3/seg)</th></tr>
      <tr><td>1</td><td>26/12/2026 10:44</td><td>7.1</td><td>&nbsp;</td></tr>
      <tr><td>2</td><td>26/12/2026 11:14</td><td></td><td></td></tr></table>"""

    def test_tabla(self):
        registros = dga_linea.normalizar("05722002-3", *dga_linea.leer_tabla(self.TABLA))
        self.assertEqual(len(registros), 1)  # la fila sin lecturas se descarta
        self.assertEqual((registros[0]["fecha_hora"], registros[0]["ph"], registros[0]["caudal_m3s"]),
                         ("2026-12-26T10:44", "7.1", ""))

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
        self.assertEqual([(f["organismo"], f["formato"], f["modificado"]) for f in filas], [("SISS", "XLSX", "2024-01-02")])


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


if __name__ == "__main__":
    unittest.main()
