# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : tests/test_tiff.py
# QUÉ HACE: Pruebas automáticas de la lectura de GeoTIFF. Se ejecutan con pytest.
# USA     : logica_comun.py, logica_tramos.py, nucleo/eje_automatico.py, nucleo/eje_via.py, nucleo/estructuras.py,
#           nucleo/lectura.py, nucleo/parametros.py, nucleo/pipeline.py
# LO USAN : tests/test_automatico.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""GeoTIFF de corredor de vía (RGBA, teselas, LZW/zlib): lector sin rasterio, eje automático, borde sin datos."""
import numpy as np
import pytest

from app import logica_tramos
from app.logica_comun import ErrorValidacion
from app.nucleo import lectura
from app.nucleo.estructuras import ErrorLectura
from app.nucleo.eje_automatico import eje_automatico, eje_desde_mascara
from app.nucleo.eje_via import EjeVia
from app.nucleo.parametros import Params
from app.nucleo.pipeline import analizar_region

tifffile = pytest.importorskip("tifffile")
cv2 = pytest.importorskip("cv2")
GSD = 0.015                                  # m/px (1.5 cm/px, como el ortomosaico real)


def _corredor(ancho=1500, alto=900, mitad=70):
    """Franja de asfalto gris con una curva suave; el resto es 'sin datos' (alfa = 0)."""
    x = np.arange(ancho)
    cy = 600 - 300 * np.sin(np.pi * x / ancho) ** 1.5
    yy = np.arange(alto)[:, None]
    dentro = np.abs(yy - cy[None, :]) <= mitad
    rng = np.random.default_rng(3)
    rgb = np.clip(120 + rng.normal(0, 4, (alto, ancho, 1)), 0, 255).astype(np.uint8).repeat(3, axis=2)
    rgba = np.dstack([rgb, np.where(dentro, 255, 0).astype(np.uint8)])
    rgba[~dentro, :3] = 255                                     # como el mosaico real: blanco sin datos
    return rgba


def _escribir(ruta, rgba, compresion="zlib", epsg=32719, escala=GSD, origen=(182118.17, 8507135.45)):
    tags = [(33550, "d", 3, (escala, escala, 0.0), True), (33922, "d", 6, (0, 0, 0, origen[0], origen[1], 0), True),
            (34735, "H", 16, (1, 1, 0, 3, 1024, 0, 1, 1, 1025, 0, 1, 1, 3072, 0, 1, epsg), True)]
    tifffile.imwrite(str(ruta), rgba, tile=(256, 256), compression=compresion, photometric="rgb",
                     extrasamples=["unassalpha"], extratags=tags)
    return str(ruta)


@pytest.fixture(scope="module")
def tif(tmp_path_factory):
    rgba = _corredor()
    return _escribir(tmp_path_factory.mktemp("t") / "corredor.tif", rgba), rgba


def test_lector_tifffile_lee_ventanas_alfa_y_georreferencia(tif):
    ruta, rgba = tif
    L = lectura.LectorTifffile(ruta)
    assert (L.ancho, L.alto) == (1500, 900) and L.epsg == 32719 and L.gsd_cm == pytest.approx(1.5)
    assert L.transformacion.c == pytest.approx(182118.17) and L.transformacion.f == pytest.approx(8507135.45)
    assert L.transformacion.e == pytest.approx(-GSD)
    for ventana in ((0, 0, 300, 200), (250, 300, 800, 700), (1300, 500, 1500, 900), (255, 255, 258, 258)):
        x0, y0, x1, y1 = ventana
        rgb, nd = L.leer(*ventana)
        assert np.array_equal(rgb, rgba[y0:y1, x0:x1, :3])
        esperado = rgba[y0:y1, x0:x1, 3] == 0
        assert (nd is None and not esperado.any()) or np.array_equal(nd, esperado)
    L.cerrar()


def test_abrir_usa_tifffile_sin_rasterio(tif, monkeypatch):
    ruta, _ = tif
    monkeypatch.setattr(lectura, "HAY_RASTERIO", False)
    L = lectura.abrir(ruta)
    assert isinstance(L, lectura.LectorTifffile)
    L.cerrar()


def test_tifffile_y_rasterio_dan_lo_mismo(tif):
    pytest.importorskip("rasterio")
    ruta, _ = tif
    a, b = lectura.LectorRasterio(ruta), lectura.LectorTifffile(ruta)
    for w in ((0, 0, 500, 400), (300, 200, 1100, 800)):
        (r1, n1), (r2, n2) = a.leer(*w), b.leer(*w)
        assert np.array_equal(r1, r2) and np.array_equal(np.zeros_like(r1[..., 0], bool) if n1 is None else n1,
                                                         np.zeros_like(r2[..., 0], bool) if n2 is None else n2)
    assert a.epsg == b.epsg and a.gsd_cm == pytest.approx(b.gsd_cm)


