# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/logica_automatico.py
# QUÉ HACE: Crea un análisis a partir de un solo archivo JPG/TIF: genera tramo, eje y secciones sin CSV.
# USA     : basedatos.py, logica_comun.py, logica_roi.py, logica_tramos.py, modelos.py, nucleo/eje_automatico.py,
#           nucleo/eje_via.py, nucleo/lectura.py
# LO USAN : ui/presentadores/p_tramos.py, ui/vista_tramos.py, tests/test_automatico.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
logica_automatico.py
====================
Análisis a partir de UN SOLO archivo de imagen (.jpg o .tif): sin CSV de ROI, sin eje, sin GCP ni fichas.

  1. crea el tramo y asigna la imagen (la escala sale del GeoTIFF, de los metadatos del dron o de la que indique el usuario);
  2. si la imagen es un corredor de vía (zonas sin datos alrededor), deduce el eje y corta la vía en SECCIONES de
     `seccion_m` metros a lo largo del eje (cada sección es una ROI poligonal que sigue la calzada); si la imagen es un
     rectángulo completo (p. ej. una foto de dron) la divide en una cuadrícula de cuadrados de `seccion_m`;
  3. deja las ROI creadas (rol «sin_asignar») para analizarlas todas con el flujo habitual (presentador/gestor de tareas).

