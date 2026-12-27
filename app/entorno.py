# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/entorno.py
# QUÉ HACE: Comprueba e instala las librerías que necesita el programa. Usa solo la biblioteca estándar para poder
#           ejecutarse aunque falte todo lo demás.
# USA     : autoprueba.py
# LO USAN : entorno_gui.py, ui/dependencias.py, main.py, tests/test_entorno.py, tests/test_ui_entorno.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
entorno.py
==========
Comprobación e instalación de las librerías de Python que necesita el programa.

SOLO usa la biblioteca estándar: se importa ANTES que cualquier librería de terceros (numpy, cv2…), de modo que el
programa pueda explicar qué falta —y ofrecer instalarlo— en vez de terminar con un «ModuleNotFoundError».

    estado()                 lista de DependenciaEstado (módulo, paquete, versión, ok…) de TODAS las dependencias
    faltantes(solo_obligatorias=True)   las que no se pueden importar (o con versión insuficiente)
    instalar(paquetes, salida=print)    pip install en el MISMO Python que ejecuta el programa → (ok, texto)
    comando_manual(paquetes)            la línea exacta que el usuario puede copiar
    reiniciar()                         vuelve a lanzar el programa con los mismos argumentos
    es_congelado()                      True dentro de un .exe de PyInstaller (no se puede instalar con pip)

