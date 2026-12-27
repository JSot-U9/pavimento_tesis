# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/nucleo/lectura.py
# QUÉ HACE: Lee el ortomosaico por ventanas para no cargarlo entero en memoria.
# USA     : nucleo/estructuras.py, nucleo/geo.py
# LO USAN : autoprueba.py, ejemplo_taray.py, logica_automatico.py, logica_deteccion.py, logica_tramos.py,
#           ui/imagen_visor.py, scripts/comparar_rendimiento.py, tests/conftest.py, tests/test_ancho.py,
#           tests/test_caracteristicas.py y 8 más
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
lectura.py
==========
Lectura del ortomosaico POR VENTANAS: el programa nunca debe cargar el ortomosaico completo.

Interfaz común de todos los lectores:
    lector.ancho, lector.alto          tamaño en píxeles
    lector.gsd_cm                      resolución (cm/px) si el archivo la trae (si no, None)
    lector.transformacion              geo.Transformacion si hay georreferenciación (si no, None)
    lector.epsg                        código EPSG del CRS si se conoce (si no, None)
    lector.leer(x0, y0, x1, y1)        -> (rgb uint8 [h,w,3], nodata bool [h,w] | None)
    lector.cerrar()

Lectores:
  - LectorRasterio: lectura real por ventanas (GeoTIFF). Requiere `rasterio` (opcional).
  - LectorTifffile: GeoTIFF por teselas SIN rasterio (usa `tifffile`, que ya instala scikit-image; para compresión LZW/
                    JPEG/Deflate-predictor necesita además `imagecodecs`). Lee la georreferenciación de las etiquetas GeoTIFF.
  - LectorOpenCV:   alternativa sin rasterio. OpenCV/Pillow DECODIFICAN LA IMAGEN COMPLETA (no hay
                    lectura parcial para PNG/JPG), así que se limita por tamaño: si la imagen
                    supera `max_pixeles` se rechaza con un mensaje que explica cómo convertirla.
  - LectorArray:    sobre un arreglo ya en memoria (pruebas, ROI pequeñas, imágenes de ejemplo).
