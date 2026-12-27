# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/ejemplo_taray.py
# QUÉ HACE: Datos del modo tutorial con el ortomosaico real del Tramo 3 (Taray): localiza, descomprime y verifica
#           los archivos.
# USA     : nucleo/estructuras.py, nucleo/lectura.py
# LO USAN : logica_tutorial.py, ui/ventana_principal.py, tests/test_tutorial.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
ejemplo_taray.py
================
Datos del MODO TUTORIAL: el ortomosaico real del Tramo 3 (Taray), con su eje de vía y 8 ROI de práctica.

La imagen (148 MB) no se copia a la carpeta de práctica: se usa donde esté. Se busca en este orden:
  1. variable de entorno PAVIMENTO_TARAY (ruta del .tif);
  2. la carpeta `ejemplo_taray/` del programa (o la carpeta del programa);
  3. si allí están las partes `ORTOMOSAICO_TRAMO_3_TARAY_OFICIAL.7z.001…004`, se unen y descomprimen solas.

Las ROI NO son inspección de campo: son una fotointerpretación sobre la propia imagen, solo para practicar.
"""
import glob
import os
import shutil
import sys
import tempfile

from app.nucleo.estructuras import ErrorDependencia, ErrorLectura
from app.nucleo.lectura import abrir

BASE = "ORTOMOSAICO_TRAMO_3_TARAY_OFICIAL"
NOMBRE_IMAGEN = BASE + ".tif"
NOMBRE_ROIS = "rois_taray.csv"
NOMBRE_EJE = "eje_taray.csv"
ANCHO, ALTO = 29106, 66490              # las ROI y el eje están en píxeles de ESTA imagen
VARIABLE = "PAVIMENTO_TARAY"


def raiz():
    return getattr(sys, "_MEIPASS", None) or os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def carpeta_incluida():
    return os.path.join(raiz(), "ejemplo_taray")


def _carpetas():
    c = [carpeta_incluida(), raiz()]
    if getattr(sys, "frozen", False):                     # junto al .exe
        base = os.path.dirname(sys.executable)
        c += [os.path.join(base, "ejemplo_taray"), base]
    return c


# ▸ FUNCIÓN: Busca el .tif o la primera parte comprimida (.7z.001).
def localizar():
    """Ruta del .tif (o de la primera parte .7z.001) o None si no está."""
    v = os.environ.get(VARIABLE)
    if v and os.path.isfile(v):
        return v
    for nombre in (NOMBRE_IMAGEN, BASE + ".7z.001", BASE + ".7z"):
        for c in _carpetas():
            ruta = os.path.join(c, nombre)
            if os.path.isfile(ruta):
                return ruta
    return None


# ▸ FUNCIÓN: Une las partes .7z y extrae el ortomosaico.
def descomprimir(origen, destino):
    """Une las partes .7z.00N (o abre un .7z) y deja el .tif en la carpeta `destino`. Devuelve su ruta."""
    try:
        import py7zr
    except ImportError as e:
        raise ErrorDependencia("Falta la librería 'py7zr' para descomprimir el ortomosaico (pip install py7zr). "
                               "También puede descomprimirlo con 7-Zip.", ("py7zr",)) from e
    if origen.endswith(".001"):
        partes = sorted(glob.glob(glob.escape(origen[:-3]) + "[0-9][0-9][0-9]"))
    else:
        partes = [origen]
    os.makedirs(destino, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=destino) as tmp:
            unido = os.path.join(tmp, "unido.7z")
            with open(unido, "wb") as salida:
                for p in partes:
                    with open(p, "rb") as f:
                        shutil.copyfileobj(f, salida, 1 << 20)
            with py7zr.SevenZipFile(unido) as z:
                z.extract(path=tmp, targets=[NOMBRE_IMAGEN])
            final = os.path.join(destino, NOMBRE_IMAGEN)
            os.replace(os.path.join(tmp, NOMBRE_IMAGEN), final)
    except Exception as e:
        raise ErrorLectura(f"No se pudo descomprimir el ortomosaico ({len(partes)} parte(s)). Compruebe que estén "
                           f"las 4 partes .7z.001 a .7z.004 y que haya espacio en disco. Detalle: {e}") from e
    return final


# ▸ FUNCIÓN: Confirma que la imagen es la que corresponde al eje y las ROI incluidos.
def verificar(ruta):
    """El eje y las ROI solo valen para esta imagen: se comprueba su tamaño."""
    lector = abrir(ruta)
    try:
        if (lector.ancho, lector.alto) != (ANCHO, ALTO):
            raise ErrorLectura(f"La imagen mide {lector.ancho}×{lector.alto} px; el tutorial necesita {NOMBRE_IMAGEN} "
                               f"({ANCHO}×{ALTO} px).")
    finally:
        lector.cerrar()


# ▸ FUNCIÓN: Copia eje y ROI a la carpeta de práctica y devuelve las rutas.
def obtener(destino, origen=None):
    """Copia eje y ROI a `destino` y devuelve las rutas (la imagen se usa donde está o se descomprime)."""
    origen = origen or localizar()
    if origen is None:
        raise ErrorLectura(f"No se encontró {NOMBRE_IMAGEN}. Copie el .tif (o sus 4 partes .7z.001 a .7z.004) a la "
                           f"carpeta:\n{carpeta_incluida()}")
    if not origen.lower().endswith((".tif", ".tiff")):
        # junto a las partes si se puede escribir; si no, en la carpeta de práctica
        junto = os.path.dirname(os.path.abspath(origen))
        ya = os.path.join(junto, NOMBRE_IMAGEN)
        origen = ya if os.path.isfile(ya) else descomprimir(origen, junto if os.access(junto, os.W_OK) else destino)
    verificar(origen)
    os.makedirs(destino, exist_ok=True)
    for n in (NOMBRE_ROIS, NOMBRE_EJE):
        shutil.copyfile(os.path.join(carpeta_incluida(), n), os.path.join(destino, n))
    return {"ortomosaico": os.path.abspath(origen), "rois": os.path.join(destino, NOMBRE_ROIS),
            "eje": os.path.join(destino, NOMBRE_EJE)}
