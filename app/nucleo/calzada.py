# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/nucleo/calzada.py
# QUÉ HACE: Máscara automática de asfalto: excluye marcas viales, vehículos, sombras y suelo.
# LO USAN : logica_deteccion.py, nucleo/calidad.py, nucleo/pipeline.py, tests/test_dron.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
calzada.py
==========
Máscara AUTOMÁTICA de calzada para ortofotos reales (dron, 1-3 cm/px).

El pipeline original suponía que la ROI contiene solo pavimento. En una ortofoto real, un rectángulo sobre una vía
con curvas incluye además marcas viales, vehículos, sombras de postes y cables, aceras, suelo, techos y vegetación; y
todo eso produce «grietas» y «baches» falsos. Este módulo separa el asfalto del resto con dos criterios simples y
explicables (sin entrenamiento):

  1. CROMA: el asfalto es casi gris (a*, b* de CIELAB cerca de 0). Se excluye lo coloreado: vehículos de color, techos,
     suelo, líneas amarillas, lonas, vegetación seca.
  2. LUMINANCIA RELATIVA al asfalto de la región (mediana de L de los píxeles grises): se excluye lo mucho más claro
     (marcas blancas, vehículos blancos, techos de zinc) y lo mucho más oscuro (sombras, neumáticos, llantas).

Además se excluye un margen alrededor de lo excluido, porque el borde de una marca o de una sombra es un contraste
fuerte que el detector tomaría por grieta.

La referencia de luminancia se calcula UNA vez para toda la región (histograma acumulado por teselas, ver
`AcumuladorReferencia`) para que el resultado no dependa del tamaño de tesela.

Límites conocidos (documentados en el MANUAL): la sombra tenue de un cable (contraste bajo y 1-2 px de ancho) no se
excluye; las aceras de concreto gris sí pasan como calzada, por eso conviene dibujar la ROI sobre la calzada.
"""
import cv2
import numpy as np

MIN_PIXELES_REFERENCIA = 2000        # menos píxeles grises que esto: no hay referencia fiable
MAX_MARGEN_PX = 15


# ▸ FUNCIÓN: Separa luminosidad y color de la imagen.
def luminancia_croma(rgb):
    """(L, croma) como float32. L en la escala 0-255 de OpenCV (L* x 2.55); croma = hipot(a*, b*) en esa misma escala."""
    # ── FÓRMULA: Luminancia y croma (CIELAB de OpenCV)
    #    croma = √((a − 128)² + (b − 128)²)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    lab = cv2.GaussianBlur(lab, (0, 0), 1.0)         # el JPEG submuestrea el croma: se suaviza para no tener ruido
    L = lab[..., 0].astype(np.float32)
    croma = np.hypot(lab[..., 1].astype(np.float32) - 128.0, lab[..., 2].astype(np.float32) - 128.0)
    return L, croma


# ▸ CLASE: Obtiene la luminosidad típica del asfalto de toda la región.
class AcumuladorReferencia:
    """Histograma de L de los píxeles grises (croma bajo) de toda la región, acumulado tesela a tesela."""

    def __init__(self, p):
        self._p = p
        self.hist = np.zeros(256, np.int64)

    def agregar(self, rgb, nodata=None):
        L, croma = luminancia_croma(rgb)
        sel = croma <= self._p.calzada_croma_max
        if nodata is not None:
            sel &= ~nodata
        sel &= (L > 15) & (L < 245)                   # fuera lo casi negro/blanco puro (NoData, brillos de vidrio)
        self.hist += np.bincount(L[sel].astype(np.uint8), minlength=256)[:256]

    def referencia(self):
        """Mediana de L del asfalto, o None si no hay píxeles grises suficientes."""
        n = int(self.hist.sum())
        if n < MIN_PIXELES_REFERENCIA:
            return None
        # ── FÓRMULA: Mediana de L obtenida del histograma
        #    primer L cuya frecuencia acumulada llega a n/2
        return float(np.searchsorted(np.cumsum(self.hist), n / 2.0))


def _abrir(mascara, lado):
    """Apertura morfológica: quita lo más delgado que `lado` px (ruido, grietas, hilos)."""
    return cv2.morphologyEx(mascara.astype(np.uint8), cv2.MORPH_OPEN, np.ones((lado, lado), np.uint8)) > 0


# ▸ FUNCIÓN: True donde el píxel es asfalto analizable.
def mascara_calzada(rgb, p, ref_L):
    """True = píxel de asfalto analizable. `ref_L`: luminancia mediana del asfalto (None = solo criterio de croma)."""
    L, croma = luminancia_croma(rgb)
    excluido = _abrir(croma > p.calzada_croma_max, 3)
    if ref_L is not None:
        # solo AREAS claras u oscuras (marca, vehículo, sombra): una grieta oscura y delgada no debe borrarse a sí misma
        # ── FÓRMULA: Exclusión de zonas muy claras o muy oscuras
        #    claro: L > L_ref + dL_claro ;  oscuro: L < L_ref − dL_oscuro
        #    lado mínimo (px) = calzada_ancho_min_m / gsd_m
        lado = max(3, int(round(p.calzada_ancho_min_m / p.gsd_m)))
        excluido |= _abrir(L > ref_L + p.calzada_dL_claro, lado)
        excluido |= _abrir(L < ref_L - p.calzada_dL_oscuro, lado)
    excluido = excluido.astype(np.uint8)
    # ── FÓRMULA: Margen de seguridad alrededor de lo excluido (px)
    #    margen = calzada_margen_m / gsd_m, entre 0 y MAX_MARGEN_PX
    margen = int(np.clip(round(p.calzada_margen_m / p.gsd_m), 0, MAX_MARGEN_PX))
    if margen > 0:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margen + 1, 2 * margen + 1))
        excluido = cv2.dilate(excluido, k)
    return excluido == 0


# ▸ CLASE: Limita el análisis al interior de una ROI poligonal.
class MascaraPoligono:
    """Máscara (por ventanas) de un polígono en píxeles del ortomosaico: 255 dentro, 0 fuera.

    Tiene la misma interfaz de lectura que los lectores de `lectura.py` para usarse como `mascara_via` del pipeline:
    `leer(x0, y0, x1, y1)` -> (array [h, w, 1] uint8, None). Nunca se rasteriza el ortomosaico entero."""

    def __init__(self, vertices):
        v = np.asarray(vertices, dtype=np.float64)
        if v.ndim != 2 or v.shape[1] != 2 or len(v) < 3:
            raise ValueError("Un polígono necesita al menos 3 vértices (x, y)")
        self.vertices = v

    def leer(self, x0, y0, x1, y1):
        w, h = int(x1 - x0), int(y1 - y0)
        m = np.zeros((h, w), np.uint8)
        pts = np.round((self.vertices - [x0, y0]) * 16).astype(np.int32)       # sub-píxel (shift = 4 bits)
        cv2.fillPoly(m, [pts], 255, lineType=cv2.LINE_8, shift=4)
        return m[..., None], None

    def cerrar(self):
        pass
