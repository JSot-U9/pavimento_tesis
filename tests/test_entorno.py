# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : tests/test_entorno.py
# QUÉ HACE: Pruebas automáticas de la comprobación e instalación de librerías. Se ejecutan con pytest.
# USA     : autoprueba.py, entorno.py, nucleo/estructuras.py, nucleo/lectura.py, ui/presentadores/base.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""Librerías faltantes: detección, instalación, mensajes y degradación elegante (sin pantalla salvo donde se indica)."""
import os
import re
import subprocess
import sys

import numpy as np
import pytest

from app import entorno
from app.nucleo import lectura
from app.nucleo.estructuras import ErrorDependencia, ErrorLectura
from app.ui.presentadores.base import proteger

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _nombres(ruta):
    out = set()
    for linea in open(ruta, encoding="utf-8"):
        linea = linea.split("#")[0].strip()
        if linea and not linea.startswith("-"):
            out.add(re.split(r"[<>=!~ ]", linea)[0].lower())
    return out


def test_requirements_coincide_con_las_dependencias_obligatorias():
    esperadas = {re.split(r"[<>=!~ ]", d.paquete)[0].lower() for d in entorno.DEPENDENCIAS if d.obligatoria}
    assert _nombres(os.path.join(RAIZ, "requirements.txt")) == esperadas


def test_requirements_dev_incluye_los_de_ejecucion_y_las_pruebas():
    texto = open(os.path.join(RAIZ, "requirements-dev.txt"), encoding="utf-8").read()
    assert "-r requirements.txt" in texto and "pytest" in _nombres(os.path.join(RAIZ, "requirements-dev.txt"))


