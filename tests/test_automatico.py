# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : tests/test_automatico.py
# QUÉ HACE: Pruebas automáticas del flujo desde un solo archivo. Se ejecutan con pytest.
# USA     : logica_automatico.py, logica_comun.py, logica_roi.py, logica_tramos.py, ui/presentadores/base.py,
#           ui/presentadores/p_tramos.py, tests/test_tiff.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""Flujo de UN SOLO archivo (.jpg o .tif): tramo + eje + secciones sin CSV, y rechazo de otros formatos."""
import cv2
import numpy as np
import pytest

from app import logica_automatico as la, logica_roi, logica_tramos
from app.logica_comun import ErrorValidacion
from app.ui.presentadores.p_tramos import PresentadorTramos
from app.ui.presentadores.base import Contexto

tifffile = pytest.importorskip("tifffile")
from tests.test_tiff import GSD, _corredor, _escribir  # noqa: E402


def test_rechaza_formatos_que_no_son_jpg_ni_tif(bd, tmp_path):
    p = tmp_path / "a.png"
    cv2.imwrite(str(p), np.zeros((50, 50, 3), np.uint8))
    with pytest.raises(ErrorValidacion):
        la.preparar_desde_imagen(str(p))
    with pytest.raises(ErrorValidacion):
        la.preparar_desde_imagen(str(tmp_path / "no_existe.tif"))
    assert logica_tramos.listar_tramos() == []


def test_tif_corredor_genera_eje_y_secciones_poligonales(bd, tmp_path):
    f = _escribir(tmp_path / "via.tif", _corredor(), compresion="zlib")
    r = la.preparar_desde_imagen(f, seccion_m=5.0)
    assert r["con_eje"] and r["n_rois"] >= 3
    rois = logica_roi.listar_rois(r["tramo"]["codigo"])
    assert len(rois) == r["n_rois"]
    assert all(x["origen"] == "automatico" and x["rol"] == "sin_asignar" and x["poligono_px"] for x in rois)
    assert r["tramo"]["gsd_cm"] == pytest.approx(GSD * 100, rel=0.02)


def test_jpg_rectangular_usa_cuadricula_y_la_escala_indicada(bd, tmp_path):
    img = (np.random.default_rng(1).normal(120, 4, (600, 900, 3))).clip(0, 255).astype(np.uint8)
    p = tmp_path / "foto.jpg"
    cv2.imwrite(str(p), img)
    r = la.preparar_desde_imagen(str(p), gsd_cm=2.0, seccion_m=4.0)
    assert not r["con_eje"] and r["n_rois"] >= 4
    assert r["tramo"]["gsd_cm"] == pytest.approx(2.0)


def test_si_falla_no_quedan_tramos_a_medias(bd, tmp_path):
    p = tmp_path / "rota.jpg"
    p.write_bytes(b"no es una imagen")
    with pytest.raises(Exception):
        la.preparar_desde_imagen(str(p), gsd_cm=2.0)
    assert logica_tramos.listar_tramos() == []


def test_presentador_analizar_imagen_activa_el_tramo(bd, tmp_path):
    p = tmp_path / "foto.jpg"
    cv2.imwrite(str(p), np.full((400, 600, 3), 120, np.uint8))
    ctx = Contexto()
    r = PresentadorTramos(ctx).analizar_imagen(str(p), "2", "4")
    assert r.ok and ctx.tramo_id == r.datos["tramo"]["id"]
    mal = PresentadorTramos(ctx).analizar_imagen(str(p), "abc", "4")
    assert not mal.ok
