# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : tests/memoria_via_larga.py
# QUÉ HACE: Mide la memoria al procesar una vía sintética de 100 000 px.
# USA     : nucleo/eje_via.py, nucleo/parametros.py, nucleo/pipeline.py, tests/sintetico.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
Script de medición (lo usa tests/test_memoria.py): procesa una vía sintética de 100 000 x 2 000 px
(200 Mpx, 500 m a 0.5 cm/px) sin archivo, por teselas, y reporta el pico de memoria del proceso.
Uso:  python -m tests.memoria_via_larga [ancho] [alto] [metodo]   (metodo: actual | sun)
"""
import json
import sys
import time

from app.nucleo.eje_via import EjeVia
from app.nucleo.parametros import Params
from app.nucleo.pipeline import analizar_region
from tests.sintetico import LectorViaLarga


def pico_memoria_mb():
    try:
        import resource                      # solo Linux/macOS
    except ImportError:
        return None
    pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return pico / (1024 * 1024) if sys.platform == "darwin" else pico / 1024


# ▸ FUNCIÓN: Ejecuta la medición en un proceso propio.
def main(ancho=100_000, alto=2_000, metodo="actual"):
    lector = LectorViaLarga(ancho=ancho, alto=alto)
    p = Params()
    eje = EjeVia([(0, alto / 2), (ancho, alto / 2)], p.gsd_m)
    t0 = time.time()
    res = analizar_region(lector, (0, 0, ancho, alto), p, eje=eje, tesela_px=2048, metodo=metodo)
    print(json.dumps({
        "metodo": metodo, "pico_mb": pico_memoria_mb(), "segundos": round(time.time() - t0, 1), "n_teselas": res.n_teselas,
        "n_detecciones": len(res.detecciones), "esperadas": len(lector.posiciones_grietas()),
        "tipos": sorted({d.tipo for d in res.detecciones}),
        "progresivas": [d.progresiva_m for d in res.detecciones],
        "anchos_mm": [d.ancho_mm for d in res.detecciones],
        "calidad": res.calidad.calidad,
    }))


if __name__ == "__main__":
    a = sys.argv[1:]
    main(int(a[0]) if len(a) > 0 else 100_000, int(a[1]) if len(a) > 1 else 2_000, a[2] if len(a) > 2 else "actual")