def test_todo_import_de_terceros_en_app_esta_declarado():
    """Si alguien importa una librería nueva en app/ sin declararla en entorno.DEPENDENCIAS, este test falla."""
    import ast
    import glob
    declaradas = {d.modulo for d in entorno.DEPENDENCIAS} | set(sys.stdlib_module_names) | {"app", "tests", "main"}
    usados = set()
    for f in glob.glob(os.path.join(RAIZ, "app", "**", "*.py"), recursive=True):
        for n in ast.walk(ast.parse(open(f, encoding="utf-8").read())):
            if isinstance(n, ast.Import):
                usados |= {a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                usados.add(n.module.split(".")[0])
    # pyproj/geopandas/pyogrio/PIL opcionales con try/except: se admiten solo si están protegidos (ver abajo)
    assert not (usados - declaradas), f"imports sin declarar en app/entorno.py: {sorted(usados - declaradas)}"


def test_estado_detecta_faltante_y_version_antigua(monkeypatch):
    real = importlib_find = __import__("importlib.util").util.find_spec

    def falso(nombre, *a, **k):
        return None if nombre == "imagecodecs" else real(nombre, *a, **k)
    monkeypatch.setattr(entorno.importlib.util, "find_spec", falso)
    f = entorno.faltantes()
    assert [d.modulo for d in f] == ["imagecodecs"]
    assert entorno.paquetes_pip(f) == ["imagecodecs"]
    monkeypatch.undo()
    monkeypatch.setattr(entorno, "_version", lambda dep: "1.4.0" if dep.modulo == "sqlalchemy" else "9.9")
    assert [d.modulo for d in entorno.faltantes()] == ["sqlalchemy"]


def test_modulo_roto_cuenta_como_faltante_con_importar(monkeypatch):
    real = entorno.importlib.import_module

    def roto(nombre, *a, **k):
        if nombre == "tifffile":
            raise OSError("DLL load failed")
        return real(nombre, *a, **k)
    monkeypatch.setattr(entorno.importlib, "import_module", roto)
    assert "tifffile" in [d.modulo for d in entorno.faltantes(importar=True)]
    assert "tifffile" not in [d.modulo for d in entorno.faltantes(importar=False)]


def test_comando_manual_cita_las_versiones():
    c = entorno.comando_manual(["imagecodecs", "SQLAlchemy>=2.0"])
    assert "-m pip install imagecodecs" in c and '"SQLAlchemy>=2.0"' in c


def test_instalar_llama_a_pip_con_el_mismo_python(monkeypatch):
    vistos = []

    def falso(cmd, salida):
        vistos.append(cmd)
        salida("Successfully installed imagecodecs")
        return 0, "Successfully installed imagecodecs"
    monkeypatch.setattr(entorno, "_ejecutar", falso)
    monkeypatch.setattr(entorno, "_pip_disponible", lambda: True)
    lineas = []
    ok, _ = entorno.instalar(["imagecodecs"], salida=lineas.append)
    assert ok and vistos[0][:4] == [sys.executable, "-m", "pip", "install"] and vistos[0][-1] == "imagecodecs"
    assert any("Successfully" in x for x in lineas)


@pytest.mark.parametrize("salida,fragmento", [
    ("error: externally-managed-environment", "instalar.sh"),
    ("ERROR: No matching distribution found for imagecodecs", "Python 3.12"),
    ("Failed to establish a new connection: getaddrinfo failed", "conexión a internet"),
    ("PermissionError: [WinError 5] Access is denied", "instalar.bat"),
])
def test_instalar_explica_los_fallos_de_pip(monkeypatch, salida, fragmento):
    monkeypatch.setattr(entorno, "_ejecutar", lambda cmd, s: (1, salida))
    monkeypatch.setattr(entorno, "_pip_disponible", lambda: True)
    ok, texto = entorno.instalar(["imagecodecs"], salida=lambda _: None)
    assert not ok and fragmento in texto and "Comando manual" in texto


def test_instalar_no_hace_nada_en_el_exe(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    ok, texto = entorno.instalar(["imagecodecs"], salida=lambda _: None)
    assert not ok and "empaquetado" in texto


def test_pip_ausente_se_intenta_con_ensurepip(monkeypatch):
    cmds = []
    monkeypatch.setattr(entorno, "_pip_disponible", lambda: False)
    monkeypatch.setattr(entorno, "_ejecutar", lambda cmd, s: (cmds.append(cmd) or (0, "")))
    entorno.instalar(["imagecodecs"], salida=lambda _: None)
    assert "ensurepip" in cmds[0] and "pip" in cmds[1] and "install" in cmds[1]


# ------------------------------------------------------------------------------------- lectura de TIFF sin imagecodecs
def _tiff_lzw(ruta, lado):
    tifffile = pytest.importorskip("tifffile")
    pytest.importorskip("imagecodecs")
    a = (np.arange(lado * lado * 3) % 251).astype(np.uint8).reshape(lado, lado, 3)
    tifffile.imwrite(ruta, a, tile=(256, 256), compression="lzw", photometric="rgb")
    return a


def _sin_codecs(monkeypatch):
    """Simula un equipo sin imagecodecs ni rasterio: la tesela no se puede decodificar."""
    monkeypatch.setattr(lectura, "HAY_RASTERIO", False)

    def falla(self, i):
        raise ValueError("<COMPRESSION.LZW: 5> requires the 'imagecodecs' package")
    monkeypatch.setattr(lectura.LectorTifffile, "_tesela", falla)


def test_tiff_pequeno_sin_imagecodecs_se_lee_con_opencv(tmp_path, monkeypatch):
    f = str(tmp_path / "pequeno.tif")
    a = _tiff_lzw(f, 512)
    _sin_codecs(monkeypatch)
    lector = lectura.abrir(f)
    assert isinstance(lector, lectura.LectorOpenCV)
    px = lector.leer(0, 0, 64, 64)[0]
    assert px.shape[:2] == (64, 64) and (px[5, 5] == a[5, 5]).all()


def test_tiff_grande_sin_imagecodecs_pide_instalarlo(tmp_path, monkeypatch):
    f = str(tmp_path / "grande.tif")
    _tiff_lzw(f, 512)
    _sin_codecs(monkeypatch)
    with pytest.raises(ErrorDependencia) as ei:
        lectura.abrir(f, max_pixeles_opencv=1000)                       # «demasiado grande» para OpenCV
    assert ei.value.modulos == ("imagecodecs",) and "pip install imagecodecs" in str(ei.value)


def test_el_presentador_marca_las_librerias_faltantes():
    def f():
        raise ErrorDependencia("falta", ("imagecodecs",))
    r = proteger(f)
    assert not r.ok and r.modulos_faltantes == ("imagecodecs",) and "falta" in r.texto_errores()
    assert proteger(lambda: (_ for _ in ()).throw(ErrorLectura("otro"))).modulos_faltantes == ()


def test_error_dependencia_sigue_siendo_error_de_lectura():
    assert issubclass(ErrorDependencia, ErrorLectura)


def test_dependencia_de_modulo():
    assert entorno.dependencia_de_modulo("imagecodecs").paquete == "imagecodecs"
    assert entorno.dependencia_de_modulo("inventado") is None


# ------------------------------------------------------------------------------------- --comprobar y autoprueba
def test_autoprueba_pasa_con_las_librerias_instaladas():
    pytest.importorskip("imagecodecs")
    from app import autoprueba
    assert autoprueba.ejecutar() == []


def test_main_comprobar_escribe_informe_y_sale_con_cero(tmp_path):
    pytest.importorskip("imagecodecs")
    informe = tmp_path / "informe.txt"
    r = subprocess.run([sys.executable, os.path.join(RAIZ, "main.py"), "--comprobar", str(informe)], cwd=RAIZ,
                       capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    t = informe.read_text(encoding="utf-8")
    assert "imagecodecs" in t and "Todo lo necesario está instalado y funciona" in t


def test_main_comprobar_falla_y_dice_que_instalar_si_falta_una_libreria(tmp_path):
    bloq = tmp_path / "bloq"
    bloq.mkdir()
    (bloq / "sitecustomize.py").write_text("import sys\nsys.modules['imagecodecs'] = None\n", encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(bloq))
    r = subprocess.run([sys.executable, os.path.join(RAIZ, "main.py"), "--comprobar"], cwd=RAIZ, env=env,
                       capture_output=True, text=True, timeout=180)
    assert r.returncode == 1
    assert "FALTA" in r.stdout and "pip install imagecodecs" in r.stdout


def test_los_scripts_de_instalacion_existen_y_usan_requirements():
    for nombre in ("instalar.bat", "instalar.sh", "iniciar.bat", "iniciar.sh"):
        assert os.path.isfile(os.path.join(RAIZ, nombre)), nombre
    assert "requirements.txt" in open(os.path.join(RAIZ, "instalar.bat"), encoding="utf-8").read()
    assert "\r\n" in open(os.path.join(RAIZ, "instalar.bat"), "rb").read().decode()   # los .bat deben tener CRLF
