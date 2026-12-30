"""python -m mapocho_maipo [fuente ...]  — descarga las fuentes y regenera el README."""
from __future__ import annotations

import json
import sys
import traceback
from datetime import datetime, timedelta

from . import readme
from .comun import DATOS, ahora, escribir_si_cambia
from .fuentes import ciren_erosion, datos_gob, dga_laboratorio, dga_linea, dga_visor, geo

FUENTES = {  # el orden importa: varias capas se recortan con la cuenca
    "cuencas": geo.cuencas,
    "red_hidrica": geo.red_hidrica,
    "estaciones_dga": geo.estaciones,
    "canales_riego": geo.canales,
    "bocatomas": geo.bocatomas,
    "agua_potable_rural": geo.agua_potable_rural,
    "indice_calidad": geo.indice_calidad,
    "erosion": ciren_erosion.actualizar,
    "dga_laboratorio": dga_laboratorio.actualizar,
    "dga_visor": dga_visor.actualizar,
    "dga_en_linea": dga_linea.actualizar,
    "datos_gob_cl": datos_gob.actualizar,
}
ESTATICAS = {"cuencas", "red_hidrica", "canales_riego", "bocatomas", "indice_calidad", "erosion"}  # se renuevan cada DIAS_ESTATICAS
DIAS_ESTATICAS = 30
ESTADO = DATOS / "estado.json"


def _reciente(previo: dict) -> bool:
    return bool(previo.get("ok")) and ahora() - datetime.fromisoformat(previo["ultima_ok"]) < timedelta(days=DIAS_ESTATICAS)


def main(pedidas: list[str]) -> int:
    if desconocidas := set(pedidas) - set(FUENTES) - {"readme"}:
        print(f"Fuentes desconocidas: {sorted(desconocidas)}. Opciones: {[*FUENTES, 'readme']}")
        return 2
    estado = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    # al nombrar una fuente se fuerza su descarga, aunque sea estática y reciente
    elegidas = [f for f in FUENTES if f in pedidas or
                (not pedidas and not (f in ESTATICAS and _reciente(estado.get(f, {}))))]
    fallas = 0
    for nombre in elegidas:
        momento = ahora().isoformat(timespec="minutes")
        previo = estado.get(nombre, {})
        try:
            resumen = FUENTES[nombre]()
            estado[nombre] = {"ok": True, "intento": momento, "ultima_ok": momento, "resumen": resumen}
            print(f"[ok] {nombre}: {resumen}")
        except Exception as e:  # una fuente caída no debe detener a las demás
            fallas += 1
            estado[nombre] = previo | {"ok": False, "intento": momento, "error": f"{type(e).__name__}: {e}"[:300]}
            print(f"[falla] {nombre}: {e}")
            traceback.print_exc()
            print(f"::warning title=Fuente caída::{nombre}: {type(e).__name__}")
        escribir_si_cambia(ESTADO, json.dumps(estado, ensure_ascii=False, indent=1) + "\n")
    readme.generar(estado, ESTATICAS)
    return 1 if elegidas and fallas == len(elegidas) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
