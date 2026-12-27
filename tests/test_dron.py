# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : tests/test_dron.py
# QUÉ HACE: Pruebas automáticas de las fotos de dron, escala y ROI poligonales. Se ejecutan con pytest.
# USA     : logica_comun.py, logica_deteccion.py, logica_roi.py, logica_tramos.py, nucleo/calzada.py,
#           nucleo/lectura.py, nucleo/metadatos_dron.py, nucleo/parametros.py, nucleo/pipeline.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""Fotos de dron reales (DJI Mavic 3E, ~1.7 cm/px): metadatos, escala, máscara de calzada, ROI poligonal.

`tests/datos/dji_recorte.jpg` es un recorte de 1000x1000 px de una foto real (Cusco, vuelo del 27-nov-2026) con su XMP
original: trae asfalto, marca blanca y amarilla, vehículos, sombras, acera y suelo, que son lo que el programa debía
dejar de confundir con grietas y baches."""
import os

import cv2
import numpy as np
import pytest

from app import logica_roi, logica_tramos
from app.logica_comun import ErrorValidacion
from app.logica_deteccion import Trabajo
from app.nucleo import calzada, metadatos_dron
from app.nucleo.lectura import LectorArray, abrir
from app.nucleo.parametros import Params
from app.nucleo.pipeline import analizar_region

FOTO = os.path.join(os.path.dirname(__file__), "datos", "dji_recorte.jpg")
GSD = 1.65            # medido sobre un auto de ~4.4 m (el metadato dice 0.90: ver metadatos_dron)


@pytest.fixture(scope="module")
def rgb():
    return cv2.cvtColor(cv2.imread(FOTO), cv2.COLOR_BGR2RGB)


# ------------------------------------------------------------------------------------------- metadatos
def test_lee_los_metadatos_dji_del_xmp():
    m = metadatos_dron.leer_metadatos(FOTO)
    assert m.fabricante == "DJI" and m.es_cenital and m.gps_rtk
    assert m.altura_relativa_m == pytest.approx(33.588, abs=0.01) and m.focal_px == pytest.approx(3725, rel=0.01)
    assert m.gsd_estimado_cm == pytest.approx(0.90, abs=0.01)
    assert -14 < m.latitud < -13 and -72 < m.longitud < -71
    assert "ESTIMADA" in metadatos_dron.texto_estimacion(m) and "despegue" in metadatos_dron.texto_estimacion(m)


def test_archivos_sin_datos_de_dron_devuelven_none(tmp_path):
    otro = tmp_path / "otra.jpg"
    cv2.imwrite(str(otro), np.zeros((20, 20, 3), np.uint8))
    assert metadatos_dron.leer_metadatos(str(otro)) is None
    assert metadatos_dron.leer_metadatos(str(tmp_path / "no_existe.jpg")) is None
    assert metadatos_dron.leer_metadatos(str(tmp_path / "mosaico.tif")) is None


def test_gsd_desde_referencia():
    assert metadatos_dron.gsd_desde_referencia(255, 4.4) == pytest.approx(1.7255, abs=1e-3)
    for malo in ((0, 4), (100, 0), (-1, 4)):
        with pytest.raises(ValueError):
            metadatos_dron.gsd_desde_referencia(*malo)


# ------------------------------------------------------------------------------------------- tramo y escala
def test_asignar_foto_de_dron_estima_el_gsd_y_avisa(bd):
    logica_tramos.crear_tramo({"codigo": "D1"})
    t = logica_tramos.asignar_ortomosaico("D1", FOTO)
    assert t["gsd_cm"] == pytest.approx(0.90, abs=0.01) and (t["ancho_px"], t["alto_px"]) == (1000, 1000)
    assert any("ESTIMADA" in a for a in t["advertencias"])
    info = logica_tramos.informacion_foto(FOTO)
    assert info["gsd_estimado_cm"] == pytest.approx(0.90, abs=0.01) and info["texto"]
    assert logica_tramos.informacion_foto(FOTO + ".png") is None


def test_el_gsd_indicado_por_el_usuario_manda_sobre_el_estimado(bd):
    logica_tramos.crear_tramo({"codigo": "D1"})
    t = logica_tramos.asignar_ortomosaico("D1", FOTO, gsd_cm=GSD)
    assert t["gsd_cm"] == GSD and not any("ESTIMADA" in a for a in t["advertencias"])


def test_calibrar_escala_con_una_distancia_conocida(bd):
    logica_tramos.crear_tramo({"codigo": "D1"})
    logica_tramos.asignar_ortomosaico("D1", FOTO)
    r = logica_tramos.calibrar_escala("D1", 255, 4.4)
    assert r["gsd_cm"] == pytest.approx(1.7255, abs=1e-3) and r["gsd_anterior_cm"] == pytest.approx(0.90, abs=0.01)
    assert r["advertencias"] == []                      # aún no hay análisis hechos con la escala anterior
    with pytest.raises(ErrorValidacion):
        logica_tramos.calibrar_escala("D1", 255, 0)
    with pytest.raises(ErrorValidacion):
        logica_tramos.fijar_gsd("D1", 500)


def test_cambiar_la_escala_avisa_si_ya_habia_analisis(tramo):
    from app.logica_deteccion import analizar
    analizar(tramo, region=(0, 0, 700, 700))
    r = logica_tramos.fijar_gsd(tramo, 0.6)
    assert any("1 análisis" in a for a in r["advertencias"])


# ------------------------------------------------------------------------------------------- máscara de calzada
def _ref(rgb, p):
    a = calzada.AcumuladorReferencia(p)
    a.agregar(rgb)
    return a.referencia()


def test_la_mascara_deja_el_asfalto_y_quita_marcas_vehiculos_suelo_y_sombras(rgb):
    p = Params(gsd_cm=GSD)
    ref = _ref(rgb, p)
    assert 100 < ref < 190
    v = calzada.mascara_calzada(rgb, p, ref)
    asfalto = [(600, 600), (560, 400), (520, 800), (650, 300)]
    assert all(v[y, x] for x, y in asfalto)
    excluidos = {"techo blanco del auto": (480, 230), "raya blanca": (352, 640), "raya amarilla": (230, 760),
                 "suelo": (100, 700), "acera/adoquín": (900, 600), "sombra de auto": (415, 280)}
    for nombre, (x, y) in excluidos.items():
        assert not v[y, x], nombre


def test_sin_referencia_solo_actua_el_croma_y_la_mascara_es_estable_ante_la_tesela(rgb):
    p = Params(gsd_cm=GSD)
    sin_ref = calzada.mascara_calzada(rgb, p, None)
    con_ref = calzada.mascara_calzada(rgb, p, _ref(rgb, p))
    assert sin_ref.mean() > con_ref.mean() and not sin_ref[760, 230]


def test_la_mascara_no_borra_una_grieta_oscura_y_delgada():
    p = Params(gsd_cm=0.5)
    img = np.full((300, 300, 3), 120, np.uint8)
    cv2.line(img, (20, 150), (280, 150), (40, 40, 40), 3)           # grieta de 1.5 cm, mucho más oscura
    v = calzada.mascara_calzada(img, p, 120 * 255 / 255.0 * 0 + float(cv2.cvtColor(img[:1, :1], cv2.COLOR_RGB2LAB)[0, 0, 0]))
    assert v[150, 150] and v[149, 100]


def test_mascara_poligono_por_ventanas():
    m = calzada.MascaraPoligono([(10, 10), (60, 10), (60, 40), (10, 40)])
    a, nd = m.leer(0, 0, 100, 50)
    assert nd is None and a.shape == (50, 100, 1) and a[25, 30, 0] == 255 and a[5, 5, 0] == 0 and a[25, 80, 0] == 0
    b, _ = m.leer(50, 20, 90, 45)                       # la ventana desplazada ve el mismo polígono
    assert b[10, 5, 0] == 255 and b[10, 20, 0] == 0
    with pytest.raises(ValueError):
        calzada.MascaraPoligono([(0, 0), (1, 1)])


# ------------------------------------------------------------------------------------------- pipeline sobre la foto real
def test_la_mascara_reduce_los_falsos_positivos_de_la_foto_real(rgb):
    lec = LectorArray(rgb, gsd_cm=GSD)
    con = analizar_region(lec, (0, 0, 1000, 1000), Params(gsd_cm=GSD), tesela_px=600)
    sin = analizar_region(lec, (0, 0, 1000, 1000), Params(gsd_cm=GSD, calzada_auto=0), tesela_px=600)
    assert len(con.detecciones) < 0.5 * len(sin.detecciones)
    assert con.calidad.calzada_util_pct < sin.calidad.calzada_util_pct
    # nada se detecta sobre el techo del auto blanco ni sobre la raya amarilla de la izquierda y el suelo
    for d in con.detecciones:
        cx, cy = d.x + d.w / 2, d.y + d.h / 2
        assert not (440 < cx < 530 and 170 < cy < 290)
        assert not (cx < 250 and cy > 420)       # la cuneta de concreto gris entre la raya amarilla y el asfalto sí pasa (límite conocido)


def test_resultado_independiente_del_tamano_de_tesela(rgb):
    lec = LectorArray(rgb, gsd_cm=GSD)
    a = analizar_region(lec, (0, 0, 1000, 1000), Params(gsd_cm=GSD), tesela_px=1000)
    b = analizar_region(lec, (0, 0, 1000, 1000), Params(gsd_cm=GSD), tesela_px=600)
    assert abs(len(a.detecciones) - len(b.detecciones)) <= max(3, 0.15 * len(a.detecciones))


def test_params_v2_se_analizan_sin_mascara(rgb):
    lec = LectorArray(rgb, gsd_cm=GSD)
    v2 = Params.desde_dict({**{k: v for k, v in Params(gsd_cm=GSD).a_dict().items()
                               if not k.startswith("calzada_") and k not in ("grieta_long_min_px", "grieta_recta_larga_m",
                                                                              "grieta_rectitud_min")}, "version": 2})
    r2 = analizar_region(lec, (0, 0, 1000, 1000), v2, tesela_px=600)
    r0 = analizar_region(lec, (0, 0, 1000, 1000), Params(gsd_cm=GSD, calzada_auto=0, version=2), tesela_px=600)
    assert len(r2.detecciones) == len(r0.detecciones)


def test_un_trazo_largo_y_recto_se_descarta_como_cable_pero_una_grieta_corta_no():
    img = np.full((1200, 1200, 3), 120, np.uint8)
    cv2.line(img, (10, 100), (1190, 100), (60, 60, 60), 3)                         # 'cable' de 1180 px recto
    cv2.line(img, (100, 400), (100, 560), (60, 60, 60), 3)                         # grieta transversal de 160 px
    lec = LectorArray(img, gsd_cm=1.65)
    r = analizar_region(lec, (0, 0, 1200, 1200), Params(gsd_cm=1.65, calzada_auto=0), tesela_px=1200)
    ys = [d.y for d in r.detecciones]
    assert any(380 < y < 420 for y in ys) and not any(y < 150 for y in ys)
    r2 = analizar_region(lec, (0, 0, 1200, 1200), Params(gsd_cm=1.65, calzada_auto=0, grieta_recta_larga_m=0.0), tesela_px=1200)
    assert any(d.y < 150 for d in r2.detecciones)


# ------------------------------------------------------------------------------------------- ROI poligonal
def test_roi_poligonal_se_guarda_calcula_su_area_y_limita_el_analisis(bd):
    logica_tramos.crear_tramo({"codigo": "D1"})
    logica_tramos.asignar_ortomosaico("D1", FOTO, gsd_cm=GSD)
    poli = [[300, 0], [700, 0], [560, 1000], [330, 1000]]
    r = logica_roi.crear_roi("D1", {"codigo": "R1", "x0": 300, "y0": 0, "x1": 700, "y1": 1000, "rol": "sin_asignar", "tipo_campo": "longitudinal",
                                    "poligono_px": poli})
    assert r["poligono_px"] == poli
    area = logica_roi.area_m2(r, GSD)
    assert area == pytest.approx(0.5 * ((700 - 300) + (560 - 330)) * 1000 * (GSD / 100) ** 2, rel=1e-6)
    assert area < (400 * 1000) * (GSD / 100) ** 2
    from app.logica_deteccion import ejecutar_trabajo, preparar_analisis
    t = preparar_analisis("D1", roi_id=r["id"], metodo="actual")
    assert t.poligono_px == [list(map(float, v)) for v in poli]
    res = ejecutar_trabajo(t)
    for d in res.analisis.detecciones:                          # todo detectado cae dentro del polígono
        cx = d.x + d.w / 2
        izq, der = 300 + (330 - 300) * d.y / 1000, 700 + (560 - 700) * d.y / 1000
        assert izq - 40 <= cx <= der + 40
