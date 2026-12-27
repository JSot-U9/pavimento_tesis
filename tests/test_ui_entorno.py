# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : tests/test_ui_entorno.py
# QUÉ HACE: Pruebas automáticas de la interfaz ante librerías faltantes. Se ejecutan con pytest.
# USA     : entorno.py, entorno_gui.py, ui/dependencias.py, ui/presentadores/base.py, tests/test_ui_humo.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""Interfaz ante librerías faltantes: ofrecer instalar, reiniciar, diálogo de estado (Tk real; se omite sin pantalla)."""
import pytest

tk = pytest.importorskip("tkinter")

from app import entorno, entorno_gui                                       # noqa: E402
from app.ui import dependencias                                             # noqa: E402
from app.ui.presentadores.base import Resultado                             # noqa: E402
from tests.test_ui_humo import v                                            # noqa: E402,F401


def _falla(modulos=("imagecodecs",)):
    return Resultado(False, errores={"": "Falta la librería 'imagecodecs'."}, mensaje="Falta", modulos_faltantes=modulos)


def test_un_resultado_sin_libreria_faltante_no_se_gestiona(v):
    assert dependencias.gestionar(v, Resultado(True)) is False
    assert dependencias.gestionar(v, Resultado(False, errores={"": "otro"})) is False


def test_si_el_usuario_cancela_no_se_instala_ni_se_reinicia(v, monkeypatch):
    visto = {}
    monkeypatch.setattr(entorno_gui, "ofrecer_instalar", lambda p, deps, razon: visto.update(deps=deps, razon=razon) or "cancelado")
    monkeypatch.setattr(dependencias.entorno, "reiniciar", lambda *a: visto.setdefault("reinicio", True))
    assert dependencias.gestionar(v, _falla()) is True
    assert [d.modulo for d in visto["deps"]] == ["imagecodecs"] and "instalarla ahora" in visto["razon"]
    assert "reinicio" not in visto


def test_tras_instalar_y_aceptar_reinicia_el_programa(v, monkeypatch):
    llamadas = []
    monkeypatch.setattr(entorno_gui, "ofrecer_instalar", lambda *a: "instalado")
    monkeypatch.setattr(entorno_gui, "preguntar_reinicio", lambda p: True)
    monkeypatch.setattr(dependencias, "reiniciar", lambda p: llamadas.append(p))
    assert dependencias.gestionar(v, _falla()) is True and llamadas == [v]


def test_si_pip_falla_se_muestra_el_comando_manual(v, monkeypatch):
    msgs = []
    monkeypatch.setattr(entorno_gui, "ofrecer_instalar", lambda *a: "fallo")
    monkeypatch.setattr(dependencias.messagebox, "showerror", lambda t, m, **k: msgs.append(m))
    assert dependencias.gestionar(v, _falla()) is True
    assert "pip install imagecodecs" in msgs[0]


def test_el_menu_ayuda_tiene_comprobar_instalacion(v):
    menu = v._menu_ayuda
    etiquetas = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1) if menu.type(i) == "command"]
    assert "Comprobar instalación…" in etiquetas


def test_el_dialogo_de_estado_lista_todas_las_dependencias(v, monkeypatch):
    monkeypatch.setattr(entorno_gui.tk.Toplevel, "transient", lambda self, *a: None, raising=False)
    entorno_gui.mostrar_estado(v)
    v.update()
    top = [w for w in v.winfo_children() if isinstance(w, tk.Toplevel)][-1]
    tabla = next(w for w in top.winfo_children() if w.winfo_class() == "Treeview")
    assert len(tabla.get_children()) == len(entorno.DEPENDENCIAS)
    top.destroy()


@pytest.mark.parametrize("exito,esperado", [(True, "instalado"), (False, "fallo")])
def test_el_dialogo_de_instalacion_corre_pip_en_segundo_plano(v, monkeypatch, exito, esperado):
    import time
    monkeypatch.setattr(entorno, "instalar", lambda paquetes, salida=print: (salida("Descargando…"), (exito, "texto de error"))[1])
    dep = entorno.dependencia_de_modulo("imagecodecs")
    dlg = entorno_gui._DialogoInstalacion(v, "t", "explicación", [dep])
    dlg._instalar()
    fin = time.time() + 10
    while dlg.resultado == "cancelado" and time.time() < fin:
        v.update()
        time.sleep(0.05)
    assert dlg.resultado == esperado
    assert "Descargando" in dlg.texto.get("1.0", "end")
    dlg.win.destroy()
