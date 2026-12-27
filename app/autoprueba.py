# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/autoprueba.py
# QUÉ HACE: Prueba rápida de que las librerías instaladas funcionan de verdad (no solo que se pueden importar).
# USA     : nucleo/lectura.py
# LO USAN : entorno.py, tests/test_entorno.py
# NOTA    : La usa la comprobación de instalación (entorno.py).
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
autoprueba.py
=============
Prueba rápida de que las librerías instaladas FUNCIONAN de verdad (no solo que existen): lee un TIFF con compresión LZW
en teselas, codifica/decodifica un JPG, crea un PDF y un Excel en memoria y abre una base de datos SQLite.
Se ejecuta con `python main.py --comprobar`; en el .exe de Windows la ejecuta la integración continua para detectar
módulos o DLL que PyInstaller no empaquetó. Devuelve la lista de fallos (vacía = todo bien).
"""
import io
import os
import tempfile
from typing import List


# ▸ FUNCIÓN: Ejercita cada librería con una operación pequeña y devuelve el resultado.
def ejecutar() -> List[str]:
    fallos: List[str] = []

    def probar(nombre, fn):
        try:
            fn()
        except Exception as e:                                       # noqa: BLE001 - cada prueba es independiente
            fallos.append(f"{nombre}: {type(e).__name__}: {e}")

    def tiff_lzw():
        import warnings
        warnings.simplefilter("ignore")
        import numpy as np
        import tifffile
        from app.nucleo import lectura
        a = (np.arange(512 * 512 * 3) % 251).astype(np.uint8).reshape(512, 512, 3)
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "prueba.tif")
            tifffile.imwrite(ruta, a, tile=(256, 256), compression="lzw", photometric="rgb")
            lector = lectura.LectorTifffile(ruta)                 # sin rasterio: justo la ruta que necesita imagecodecs
            try:
                ven = lector.leer(0, 0, 256, 256)[0]
                assert ven.shape[:2] == (256, 256) and int(ven[10, 10, 0]) == int(a[10, 10, 0]), "píxeles distintos"
            finally:
                lector.cerrar()

    def jpg():
        import cv2
        import numpy as np
        ok, buf = cv2.imencode(".jpg", np.full((64, 64, 3), 120, np.uint8))
        assert ok and cv2.imdecode(buf, cv2.IMREAD_COLOR).shape == (64, 64, 3)

    def pdf():
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        b = io.BytesIO()
        c = canvas.Canvas(b, pagesize=A4)
        c.drawString(72, 700, "prueba")
        c.save()
        assert b.getvalue().startswith(b"%PDF")

    def excel():
        from openpyxl import Workbook
        b = io.BytesIO()
        Workbook().save(b)
        assert len(b.getvalue()) > 100

    def bd():
        from sqlalchemy import create_engine, text
        with create_engine("sqlite://").connect() as c:
            assert c.execute(text("select 1")).scalar() == 1

    def graficos():
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.figure import Figure
        Figure().add_subplot(111).plot([1, 2, 3])

    def ciencia():
        import numpy as np
        from scipy import ndimage
        from skimage.morphology import skeletonize
        m = np.zeros((20, 20), bool)
        m[10, 3:17] = True
        assert skeletonize(ndimage.binary_dilation(m)).any()

    for nombre, fn in (("TIFF con compresión LZW (tifffile + imagecodecs)", tiff_lzw), ("JPG (OpenCV)", jpg),
                       ("PDF (reportlab)", pdf), ("Excel (openpyxl)", excel), ("Base de datos (SQLAlchemy)", bd),
                       ("Gráficos (matplotlib)", graficos), ("Morfología (scipy, scikit-image)", ciencia)):
        probar(nombre, fn)
    return fallos