def test_lzw_si_hay_imagecodecs(tmp_path):
    pytest.importorskip("imagecodecs")
    rgba = _corredor(600, 400, 40)
    ruta = _escribir(tmp_path / "lzw.tif", rgba, compresion="lzw")
    L = lectura.LectorTifffile(ruta)
    assert np.array_equal(L.leer(100, 50, 400, 300)[0], rgba[50:300, 100:400, :3])


def test_tiff_en_tiras_no_lo_toma_el_lector_por_teselas(tmp_path, monkeypatch):
    monkeypatch.setattr(lectura, "HAY_RASTERIO", False)
    ruta = str(tmp_path / "tiras.tif")
    tifffile.imwrite(ruta, np.zeros((64, 64, 3), np.uint8), photometric="rgb")
    with pytest.raises(ErrorLectura):
        lectura.LectorTifffile(ruta)
    assert lectura.abrir(ruta).__class__.__name__ == "LectorOpenCV"


# ---------------------------------------------------------------------------------- eje automático
def test_eje_automatico_sigue_la_linea_media_del_corredor(tif):
    ruta, _ = tif
    L = lectura.LectorTifffile(ruta)
    v = eje_automatico(L)
    xs = np.array([p[0] for p in v])
    assert xs[0] < 25 and xs[-1] > 1475 and np.all(np.diff(xs) > 0)          # de izquierda a derecha, de borde a borde
    for x, y in v:
        esperado = 600 - 300 * np.sin(np.pi * min(max(x, 0), 1499) / 1500) ** 1.5
        assert abs(y - esperado) < 8, (x, y, esperado)                        # dentro de ~12 cm de la línea media
    e = EjeVia(v, GSD)
    assert 1500 * GSD < e._acum[-1] * GSD < 1700 * GSD * 1.2


def test_eje_automatico_rechaza_un_mosaico_rectangular():
    with pytest.raises(ErrorLectura):
        eje_desde_mascara(np.ones((200, 300), bool))


def test_eje_automatico_en_un_tramo_y_origen(bd, tif):
    ruta, _ = tif
    logica_tramos.crear_tramo({"codigo": "C1"})
    logica_tramos.asignar_ortomosaico("C1", ruta)
    r = logica_tramos.eje_automatico("C1")
    assert r["origen"] == "automatico" and len(r["vertices_px"]) >= 3 and any("Compruébelo" in a for a in r["advertencias"])
    assert logica_tramos.obtener_eje("C1")["id"] == r["id"]
    logica_tramos.crear_tramo({"codigo": "C2"})
    with pytest.raises(ErrorValidacion):
        logica_tramos.eje_automatico("C2")                                    # sin ortomosaico


# ---------------------------------------------------------------------------------- borde sin datos
def test_la_franja_clara_del_borde_no_se_detecta_como_bache(tmp_path):
    rgba = _corredor(900, 500, 60)
    rgb = rgba[..., :3].astype(np.int16)
    alfa = rgba[..., 3] > 0
    borde = alfa & (cv2.erode(alfa.astype(np.uint8), np.ones((15, 15), np.uint8)) == 0)       # ~7 px de franja clara
    rgb[borde] = 235
    rgba[..., :3] = rgb.astype(np.uint8)
    ruta = _escribir(tmp_path / "borde.tif", rgba)
    L = lectura.LectorTifffile(ruta)
    p0 = Params(gsd_cm=1.5, borde_nodata_m=0.0, calzada_auto=0)
    p1 = Params(gsd_cm=1.5, calzada_auto=0)
    sin = analizar_region(L, (0, 0, 900, 500), p0, tesela_px=512)
    con = analizar_region(L, (0, 0, 900, 500), p1, tesela_px=512)
    assert len(sin.detecciones) > len(con.detecciones) == 0
    L.cerrar()


def test_miniatura_por_bloques_se_parece_a_reducir_la_imagen_entera(tif):
    ruta, rgba = tif
    L = lectura.LectorTifffile(ruta)
    peq = L.leer_reducido((0, 0, 1500, 900), (375, 225), bloque=512)
    ref = cv2.resize(rgba[..., :3], (375, 225), interpolation=cv2.INTER_AREA)
    assert peq.shape == ref.shape and np.abs(peq.astype(int) - ref.astype(int)).mean() < 3
    sub = L.leer_reducido((300, 200, 900, 600), (150, 100), bloque=256)
    assert sub.shape == (100, 150, 3)