"""
import os

import cv2
import numpy as np

from app.nucleo.estructuras import ErrorDependencia, ErrorLectura
from app.nucleo.geo import Transformacion

try:                                    # opcional
    import rasterio
    from rasterio.windows import Window
    HAY_RASTERIO = True
except ImportError:                     # pragma: no cover
    rasterio = None
    HAY_RASTERIO = False

try:                                    # opcional
    import tifffile
    HAY_TIFFFILE = True
except ImportError:                     # pragma: no cover
    tifffile = None
    HAY_TIFFFILE = False

# Límite del respaldo OpenCV: ~120 Mpx = ~360 MB de RGB (más la copia temporal de decodificación).
MAX_PIXELES_OPENCV = 120_000_000
EXTENSIONES_TIFF = (".tif", ".tiff")


def _a_uint8(arr):
    if arr.dtype == np.uint8:
        return arr
    if arr.dtype == np.uint16:
        return (arr // 257).astype(np.uint8)
    return np.clip(arr, 0, 255).astype(np.uint8)


def _recortar(x0, y0, x1, y1, ancho, alto):
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(ancho, int(x1)), min(alto, int(y1))
    if x1 <= x0 or y1 <= y0:
        raise ValueError(f"Ventana fuera del ortomosaico ({ancho}x{alto} px)")
    return x0, y0, x1, y1


# ▸ CLASE: Lector sobre una imagen ya en memoria.
class LectorArray:
    """Lector sobre un arreglo RGB en memoria."""

    def __init__(self, rgb, gsd_cm=None, nodata=None, transformacion=None, epsg=None):
        if rgb.ndim != 3 or rgb.shape[2] != 3:
            raise ValueError("El arreglo debe tener forma (alto, ancho, 3)")
        self._rgb, self._nodata = _a_uint8(rgb), nodata
        self.alto, self.ancho = rgb.shape[:2]
        self.gsd_cm, self.transformacion, self.epsg = gsd_cm, transformacion, epsg

    def leer(self, x0, y0, x1, y1):
        x0, y0, x1, y1 = _recortar(x0, y0, x1, y1, self.ancho, self.alto)
        nd = None if self._nodata is None else self._nodata[y0:y1, x0:x1].copy()
        return self._rgb[y0:y1, x0:x1].copy(), nd

    def cerrar(self):
        pass


# ▸ CLASE: Respaldo que decodifica el archivo completo, con límite de tamaño.
class LectorOpenCV:
    """Respaldo sin rasterio: decodifica el archivo completo UNA vez (con tope de tamaño)."""

    def __init__(self, ruta, gsd_cm=None, max_pixeles=MAX_PIXELES_OPENCV):
        if not os.path.isfile(ruta):
            raise ErrorLectura(f"No existe el archivo: {ruta}")
        try:                            # np.fromfile admite rutas con tildes en Windows (imread no)
            datos = np.fromfile(ruta, dtype=np.uint8)
            img = cv2.imdecode(datos, cv2.IMREAD_UNCHANGED)
        except Exception as e:          # pragma: no cover
            raise ErrorLectura(f"No se pudo leer {ruta}: {e}") from e
        if img is None:
            raise ErrorLectura(f"Formato de imagen no soportado o archivo dañado: {ruta}")
        if img.shape[0] * img.shape[1] > max_pixeles:
            raise ErrorLectura(
                f"La imagen tiene {img.shape[1]}x{img.shape[0]} px y supera el límite del lector sin rasterio "
                f"({max_pixeles:,} px). Instale 'rasterio' (pip install rasterio) o convierta el ortomosaico "
                f"a GeoTIFF con teselas desde QGIS (Exportar > Guardar ráster como...).")
        nodata = None
        if img.ndim == 2:
            img = cv2.cvtColor(_a_uint8(img), cv2.COLOR_GRAY2BGR)
        elif img.shape[2] == 4:
            nodata = img[..., 3] == 0
            img = img[..., :3]
        rgb = cv2.cvtColor(_a_uint8(img), cv2.COLOR_BGR2RGB)
        self._lector = LectorArray(rgb, gsd_cm=gsd_cm, nodata=nodata)
        self.ancho, self.alto = self._lector.ancho, self._lector.alto
        self.gsd_cm, self.transformacion, self.epsg = gsd_cm, None, None

    def leer(self, x0, y0, x1, y1):
        return self._lector.leer(x0, y0, x1, y1)

    def cerrar(self):
        self._lector = None


# ▸ CLASE: Lectura por ventanas con rasterio.
class LectorRasterio:
    """Lectura real por ventanas de un GeoTIFF (solo se decodifican las teselas que se piden)."""

    def __init__(self, ruta):
        if not HAY_RASTERIO:
            raise ErrorLectura("rasterio no está instalado (pip install rasterio)")
        try:
            self._ds = rasterio.open(ruta)
        except Exception as e:
            raise ErrorLectura(f"No se pudo abrir {ruta}: {e}") from e
        if self._ds.count < 3:
            self._ds.close()
            raise ErrorLectura("El ortomosaico debe tener al menos 3 bandas (R, G, B)")
        self.ancho, self.alto = self._ds.width, self._ds.height
        afin = self._ds.transform
        self.transformacion = None if afin.is_identity else Transformacion.desde_afin(afin)
        proyectado = self._ds.crs is not None and self._ds.crs.is_projected
        self.gsd_cm = abs(afin.a) * 100.0 if proyectado else None
        self.epsg = self._ds.crs.to_epsg() if self._ds.crs is not None else None

    def leer(self, x0, y0, x1, y1):
        x0, y0, x1, y1 = _recortar(x0, y0, x1, y1, self.ancho, self.alto)
        ventana = Window(x0, y0, x1 - x0, y1 - y0)
        datos = self._ds.read([1, 2, 3], window=ventana)                 # (3, h, w)
        rgb = np.ascontiguousarray(np.moveaxis(_a_uint8(datos), 0, -1))
        mascara = self._ds.dataset_mask(window=ventana)                  # 255 = dato válido
        nodata = (mascara == 0) if (mascara == 0).any() else None
        return rgb, nodata

    def cerrar(self):
        if self._ds is not None:
            self._ds.close()
            self._ds = None


# ▸ CLASE: Lectura por teselas de GeoTIFF sin rasterio.
class LectorTifffile:
    """GeoTIFF por teselas con `tifffile` (sin rasterio). Solo TIFF en teselas (o en tiras) con píxeles entrelazados.

    Solo se decodifican las teselas que cruzan la ventana pedida. Un cuarto canal declarado como alfa (o la etiqueta
    GDAL_NODATA) marca los píxeles sin datos, igual que `dataset_mask` de rasterio."""

    def __init__(self, ruta):
        if not HAY_TIFFFILE:
            raise ErrorLectura("tifffile no está instalado (pip install tifffile)")
        try:
            self._tf = tifffile.TiffFile(ruta)
            pag = self._tf.pages[0]
        except Exception as e:
            raise ErrorLectura(f"No se pudo abrir {ruta}: {e}") from e
        self._pag, self._fh = pag, self._tf.filehandle
        if not pag.is_tiled or pag.planarconfig != 1 or pag.samplesperpixel < 3 or pag.bitspersample not in (8, 16):
            self.cerrar()
            raise ErrorLectura("LectorTifffile solo lee GeoTIFF en teselas, RGB(A) entrelazado de 8 o 16 bits")
        self.alto, self.ancho = pag.imagelength, pag.imagewidth
        self._nodata_valor = self._valor_nodata(pag)
        self._alfa = pag.samplesperpixel == 4 and len(pag.extrasamples) == 1 and int(pag.extrasamples[0]) in (1, 2)
        self._comprobar_decodificador()
        self.transformacion, self.gsd_cm, self.epsg = self._georreferencia(pag)

    @staticmethod
    def _valor_nodata(pag):
        t = pag.tags.get(42113)                                           # GDAL_NODATA (texto)
        try:
            return float(str(t.value).strip("\x00 ")) if t is not None else None
        except ValueError:
            return None

    def _comprobar_decodificador(self):
        try:                                                              # una tesela de prueba: falla pronto y claro
            self._tesela(0)
        except Exception as e:
            self.cerrar()
            if "imagecodecs" in str(e) or isinstance(e, (ImportError, NotImplementedError)):
                raise ErrorDependencia(
                    f"No se pueden decodificar las teselas del TIFF ({e}). Falta la librería 'imagecodecs' "
                    f"(pip install imagecodecs).", ("imagecodecs",)) from e
            raise ErrorLectura(f"No se pueden decodificar las teselas del TIFF ({e}).") from e

    @staticmethod
    def _georreferencia(pag):
        tags = pag.tags
        escala, punto, modelo = (tags.get(n) for n in (33550, 33922, 34264))
        tr = None
        if modelo is not None and len(modelo.value) == 16:
            m = modelo.value
            tr = Transformacion(m[0], m[1], m[3], m[4], m[5], m[7])
        elif escala is not None and punto is not None and len(punto.value) >= 6:
            sx, sy = escala.value[0], escala.value[1]
            i, j, _, x, y, _ = punto.value[:6]
            tr = Transformacion(sx, 0.0, x - i * sx, 0.0, -sy, y + j * sy)
        epsg = None
        try:
            epsg = int(pag.geotiff_tags.get("ProjectedCSTypeGeoKey") or 0) or None
        except Exception:
            epsg = None
        proyectado = epsg is not None and epsg != 32767
        gsd = abs(tr.a) * 100.0 if (tr is not None and proyectado) else None
        return tr, gsd, epsg

    def _tesela(self, idx):
        pag = self._pag
        self._fh.seek(pag.dataoffsets[idx])
        datos = self._fh.read(pag.databytecounts[idx])
        seg = pag.decode(datos, idx)[0]                                   # (1, th, tw, bandas)
        return seg[0]

    def leer(self, x0, y0, x1, y1):
        x0, y0, x1, y1 = _recortar(x0, y0, x1, y1, self.ancho, self.alto)
        pag = self._pag
        tw, th = pag.tilewidth, pag.tilelength
        por_fila = -(-self.ancho // tw)
        n = pag.samplesperpixel
        out = np.zeros((y1 - y0, x1 - x0, n), dtype=pag.dtype)
        for ty in range(y0 // th, (y1 - 1) // th + 1):
            for tx in range(x0 // tw, (x1 - 1) // tw + 1):
                idx = ty * por_fila + tx
                if pag.databytecounts[idx] == 0:
                    continue
                t = self._tesela(idx)
                ax, ay = max(x0, tx * tw), max(y0, ty * th)
                bx, by = min(x1, tx * tw + tw), min(y1, ty * th + th)
                out[ay - y0:by - y0, ax - x0:bx - x0] = t[ay - ty * th:by - ty * th, ax - tx * tw:bx - tx * tw, :n]
        rgb = np.ascontiguousarray(_a_uint8(out[..., :3]))
        nodata = None
        if self._alfa:
            m = out[..., 3] == 0
            nodata = m if m.any() else None
        elif self._nodata_valor is not None:
            m = np.all(out[..., :3] == self._nodata_valor, axis=-1)
            nodata = m if m.any() else None
        return rgb, nodata

    def leer_reducido(self, region, salida, bloque=2048):
        """RGB de `region` reducido a `salida` = (ancho, alto), leyendo por bloques (memoria acotada: sirve para la
        miniatura de un mosaico de cientos de Mpx)."""
        x0, y0, x1, y1 = _recortar(*region, self.ancho, self.alto)
        sw, sh = max(1, int(salida[0])), max(1, int(salida[1]))
        w, h = x1 - x0, y1 - y0
        sx, sy = sw / float(w), sh / float(h)
        out = np.zeros((sh, sw, 3), np.uint8)
        for by in range(y0, y1, bloque):
            for bx in range(x0, x1, bloque):
                ex, ey = min(bx + bloque, x1), min(by + bloque, y1)
                rgb, _ = self.leer(bx, by, ex, ey)
                ox0, ox1 = int(round((bx - x0) * sx)), int(round((ex - x0) * sx))
                oy0, oy1 = int(round((by - y0) * sy)), int(round((ey - y0) * sy))
                if ox1 > ox0 and oy1 > oy0:
                    out[oy0:oy1, ox0:ox1] = cv2.resize(rgb, (ox1 - ox0, oy1 - oy0), interpolation=cv2.INTER_AREA)
        return out

    def cerrar(self):
        if getattr(self, "_tf", None) is not None:
            self._tf.close()
            self._tf = None


def _tiff_en_teselas(ruta):
    """True si el TIFF está organizado en teselas y se puede leer por ventanas con tifffile."""
    try:
        with tifffile.TiffFile(ruta) as tf:
            pag = tf.pages[0]
            return bool(pag.is_tiled and pag.planarconfig == 1 and pag.samplesperpixel >= 3)
    except Exception:
        return False


# ▸ FUNCIÓN: Elige el lector adecuado para el archivo. Es la puerta de entrada.
def abrir(ruta, gsd_cm=None, max_pixeles_opencv=MAX_PIXELES_OPENCV):
    """Abre un ortomosaico con el mejor lector disponible.

    GeoTIFF + rasterio -> lectura por ventanas; GeoTIFF en teselas + tifffile -> también por ventanas. Cualquier otro caso -> LectorOpenCV (con tope).
    Si `gsd_cm` se indica, sustituye al del archivo."""
    if not os.path.isfile(ruta):
        raise ErrorLectura(f"No existe el archivo: {ruta}")
    if ruta.lower().endswith(EXTENSIONES_TIFF) and HAY_RASTERIO:
        lector = LectorRasterio(ruta)
    elif ruta.lower().endswith(EXTENSIONES_TIFF) and HAY_TIFFFILE and _tiff_en_teselas(ruta):
        try:
            lector = LectorTifffile(ruta)
        except ErrorDependencia:
            # sin 'imagecodecs' un TIFF pequeño aún se puede leer entero con OpenCV; uno grande no: se avisa qué instalar
            try:
                lector = LectorOpenCV(ruta, gsd_cm=gsd_cm, max_pixeles=max_pixeles_opencv)
            except ErrorLectura:
                raise ErrorDependencia(
                    "Este ortomosaico es demasiado grande para leerlo sin la librería 'imagecodecs' (descompresión del "
                    "TIFF). Instálela (pip install imagecodecs).", ("imagecodecs",)) from None
    else:
        lector = LectorOpenCV(ruta, gsd_cm=gsd_cm, max_pixeles=max_pixeles_opencv)
    if gsd_cm:
        lector.gsd_cm = float(gsd_cm)
    return lector
