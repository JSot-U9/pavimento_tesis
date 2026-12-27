# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : tests/test_ui_dron.py
# QUÉ HACE: Pruebas automáticas de las herramientas de ROI poligonal y medición. Se ejecutan con pytest.
# USA     : logica_roi.py, logica_tramos.py, tests/humo_ui.py, tests/test_ui_humo.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""Interfaz: herramientas «ROI poligonal» y «Medir» del visor (Tk real; se omite sin pantalla)."""
import pytest

tk = pytest.importorskip("tkinter")

from app import logica_roi as lr, logica_tramos as lt                      # noqa: E402
from tests import humo_ui as h                                             # noqa: E402
from tests.test_ui_humo import v                                           # noqa: E402,F401


def _visor_listo(v):
    v.nb.select(v.v_analisis)
    a = v.v_analisis
    h.esperar(v, lambda: a.visor._mini is not None, 20)
    return a


def test_roi_poligonal_dibujada_en_el_visor_queda_en_el_formulario_y_se_guarda(v):
    a = _visor_listo(v)
    a.visor.fijar_modo("roi_poli")
    for x, y in ((100, 100), (400, 120), (420, 300), (120, 320)):
        h.pulsar(a.visor.lienzo, x, y)
    a.visor.lienzo.focus_force()
    v.update()
    a.visor.lienzo.event_generate("<Return>")
    v.update()
    assert a.panel_roi._poligono and len(a.panel_roi._poligono) == 4 and a.visor.modo == "mover"
    a.panel_roi.form.poner("codigo", "RPOLI")
    a.panel_roi.form.poner("tipo_campo", "longitudinal")
    a.panel_roi.guardar()
    r = next(x for x in lr.listar_rois("T1") if x["codigo"] == "RPOLI")
    assert len(r["poligono_px"]) == 4 and r["x1"] > r["x0"]


def test_herramienta_medir_mide_y_ofrece_fijar_la_escala(v, monkeypatch):
    from tkinter import messagebox, simpledialog
    a = _visor_listo(v)
    pregunto = []
    monkeypatch.setattr(simpledialog, "askstring", lambda t, m, **k: pregunto.append(m) or "6.0")
    monkeypatch.setattr(messagebox, "showinfo", lambda *a_, **k: None)
    gsd0 = lt.obtener_tramo("T1")["gsd_cm"]
    a.visor.fijar_modo("medir")
    h.pulsar(a.visor.lienzo, 100, 200)
    assert a.visor.distancia_medida() is None
    h.pulsar(a.visor.lienzo, 300, 200)
    px = a.visor.distancia_medida()
    assert px and px > 50 and pregunto and "px" in pregunto[0]
    assert lt.obtener_tramo("T1")["gsd_cm"] == pytest.approx(100.0 * 6.0 / px, rel=1e-3) != gsd0


def test_medir_y_cancelar_el_dialogo_no_cambia_la_escala(v, monkeypatch):
    from tkinter import simpledialog
    a = _visor_listo(v)
    monkeypatch.setattr(simpledialog, "askstring", lambda *a_, **k: None)
    gsd0 = lt.obtener_tramo("T1")["gsd_cm"]
    a.visor.fijar_modo("medir")
    h.pulsar(a.visor.lienzo, 100, 200)
    h.pulsar(a.visor.lienzo, 300, 260)
    assert lt.obtener_tramo("T1")["gsd_cm"] == gsd0