Qué es obligatorio y qué opcional se decide en `DEPENDENCIAS`; `requirements.txt` debe contener exactamente las
obligatorias (lo verifica tests/test_entorno.py).
"""
import importlib
import importlib.metadata
import importlib.util
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class Dependencia:
    modulo: str                  # nombre para `import`
    paquete: str                 # nombre en PyPI (lo que se pasa a pip)
    para_que: str
    obligatoria: bool = True
    minima: Optional[Tuple[int, ...]] = None     # versión mínima (solo si el código usa algo de esa versión)
    distribucion: Optional[str] = None           # nombre de la distribución si difiere de `paquete` (para la versión)


DEPENDENCIAS: Tuple[Dependencia, ...] = (
    Dependencia("numpy", "numpy", "cálculo con imágenes"),
    Dependencia("cv2", "opencv-python", "lectura y procesamiento de imágenes", distribucion="opencv-python"),
    Dependencia("scipy", "scipy", "filtros y estadística"),
    Dependencia("skimage", "scikit-image", "morfología y texturas", distribucion="scikit-image"),
    Dependencia("PIL", "Pillow", "imágenes en la interfaz y los reportes", distribucion="Pillow"),
    Dependencia("sqlalchemy", "SQLAlchemy>=2.0", "base de datos", minima=(2, 0), distribucion="SQLAlchemy"),
    Dependencia("pandas", "pandas", "tablas y estadística"),
    Dependencia("matplotlib", "matplotlib", "gráficos"),
    Dependencia("reportlab", "reportlab", "reportes PDF"),
    Dependencia("openpyxl", "openpyxl", "reportes Excel"),
    Dependencia("tifffile", "tifffile", "lectura de ortomosaicos GeoTIFF grandes"),
    Dependencia("imagecodecs", "imagecodecs", "descompresión (LZW, JPEG…) de los GeoTIFF"),
    Dependencia("py7zr", "py7zr", "descomprimir el ortomosaico del tutorial (.7z)"),
    Dependencia("rasterio", "rasterio", "lectura GeoTIFF por ventanas y georreferenciación (opcional: sin él se usa "
                                         "tifffile)", obligatoria=False),
)

VERSION_PYTHON_MINIMA = (3, 10)


@dataclass
class DependenciaEstado:
    dep: Dependencia
    instalada: bool
    version: str = ""
    motivo: str = ""             # por qué se considera faltante ('' si está bien)

    @property
    def ok(self):
        return self.instalada and not self.motivo


# --------------------------------------------------------------------------------------------- comprobación
def es_congelado() -> bool:
    return bool(getattr(sys, "frozen", False))


def python_compatible() -> bool:
    return sys.version_info[:2] >= VERSION_PYTHON_MINIMA


def tkinter_disponible() -> bool:
    try:
        return importlib.util.find_spec("tkinter") is not None and importlib.util.find_spec("_tkinter") is not None
    except (ImportError, ValueError):
        return False


def _version(dep: Dependencia) -> str:
    for nombre in (dep.distribucion, re.split(r"[<>=!~ ]", dep.paquete)[0], dep.modulo):
        if not nombre:
            continue
        try:
            return importlib.metadata.version(nombre)
        except importlib.metadata.PackageNotFoundError:
            continue
    # opencv-python-headless y similares: pregúntele al módulo
    try:
        return str(importlib.import_module(dep.modulo).__version__)
    except Exception:                                                # noqa: BLE001
        return ""


def _tupla(v: str) -> Tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def _estado_de(dep: Dependencia, importar: bool = False) -> DependenciaEstado:
    """Por defecto NO importa el módulo (puede ser lento, p. ej. matplotlib): solo comprueba que se pueda encontrar.
    Con `importar=True` lo importa de verdad (detecta instalaciones rotas: DLL que no carga, versión incompatible)."""
    try:
        hallado = importlib.util.find_spec(dep.modulo) is not None
    except (ImportError, ValueError):
        hallado = False
    if not hallado:
        return DependenciaEstado(dep, False, "", "no está instalada")
    if importar:
        try:
            importlib.import_module(dep.modulo)
        except Exception as e:                                       # noqa: BLE001 - cualquier fallo de carga cuenta
            return DependenciaEstado(dep, True, _version(dep), f"está instalada pero no carga ({type(e).__name__}: {e})")
    v = _version(dep)
    if dep.minima and v and _tupla(v) < dep.minima:
        return DependenciaEstado(dep, True, v, f"versión {v} demasiado antigua (se necesita {'.'.join(map(str, dep.minima))} o superior)")
    return DependenciaEstado(dep, True, v)


# ▸ FUNCIÓN: Informa qué dependencias están instaladas y en qué versión.
def estado(solo_obligatorias: bool = False, importar: bool = False) -> List[DependenciaEstado]:
    return [_estado_de(d, importar) for d in DEPENDENCIAS if d.obligatoria or not solo_obligatorias]


# ▸ FUNCIÓN: Lista las dependencias que faltan o no sirven.
def faltantes(solo_obligatorias: bool = True, importar: bool = False) -> List[Dependencia]:
    return [e.dep for e in estado(solo_obligatorias, importar) if not e.ok]


def paquetes_pip(deps: Sequence[Dependencia]) -> List[str]:
    return [d.paquete for d in deps]


def comando_manual(paquetes: Sequence[str]) -> str:
    cita = " ".join(f'"{p}"' if any(c in p for c in "<>=") else p for p in paquetes)
    return f"{os.path.basename(sys.executable) or 'python'} -m pip install {cita}"


def dependencia_de_modulo(nombre: str) -> Optional[Dependencia]:
    for d in DEPENDENCIAS:
        if d.modulo == nombre or d.paquete.lower().startswith(nombre.lower()):
            return d
    return None


# --------------------------------------------------------------------------------------------- instalación
def _pip_disponible() -> bool:
    return importlib.util.find_spec("pip") is not None


def _ejecutar(cmd, salida: Callable[[str], None]) -> Tuple[int, str]:
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x08000000                              # CREATE_NO_WINDOW: sin ventana de consola
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", **kw)
    lineas = []
    for linea in p.stdout:
        linea = linea.rstrip()
        lineas.append(linea)
        salida(linea)
    p.wait()
    return p.returncode, "\n".join(lineas)


def explicar_fallo_pip(texto: str) -> str:
    t = texto.lower()
    if "externally-managed-environment" in t:
        return ("Este Python pertenece al sistema y no permite instalar paquetes. Use el instalador del programa "
                "(instalar.sh / instalar.bat), que crea un entorno propio en la carpeta .venv.")
    if "no matching distribution" in t or "could not find a version" in t:
        return (f"pip no encontró una versión compatible con Python {sys.version_info[0]}.{sys.version_info[1]}. Si usa un Python "
                "muy nuevo, instale Python 3.12 o 3.13 y vuelva a ejecutar instalar.bat; si no hay conexión a internet, "
                "revise la red.")
    if any(s in t for s in ("connection", "timed out", "getaddrinfo", "ssl", "proxy", "temporary failure")):
        return "No se pudo descargar: revise la conexión a internet (o el proxy) y vuelva a intentarlo."
    if "permission" in t or "access is denied" in t or "acceso denegado" in t:
        return "Sin permiso para instalar en este Python. Use instalar.bat/instalar.sh (instala en la carpeta .venv del programa)."
    return "pip no pudo completar la instalación. Los detalles están arriba."


# ▸ FUNCIÓN: Ejecuta pip install en el Python actual.
def instalar(paquetes: Sequence[str], salida: Callable[[str], None] = print) -> Tuple[bool, str]:
    """`pip install` en el Python actual. Devuelve (éxito, texto). No lanza excepciones."""
    paquetes = list(paquetes)
    if not paquetes:
        return True, ""
    if es_congelado():
        return False, ("Este programa está empaquetado (.exe) y no puede instalar librerías: descargue de nuevo el "
                       "paquete completo.")
    try:
        if not _pip_disponible():
            salida("pip no está instalado; se intenta con ensurepip…")
            codigo, _ = _ejecutar([sys.executable, "-m", "ensurepip", "--upgrade"], salida)
            if codigo != 0:
                return False, "No se encontró pip en este Python. Reinstale Python marcando «pip» o use instalar.bat."
        cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *paquetes]
        salida("$ " + " ".join(cmd[2:]))
        codigo, texto = _ejecutar(cmd, salida)
    except OSError as e:
        return False, f"No se pudo ejecutar pip: {e}"
    importlib.invalidate_caches()
    if codigo == 0:
        return True, texto
    return False, explicar_fallo_pip(texto) + "\n\nComando manual: " + comando_manual(paquetes)


# ▸ FUNCIÓN: Lanza una copia nueva del programa tras instalar.
def reiniciar(argumentos: Optional[Sequence[str]] = None) -> None:
    """Lanza una copia nueva del programa y devuelve (el que llama debe cerrar la ventana actual)."""
    argv = list(argumentos) if argumentos is not None else list(sys.argv)
    if es_congelado():
        cmd = [sys.executable, *argv[1:]]
    else:
        cmd = [sys.executable, *argv]
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x00000008                              # DETACHED_PROCESS
    subprocess.Popen(cmd, close_fds=True, **kw)


# --------------------------------------------------------------------------------------------- informe de texto
def informe(importar: bool = False) -> str:
    """Tabla de texto con el estado de todas las dependencias (para --comprobar y el registro)."""
    filas = [f"Python {sys.version.split()[0]} · {sys.executable}",
             f"Tkinter: {'sí' if tkinter_disponible() else 'NO (instálelo: ver INSTALACION.md)'}"]
    for e in estado(importar=importar):
        d = e.dep
        marca = "OK " if e.ok else ("-- " if not d.obligatoria else "FALTA")
        extra = f" ({e.motivo})" if e.motivo else ""
        filas.append(f"  [{marca:5}] {re.split(r"[<>=!~ ]", d.paquete)[0]:<14} {e.version or '—':<10} {d.para_que}{extra}")
    return "\n".join(filas)


# ▸ FUNCIÓN: Atiende `python main.py --comprobar`.
def comprobar_consola(archivo: Optional[str] = None) -> int:
    """Para `python main.py --comprobar [ARCHIVO]`: 0 si todo lo obligatorio está y funciona, 1 si no.
    Con ARCHIVO escribe también el informe ahí (el .exe de Windows no tiene consola)."""
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        codigo = _comprobar()
    texto = buf.getvalue()
    print(texto)
    if archivo:
        with open(archivo, "w", encoding="utf-8") as f:
            f.write(texto)
    return codigo


def _comprobar() -> int:
    print(informe(importar=True))                  # importa de verdad: detecta instalaciones rotas
    falta = faltantes(importar=True)
    if not python_compatible():
        print(f"\nSe necesita Python {VERSION_PYTHON_MINIMA[0]}.{VERSION_PYTHON_MINIMA[1]} o superior.")
        return 1
    if falta:
        print("\nFaltan librerías obligatorias. Instálelas con:\n  " + comando_manual(paquetes_pip(falta)))
        return 1
    from app import autoprueba
    fallos = autoprueba.ejecutar()
    if fallos:
        print("\nLas librerías están, pero algo no funciona:\n  " + "\n  ".join(fallos))
        return 1
    print("\nTodo lo necesario está instalado y funciona.")
    return 0