No analiza nada por sí misma: así el trabajo pesado sigue corriendo en el hilo de trabajo con progreso y cancelación.
Las secciones son ROI normales: se pueden revisar, borrar o redibujar en el visor.
"""
import os
import re

import cv2
import numpy as np

from app import logica_roi, logica_tramos
from app.basedatos import nueva_sesion
from app.logica_comun import ErrorValidacion
from app.modelos import Tramo
from app.nucleo import eje_automatico as _ea
from app.nucleo.eje_via import EjeVia
from app.nucleo.lectura import abrir
from sqlalchemy import select

EXTENSIONES_ADMITIDAS = (".jpg", ".jpeg", ".tif", ".tiff")
FILTRO_ARCHIVOS = [("Imagen (JPG o TIF)", "*.jpg *.jpeg *.tif *.tiff")]
SECCION_M_DEFECTO = 20.0
MAX_SECCIONES = 300
MIN_AREA_M2 = 1.0                 # las secciones con menos área útil se descartan (migajas en los extremos)


# ▸ FUNCIÓN: Acepta únicamente los formatos soportados.
def validar_archivo(ruta):
    if not ruta or not os.path.isfile(ruta):
        raise ErrorValidacion({"archivo": "elija un archivo de imagen existente"})
    if not str(ruta).lower().endswith(EXTENSIONES_ADMITIDAS):
        raise ErrorValidacion({"archivo": "el programa trabaja con imágenes .jpg o .tif"})


def _codigo_libre(ruta):
    base = re.sub(r"[^A-Za-z0-9_-]+", "_", os.path.splitext(os.path.basename(ruta))[0]).strip("_")[:24] or "IMG"
    with nueva_sesion() as s:
        usados = set(s.scalars(select(Tramo.codigo)))
    cod, n = base, 2
    while cod in usados:
        cod, n = f"{base}-{n}", n + 1
    return cod


def _poligono(mascara, f, ancho, alto):
    """Contorno exterior (px del ortomosaico) de la mayor componente de `mascara` (baja resolución, factor f)."""
    cs, _ = cv2.findContours(mascara.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cs:
        return None
    c = max(cs, key=cv2.contourArea)
    c = cv2.approxPolyDP(c, 1.5, True).reshape(-1, 2)
    if len(c) < 3:
        return None
    pts = [[round(float(min(max(x * f, 0), ancho)), 1), round(float(min(max(y * f, 0), alto)), 1)] for x, y in c]
    return pts


# ▸ FUNCIÓN: Divide la franja de la vía en secciones a lo largo del eje.
def secciones_de_corredor(lector, eje_vertices, seccion_m):
    """[(poligono_px, s_ini_m, s_fin_m)] a lo largo del eje: cada píxel de datos va a la sección de su proyección."""
    valido, f = _ea.mascara_datos(lector)
    gsd_m = lector.gsd_cm / 100.0
    eje = EjeVia(eje_vertices, gsd_m)
    ys, xs = np.nonzero(valido)
    s_px, _, _, _ = eje.proyectar((xs + 0.5) * f, (ys + 0.5) * f)
    # ── FÓRMULA: Sección a la que pertenece cada píxel
    #    k = ⌊ s (px) · gsd_m / longitud_de_sección ⌋
    idx = np.floor(s_px * gsd_m / seccion_m).astype(int)
    out = []
    for k in range(int(idx.max()) + 1):
        sel = idx == k
        if not sel.any():
            continue
        m = np.zeros(valido.shape, np.uint8)
        m[ys[sel], xs[sel]] = 1
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        # ── FÓRMULA: Área de la sección (m²)
        #    A = píxeles reducidos · (f · gsd_m)²
        if m.sum() * (f * gsd_m) ** 2 < MIN_AREA_M2:
            continue
        poli = _poligono(m, f, lector.ancho, lector.alto)
        if poli:
            out.append((poli, k * seccion_m, min((k + 1) * seccion_m, eje.longitud_m)))
    return out


# ▸ FUNCIÓN: Divide una imagen rectangular en cuadrados (cuando no se puede deducir el eje).
def cuadricula(ancho, alto, gsd_cm, seccion_m):
    """Cuadrados de `seccion_m` que cubren la imagen: [(x0, y0, x1, y1)]; el último de cada fila/columna absorbe el resto
    si es menor que la mitad."""
    # ── FÓRMULA: Lado de la cuadrícula (px)
    #    lado = máx(64, sección_m · 100 / gsd_cm)
    lado = max(64, int(round(seccion_m * 100.0 / gsd_cm)))

    def cortes(n):
        c = list(range(0, n, lado)) + [n]
        if len(c) > 2 and c[-1] - c[-2] < lado / 2:
            c.pop(-2)
        return list(zip(c[:-1], c[1:]))
    return [(a, b, c, d) for b, d in cortes(alto) for a, c in cortes(ancho)]


# ▸ FUNCIÓN: Flujo completo: tramo + ortomosaico + eje + ROI.
def preparar_desde_imagen(ruta, gsd_cm=None, seccion_m=SECCION_M_DEFECTO, codigo=None, progreso=None):
    """Crea tramo + eje + secciones a partir de una imagen. Devuelve dict con `tramo`, `n_rois`, `con_eje`,
    `advertencias`. Si algo falla después de crear el tramo, el tramo se borra (no quedan restos a medias)."""
    validar_archivo(ruta)
    try:
        seccion_m = float(seccion_m)
    except (TypeError, ValueError):
        raise ErrorValidacion({"seccion_m": "indique la longitud de sección en metros"}) from None
    if not 2.0 <= seccion_m <= 500.0:
        raise ErrorValidacion({"seccion_m": "la sección debe medir entre 2 y 500 m"})

    def avance(f, txt):
        if progreso:
            progreso(f, txt)
    codigo = codigo or _codigo_libre(ruta)
    avance(0.05, "Creando el tramo…")
    logica_tramos.crear_tramo({"codigo": codigo})
    try:
        t = logica_tramos.asignar_ortomosaico(codigo, ruta, gsd_cm=gsd_cm)
        adv = list(t.get("advertencias", []))
        lector = abrir(ruta, gsd_cm=t["gsd_cm"])
        try:
            con_eje, secciones = False, []
            avance(0.2, "Buscando el eje de la vía…")
            try:
                e = logica_tramos.eje_automatico(codigo)
                con_eje = True
                adv += [a for a in e.get("advertencias", []) if a not in adv]
                avance(0.5, "Cortando la vía en secciones…")
                eje_v = [tuple(v) for v in e["vertices_px"]]
                secciones = [{"poligono_px": p, "s0": a, "s1": b} for p, a, b in secciones_de_corredor(lector, eje_v, seccion_m)]
            except ErrorValidacion:
                adv.append("La imagen no es un corredor con zonas sin datos: no se pudo deducir el eje; se divide en una "
                           f"cuadrícula de {seccion_m:g} m. Dibuje o importe el eje si quiere clasificar longitudinal/transversal.")
            if not secciones:
                con_eje = con_eje and bool(secciones)
                secciones = [{"caja": c} for c in cuadricula(t["ancho_px"], t["alto_px"], t["gsd_cm"], seccion_m)]
        finally:
            lector.cerrar()
        if len(secciones) > MAX_SECCIONES:
            raise ErrorValidacion({"seccion_m": f"saldrían {len(secciones)} secciones (máximo {MAX_SECCIONES}): use una "
                                                f"sección más larga"})
        avance(0.7, f"Creando {len(secciones)} ROI…")
        for i, sec in enumerate(secciones, 1):
            if "poligono_px" in sec:
                xs, ys = [p[0] for p in sec["poligono_px"]], [p[1] for p in sec["poligono_px"]]
                caja = (int(min(xs)), int(min(ys)), int(np.ceil(max(xs))), int(np.ceil(max(ys))))
            else:
                caja = sec["caja"]
            datos = {"codigo": f"S{i:03d}", "x0": caja[0], "y0": caja[1], "x1": caja[2], "y1": caja[3],
                     "rol": "sin_asignar", "origen": "automatico",
                     "tipo_campo": "sano", "observaciones": "Sección automática (sin verificación de campo; el tipo «sano» es solo un marcador)"}
            if "poligono_px" in sec:
                datos["poligono_px"] = sec["poligono_px"]
            logica_roi.crear_roi(codigo, datos)
        avance(1.0, "Listo")
        return {"tramo": logica_tramos.obtener_tramo(codigo), "n_rois": len(secciones), "con_eje": con_eje,
                "advertencias": adv}
    except Exception:
        try:
            logica_tramos.eliminar_tramo(codigo, confirmar=True)
        except Exception:
            pass
        raise
