# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/nucleo/metadatos_dron.py
# QUÉ HACE: Lee los datos de vuelo de fotos DJI y estima la escala (cm/px).
# LO USAN : logica_tramos.py, ui/presentadores/p_tramos.py, tests/test_dron.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
metadatos_dron.py
=================
Metadatos de vuelo de las fotos de dron (JPG con XMP de DJI: Mavic 3E/3T/3, Mini, Air, Phantom 4 RTK...).

Una foto de dron NO trae la resolución (cm/px) como un GeoTIFF; lo más cercano es:

    GSD ≈ altura sobre el suelo / distancia focal en píxeles       (cámara cenital, relieve plano)

DJI guarda la distancia focal calibrada en píxeles (`CalibratedFocalLength`) y la altura RELATIVA AL PUNTO DE DESPEGUE
(`RelativeAltitude`). Esa altura NO es la altura sobre la calzada: si la vía está más abajo o más arriba que el punto
de despegue (ladera, quebrada, puente), el GSD estimado es PEOR de lo real que parece. Con las fotos de prueba (Cusco,
vuelo a +33.6 m del despegue) el cálculo da 0.90 cm/px, pero un auto de 4.4 m mide ~255 px, o sea ~1.7 cm/px. Por eso
el resultado es solo una ESTIMACIÓN: hay que confirmarla midiendo un objeto de tamaño conocido (`gsd_desde_referencia`)
o usar el GSD que informa el programa de fotogrametría al generar el ortomosaico (que sí usa el modelo del terreno).

El módulo solo lee texto XMP (no decodifica la imagen), así que es rápido aun con fotos de 20+ Mpx, y no depende de
Pillow. Núcleo: sin base de datos ni interfaz.
"""
import os
import re
from dataclasses import asdict, dataclass
from typing import Optional

LEER_BYTES = 262144                       # el bloque XMP está en los primeros KB del JPG
EXTENSIONES_FOTO = (".jpg", ".jpeg")
_ATRIBUTO = re.compile(r'drone-dji:(\w+)\s*=\s*"([^"]*)"')
_ELEMENTO = re.compile(r"<drone-dji:(\w+)>([^<]*)</drone-dji:\1>")


@dataclass
class MetadatosDron:
    fabricante: str = "DJI"
    altura_relativa_m: Optional[float] = None       # sobre el punto de despegue (NO sobre el suelo)
    altitud_absoluta_m: Optional[float] = None
    latitud: Optional[float] = None
    longitud: Optional[float] = None
    cabeceo_camara_deg: Optional[float] = None      # -90 = cámara cenital (nadir)
    rumbo_deg: Optional[float] = None
    focal_px: Optional[float] = None                # distancia focal calibrada, en píxeles
    gps_rtk: bool = False
    fuente_gps: str = ""                            # 'RTK', 'GPS'... tal como la declara el archivo

    # ── FÓRMULA: Cámara cenital
    #    |cabeceo + 90°| ≤ 10°
    @property
    def es_cenital(self):
        """Cámara apuntando al suelo (±10°): requisito de un ortomosaico o una foto nadir."""
        return self.cabeceo_camara_deg is not None and abs(self.cabeceo_camara_deg + 90.0) <= 10.0

    # ── FÓRMULA: GSD estimado de una foto de dron
    #    GSD (cm/px) = 100 · altura_relativa (m) / focal (px)
    @property
    def gsd_estimado_cm(self):
        """cm/px = altura relativa / focal en px (None si falta algún dato). ESTIMACIÓN: ver el docstring del módulo."""
        if not self.altura_relativa_m or not self.focal_px or self.altura_relativa_m <= 0 or self.focal_px <= 0:
            return None
        return round(100.0 * self.altura_relativa_m / self.focal_px, 3)

    def a_dict(self):
        d = asdict(self)
        d["gsd_estimado_cm"], d["es_cenital"] = self.gsd_estimado_cm, self.es_cenital
        return d


def _numero(x):
    try:
        return float(str(x).strip().replace("+", ""))
    except ValueError:
        return None


# ▸ FUNCIÓN: Extrae los metadatos XMP del JPG.
def leer_metadatos(ruta) -> Optional[MetadatosDron]:
    """Metadatos DJI del XMP de un JPG, o None si el archivo no es un JPG o no trae datos de dron (p. ej. un GeoTIFF)."""
    if not str(ruta).lower().endswith(EXTENSIONES_FOTO) or not os.path.isfile(ruta):
        return None
    try:
        with open(ruta, "rb") as f:
            bloque = f.read(LEER_BYTES)
    except OSError:
        return None
    ini = bloque.find(b"<x:xmpmeta")
    if ini < 0:
        return None
    fin = bloque.find(b"</x:xmpmeta>", ini)
    texto = bloque[ini:fin if fin > 0 else None].decode("utf-8", errors="replace")
    v = dict(_ATRIBUTO.findall(texto))
    v.update(dict(_ELEMENTO.findall(texto)))
    if not any(k in v for k in ("RelativeAltitude", "CalibratedFocalLength", "GpsLatitude")):
        return None
    gps = v.get("GpsStatus", "") or ""
    rumbo = _numero(v.get("FlightYawDegree", v.get("GimbalYawDegree")))
    return MetadatosDron(
        altura_relativa_m=_numero(v.get("RelativeAltitude")), altitud_absoluta_m=_numero(v.get("AbsoluteAltitude")),
        latitud=_numero(v.get("GpsLatitude")), longitud=_numero(v.get("GpsLongitude")),
        cabeceo_camara_deg=_numero(v.get("GimbalPitchDegree")), rumbo_deg=rumbo,
        focal_px=_numero(v.get("CalibratedFocalLength")), gps_rtk=gps.upper() == "RTK", fuente_gps=gps)


# ── FÓRMULA: GSD a partir de una distancia conocida
#    GSD (cm/px) = 100 · distancia (m) / distancia (px)
def gsd_desde_referencia(distancia_px, distancia_m):
    """Escala (cm/px) a partir de una distancia conocida medida en la imagen (largo de un auto, ancho de carril,
    separación entre marcas...). Es la forma más confiable de fijar la escala de una foto suelta."""
    d_px, d_m = float(distancia_px), float(distancia_m)
    if d_px <= 0 or d_m <= 0:
        raise ValueError("La distancia en píxeles y en metros deben ser mayores que 0")
    return round(100.0 * d_m / d_px, 4)


# ▸ FUNCIÓN: Explica al usuario de dónde sale la escala estimada.
def texto_estimacion(m: MetadatosDron) -> str:
    """Mensaje para el usuario sobre de dónde sale el GSD y por qué hay que confirmarlo."""
    g = m.gsd_estimado_cm
    if g is None:
        return "La foto trae datos de dron pero no los suficientes para estimar la escala (altura y distancia focal)."
    s = (f"Escala ESTIMADA {g:g} cm/px = altura de vuelo {m.altura_relativa_m:g} m / focal {m.focal_px:g} px. "
         f"La altura es respecto al punto de despegue, no a la calzada: si la vía está más abajo o arriba, la escala "
         f"real es mayor/menor. Confírmela midiendo un objeto de tamaño conocido (herramienta «Medir» del visor).")
    if not m.es_cenital:
        s += f" Además, la cámara no apunta al suelo (cabeceo {m.cabeceo_camara_deg:g}°): la escala varía en la imagen."
    return s
