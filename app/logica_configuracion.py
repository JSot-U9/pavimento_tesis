# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/logica_configuracion.py
# QUÉ HACE: Configuración persistente del programa y parámetros base del detector.
# USA     : basedatos.py, logica_comun.py, modelos.py, nucleo/parametros.py
# LO USAN : logica_calibracion.py, logica_comparacion.py, logica_deteccion.py, logica_estadistica.py,
#           logica_reportes.py, logica_respaldo.py, logica_tutorial.py, logica_validacion.py,
#           ui/presentadores/p_analisis.py, ui/presentadores/p_comparacion.py y 11 más
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
logica_configuracion.py
=======================
Configuración persistente (tabla Configuracion) y parámetros base del motor.

`params_base()` devuelve los Params con los que se analiza por defecto. Mientras la huella de esos
parámetros no coincida con `params_calibrados_huella` (que escribirá la calibración de la F5 con
datos reales), todo análisis se marca como PROVISIONAL.
"""
from sqlalchemy import select

from app import basedatos
from app.logica_comun import ErrorValidacion
from app.modelos import Configuracion
from app.nucleo.parametros import Params

DEFAULTS = {
    "tesela_px": 1600,                    # lado de la tesela de análisis (px)
    "margen_m": 1.0,                      # margen de contexto de cada tesela (m)
    "umbral_concordancia": 0.60,          # kappa mínimo aceptable (valor por defecto: CONFIRMAR con el asesor)
    "umbral_solape": 0.30,                # F5: solape mínimo (Dice) para dar VP cuando hay geometría de referencia
    "tolerancia_ref_m": 0.10,             # F5: tolerancia (m) al comparar líneas/polígonos detectados y de referencia
    "estadistica_avanzada": False,        # F5: mostrar McNemar, Bland-Altman, correlaciones, pruebas pareadas y IC bootstrap del F1
    "respaldo_automatico": True,          # F6: copia diaria de la BD al abrir el programa (carpeta «respaldos»)
    "respaldos_a_conservar": 10,          # F6: cuántos respaldos automáticos se conservan
    "tutorial_no_preguntar": False,       # no ofrecer el tutorial al abrir el programa con la base de datos vacía
    "objetivo_calibracion": "f1",         # F5: 'f1' | 'kappa'
    "params_base": None,                  # dict de Params o None = valores de fábrica
    "params_calibrados_huella": None,     # huella de los Params calibrados con ROI reales (método 'actual')
    "params_calibrados_huella_sun": None, # F7: ídem para el método 'sun' (nadie la escribe aún: 'sun' es PROVISIONAL)
}


def _validar(clave, valor):
    if clave not in DEFAULTS:
        raise ErrorValidacion({clave: f"clave desconocida. Disponibles: {', '.join(DEFAULTS)}"})
    try:
        if clave == "tesela_px":
            valor = int(valor)
            if valor < 512:
                raise ValueError("debe ser al menos 512")
        elif clave == "margen_m":
            valor = float(valor)
            if valor <= 0:
                raise ValueError("debe ser mayor que 0")
        elif clave == "umbral_concordancia":
            valor = float(valor)
            if not 0 < valor <= 1:
                raise ValueError("debe estar entre 0 y 1")
        elif clave == "umbral_solape":
            valor = float(valor)
            if not 0 < valor <= 1:
                raise ValueError("debe estar entre 0 y 1")
        elif clave == "tolerancia_ref_m":
            valor = float(valor)
            if not 0 <= valor <= 5:
                raise ValueError("debe estar entre 0 y 5 m")
        elif clave == "respaldos_a_conservar":
            valor = int(valor)
            if not 1 <= valor <= 365:
                raise ValueError("debe estar entre 1 y 365")
        elif clave in ("estadistica_avanzada", "respaldo_automatico", "tutorial_no_preguntar"):
            if isinstance(valor, str):
                valor = valor.strip().lower() in ("1", "true", "si", "sí", "s", "yes")
            valor = bool(valor)
        elif clave == "objetivo_calibracion":
            valor = str(valor).strip().lower()
            if valor not in ("f1", "kappa"):
                raise ValueError("use 'f1' o 'kappa'")
        elif clave == "params_base" and valor is not None:
            valor = Params.desde_dict(dict(valor)).a_dict()
    except (TypeError, ValueError) as e:
        raise ErrorValidacion({clave: str(e)}) from e
    return valor


# ▸ FUNCIÓN: Lee un valor de configuración.
def obtener(clave):
    if clave not in DEFAULTS:
        raise ErrorValidacion({clave: "clave desconocida"})
    with basedatos.nueva_sesion() as s:
        fila = s.get(Configuracion, clave)
        return DEFAULTS[clave] if fila is None else fila.valor


# ▸ FUNCIÓN: Valida y guarda un valor de configuración.
def establecer(clave, valor):
    valor = _validar(clave, valor)
    with basedatos.nueva_sesion() as s:
        fila = s.get(Configuracion, clave)
        if fila is None:
            s.add(Configuracion(clave=clave, valor=valor))
        else:
            fila.valor = valor
    return valor


def todas():
    with basedatos.nueva_sesion() as s:
        guardado = {f.clave: f.valor for f in s.scalars(select(Configuracion))}
    return {k: guardado.get(k, v) for k, v in DEFAULTS.items()}


# ▸ FUNCIÓN: Parámetros del detector vigentes.
def params_base():
    d = obtener("params_base")
    return Params.desde_dict(d).migrar() if d else Params()


def _huella(p, metodo="actual"):
    """Huella sin gsd_cm: la resolución es dato de cada tramo, no un umbral calibrado. Para 'actual' solo cuentan los
    campos de la versión 1 (los `sun_*` no la invalidan); para 'sun', todos."""
    q = p.con(gsd_cm=Params().gsd_cm)
    return q.huella() if metodo == "sun" else q.huella_nucleo()


# ▸ FUNCIÓN: Guarda parámetros nuevos y marca si vienen de una calibración.
def guardar_params_base(params, calibrado=False):
    """Guarda los Params base. calibrado=True SOLO tras calibrar con ROI reales (F5)."""
    params.validar()
    establecer("params_base", params.a_dict())
    establecer("params_calibrados_huella", _huella(params) if calibrado else None)


# ▸ FUNCIÓN: Indica si los parámetros aún no fueron calibrados con datos reales.
def es_provisional(params, metodo="actual"):
    """True salvo que `params` sean exactamente los marcados como calibrados con datos reales.
    El método 'sun' siempre es PROVISIONAL mientras no se marque su calibración (`params_calibrados_huella_sun`)."""
    if metodo == "sun":
        return obtener("params_calibrados_huella_sun") != _huella(params, "sun")
    return obtener("params_calibrados_huella") != _huella(params)
