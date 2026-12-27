# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/logica_tutorial.py
# QUÉ HACE: Contenido y estado del modo tutorial (sin interfaz): pasos, carpeta de práctica y avance.
# USA     : basedatos.py, ejemplo_taray.py, logica_configuracion.py, logica_deteccion.py, logica_roi.py,
#           logica_tramos.py, logica_validacion.py
# LO USAN : ui/presentadores/p_tutorial.py, ui/ventana_principal.py, tests/test_tutorial.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
logica_tutorial.py
==================
Contenido y estado del MODO TUTORIAL (sin Tk): los pasos, la carpeta de práctica con el ortomosaico de Taray y la
comprobación de qué pasos ya están hechos.

El tutorial trabaja en una base de datos de práctica (`<carpeta de la BD real>/tutorial/pavimento_tutorial.db`):
los datos reales del usuario no se tocan. Cada vez que se inicia (o se reinicia) se borra y se vuelve a generar.

Qué paso está «hecho» se decide mirando la base de datos con las funciones `logica_*` (no hay un contador aparte):
así el tutorial reconoce el avance tanto si el usuario hace el paso a mano como si pulsa «Hacerlo por mí».
"""
import glob
import os
import shutil
import tempfile
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from app import (basedatos, ejemplo_taray, logica_configuracion, logica_deteccion, logica_roi, logica_tramos,
                 logica_validacion)

TRAMO_COD = "T3"
DATOS_TRAMO = {"codigo": TRAMO_COD, "via": "Tramo 3 Taray", "progresiva_ini_m": 0, "progresiva_fin_m": 1073}
OPCIONES_ROI = {"sistema": "auto", "si_existe": "error", "estricto": True, "capa": "", "epsg": ""}
N_ROI = 8
NOMBRE_BD = "pavimento_tutorial.db"


@dataclass(frozen=True)
class Paso:
    id: str
    titulo: str
    pestana: Optional[str]            # 'tramos' | 'analisis' | 'validacion' | 'estadistica' | 'metodos' | 'reportes' | None
    que: str                          # qué es y por qué se hace (concepto)
    como: Tuple[str, ...]             # instrucciones para hacerlo a mano
    ver: str                          # qué se debería ver al terminar
    accion: Optional[str] = None      # nombre de la acción de «Hacerlo por mí» (None = paso informativo)
    archivo: Optional[str] = None     # clave del archivo de ejemplo que el paso usa ('ortomosaico' | 'eje' | 'rois')

    @property
    def informativo(self) -> bool:
        return self.accion is None


PASOS: Tuple[Paso, ...] = (
    Paso("bienvenida", "Bienvenida: qué vamos a hacer", None,
         "Este tutorial recorre todo el flujo del programa con el ortomosaico REAL del Tramo 3 (Taray): unos 1.07 km "
         "de vía a 1.35 cm/px (29106 × 66490 px).\n\n"
         "Trabaja en una base de datos de PRÁCTICA: sus datos reales no se tocan.\n\n"
         "IMPORTANTE: las ROI del tutorial NO son inspección de campo; se marcaron mirando la imagen. Las métricas "
         "sirven para aprender el flujo, no como resultado de la tesis.\n\n"
         "Palabras que se usarán: ortomosaico (la foto aérea del tramo), GSD (cuánto mide un píxel en el terreno), "
         "eje de vía (la línea central de la carretera), ROI (región de interés: un rectángulo de la imagen).",
         ("Lea cada paso. Pulse «Hacerlo por mí» para que el programa lo ejecute, o hágalo a mano.",
          "Cuando el paso diga «Completado», pulse «Siguiente».",
          "Puede volver atrás, repetir o salir cuando quiera con «Salir del tutorial»."),
         "El orden del trabajo es: Tramo → Ortomosaico → Eje → ROI → Roles → Análisis → Validación → Estadística → "
         "Métodos → Reportes."),
    Paso("tramo", "1. Crear el tramo", "tramos",
         "Un tramo es el segmento de carretera que se estudia (Ficha 1 de la tesis). Todo lo demás (la imagen, el eje, "
         "las regiones, los análisis) cuelga de él.",
         ("En la pestaña «Tramos» pulse «Nuevo tramo».",
          "Escriba Código = T3, Vía = Tramo 3 Taray, progresiva inicial = 0 y progresiva final = 1073 (metros).",
          "Pulse «Guardar tramo»."),
         "T3 aparece en la tabla de tramos y en el selector «Tramo activo».", accion="crear_tramo"),
    Paso("ortomosaico", "2. Asignar el ortomosaico", "tramos",
         "El ortomosaico es la foto aérea corregida del tramo. Este GeoTIFF trae su resolución (1.35 cm/px) y su "
         "georreferencia (UTM 19S, EPSG:32719), así que no hay que escribir el GSD. El programa lo lee por partes, "
         "sin cargarlo entero en memoria.",
         ("En el recuadro «Ortomosaico» pulse «Examinar…» y elija el archivo indicado abajo.",
          "Deje el GSD vacío.",
          "Pulse «Asignar ortomosaico»."),
         "El recuadro muestra «29106 × 66490 px · 1.35 cm/px». En «Análisis» la vista general tarda unos 20 s "
         "en aparecer porque la imagen es muy grande.",
         accion="asignar_ortomosaico", archivo="ortomosaico"),
    Paso("eje", "3. Importar el eje de vía", "tramos",
         "El eje de vía es la línea central de la carretera. Con él el programa decide si una grieta es longitudinal "
         "(paralela al eje) o transversal (lo cruza) y da la progresiva. Este eje es el que deduce el programa de la "
         "forma del mosaico.",
         ("En el recuadro «Eje de vía» pulse «Importar eje (CSV / GeoJSON / GPKG)…».",
          "Elija el archivo indicado abajo; revise la vista previa y confirme."),
         "El recuadro describe el eje importado (vértices, origen y progresiva inicial).",
         accion="importar_eje", archivo="eje"),
    Paso("rois", "4. Importar las ROI de práctica", "analisis",
         "Una ROI es un rectángulo de la imagen con el tipo de deterioro que se observó: es la referencia con la que "
         "se compara el programa. Aquí hay 8: dos longitudinales, dos transversales, dos de piel de cocodrilo y dos "
         "sanas. Se marcaron por fotointerpretación; en la tesis deben venir de la inspección de campo. No se incluyen "
         "baches porque no se distinguió ninguno con seguridad en la imagen.",
         ("Abra la pestaña «Análisis» y, a la izquierda, la subpestaña «ROI».",
          "Pulse «Importar…», elija el archivo indicado abajo, revise la vista previa y confirme."),
         "La tabla lista R01 a R08. Son pequeñas frente a 1 km de vía: selecciónelas en la tabla y acerque con la rueda.",
         accion="importar_rois", archivo="rois"),
    Paso("roles", "5. Repartir las ROI en calibración y prueba", "analisis",
         "Las ROI se reparten en dos grupos: «calibración» (para ajustar umbrales) y «prueba» (solo para medir el "
         "desempeño). Nunca se calibra con las de prueba.",
         ("En la subpestaña «ROI» pulse «Asignar roles…».",
          "Deje la proporción en 0.5 y la semilla en 42 y pulse «Asignar»."),
         "Quedan 4 ROI de calibración y 4 de prueba (una de cada tipo).",
         accion="asignar_roles"),
    Paso("analizar", "6. Analizar las ROI de prueba", "analisis",
         "El programa detecta grietas, piel de cocodrilo y baches dentro de cada ROI y mide longitud, ancho y área. "
         "Corre en segundo plano y se puede cancelar.",
         ("En la subpestaña «Análisis», en «Qué analizar» elija «Todas las ROI de un rol» y el rol «prueba».",
          "En «Método y parámetros» deje el método «actual».",
          "Pulse «Analizar» y espere a que termine la barra de avance."),
         "El desplegable «Ejecución» lista 4 ejecuciones y las detecciones aparecen en la tabla y sobre la imagen.",
         accion="analizar"),
    Paso("resultados", "7. Leer los resultados", "analisis",
         "Cada fila es una detección: tipo, progresiva, lado de la vía y medidas. En una vía real como esta hay "
         "grietas selladas, parches y juntas: revise siempre las detecciones sobre la imagen. La severidad es solo "
         "orientativa y los umbrales son PROVISIONALES.",
         ("Elija una ejecución en el desplegable «Ejecución».",
          "Haga clic en una detección de la tabla: el visor la resalta.",
          "La rueda del ratón acerca o aleja, arrastrar mueve y la tecla 0 ajusta la imagen."),
         "Varias grietas detectadas; algunas no coincidirán con lo que usted ve. Eso es lo que mide la validación."),
    Paso("validar", "8. Validar contra la referencia", "validacion",
         "Para cada ROI y tipo hay cuatro casos: VP (detectó y sí había), FP (detectó y no había), FN (había y no lo "
         "detectó) y VN (no había y no detectó). Cada ROI de práctica tiene un solo tipo: otras grietas que caigan "
         "dentro del rectángulo cuentan como FP.",
         ("Abra la pestaña «Validación».",
          "Pulse «Validar y guardar»."),
         "Una tabla con VP/FP/FN/VN por ROI y tipo, y los totales. Es normal ver errores: los umbrales aún no se han "
         "calibrado con imágenes reales.", accion="validar"),
    Paso("estadistica", "9. Estadística", "estadistica",
         "Se calculan sensibilidad, especificidad, precisión, exactitud, F1, concordancia y kappa, con intervalos de "
         "Wilson al 95 %. Con 4 ROI de prueba los intervalos son muy anchos: no concluya nada de estas cifras.",
         ("Abra la pestaña «Estadística» y pulse «Calcular».",
          "Recorra «Métricas por tipo» y «Concordancia (kappa)»."),
         "Una tabla de métricas con intervalos y el aviso PROVISIONAL; «n/d» donde no hay datos."),
    Paso("metodos", "10. Comparar dos métodos", "metodos",
         "El programa trae un segundo método de grietas (Sun, 2009). Se ejecutan los dos con las mismas ROI de "
         "prueba y la misma referencia.",
         ("Abra la pestaña «Métodos» y deje A = actual y B = sun.",
          "Pulse «Analizar y validar con ambos» y espere."),
         "Métricas, tiempo y memoria por método. Con tan pocas ROI no se puede concluir cuál es mejor.",
         accion="comparar"),
    Paso("reportes", "11. Generar los reportes", "reportes",
         "Un reporte reúne todo lo anterior en un PDF, un Excel y tablas CSV.",
         ("Abra la pestaña «Reportes» y revise el recuadro «Reporte del tramo activo».",
          "Elija una carpeta de destino, pulse «Vista previa…» y luego «Generar»."),
         "La lista de archivos generados (PDF, XLSX y CSV).", accion="reportes"),
    Paso("fin", "Fin: qué sigue", None,
         "Ya recorrió todo el flujo sobre Taray. Para el trabajo real: salga del tutorial, pulse «Analizar una imagen "
         "(JPG / TIF)…», elija el mismo .tif, importe las ROI de la inspección de campo, calibre con las de "
         "calibración y valide con las de prueba.",
         ("«Salir del tutorial» devuelve su base de datos real.",
          "«Reiniciar tutorial» borra la práctica y empieza de nuevo."),
         "Los archivos de práctica quedan en la carpeta del tutorial."),
)
IDS = tuple(p.id for p in PASOS)


# ---------------------------------------------------------------------------------------- carpeta de práctica
def carpeta_tutorial(ruta_bd_real: Optional[str]) -> str:
    """Carpeta de práctica: junto a la BD real (o en la carpeta temporal si la BD es ':memory:' o no se conoce)."""
    if not ruta_bd_real or ruta_bd_real == ":memory:":
        return os.path.join(tempfile.gettempdir(), "pavimento_tutorial")
    return os.path.join(os.path.dirname(os.path.abspath(ruta_bd_real)), "tutorial")


def rutas(carpeta: str) -> Dict[str, str]:
    ej = os.path.join(carpeta, "ejemplo")
    return {"carpeta": carpeta, "bd": os.path.join(carpeta, NOMBRE_BD), "reportes": os.path.join(carpeta, "reportes"),
            "ortomosaico": ejemplo_taray.localizar() or os.path.join(ejemplo_taray.carpeta_incluida(),
                                                                     ejemplo_taray.NOMBRE_IMAGEN),
            "rois": os.path.join(ej, ejemplo_taray.NOMBRE_ROIS), "eje": os.path.join(ej, ejemplo_taray.NOMBRE_EJE)}


# ▸ FUNCIÓN: Deja limpia la carpeta de práctica sin tocar la base real.
def preparar(carpeta: str, imagen: Optional[str] = None) -> Dict[str, str]:
    """Deja la carpeta de práctica limpia (sin BD ni reportes anteriores), con el eje y las ROI, y localiza el
    ortomosaico (`imagen`: .tif o .7z.001 elegido por el usuario). No abre la BD (lo hace quien llama)."""
    r = rutas(carpeta)
    if basedatos.ruta_actual() and os.path.abspath(basedatos.ruta_actual()) == os.path.abspath(r["bd"]):
        basedatos.cerrar()
    os.makedirs(carpeta, exist_ok=True)
    for f in glob.glob(r["bd"] + "*"):
        os.remove(f)
    shutil.rmtree(os.path.join(carpeta, "respaldos"), ignore_errors=True)
    shutil.rmtree(r["reportes"], ignore_errors=True)
    os.makedirs(r["reportes"], exist_ok=True)
    r.update(ejemplo_taray.obtener(os.path.join(carpeta, "ejemplo"), imagen))
    return r


# ▸ FUNCIÓN: Decide si conviene ofrecer el tutorial.
# ---------------------------------------------------------------------------------------- oferta del tutorial
def debe_ofrecer() -> bool:
    """¿Conviene ofrecer el tutorial al abrir el programa? Sí si la base de datos no tiene ningún tramo (usuario nuevo) y
    nadie pidió «no volver a preguntar»."""
    return not logica_configuracion.obtener("tutorial_no_preguntar") and not logica_tramos.listar_tramos()


def no_volver_a_ofrecer():
    logica_configuracion.establecer("tutorial_no_preguntar", True)


def volver_a_ofrecer():
    logica_configuracion.establecer("tutorial_no_preguntar", False)


# ---------------------------------------------------------------------------------------- estado de los pasos
def _tramo_tutorial() -> Optional[dict]:
    return next((t for t in logica_tramos.listar_tramos() if t["codigo"] == TRAMO_COD), None)


# ▸ FUNCIÓN: Revisa qué pasos ya están hechos según la base de práctica.
def estado_pasos(carpeta_reportes: Optional[str] = None) -> Dict[str, bool]:
    """{id_paso: ¿ya está hecho?} según lo que hay en la base de datos. Los pasos informativos devuelven False
    (los marca como vistos el presentador)."""
    ok = {i: False for i in IDS}
    t = _tramo_tutorial()
    if t is None:
        return ok
    ok["tramo"] = True
    ok["ortomosaico"] = bool(t.get("ortomosaico_ruta")) and bool(t.get("gsd_cm"))
    res = logica_tramos.resumen_tramo(t["id"])
    ok["eje"] = res["ejes"] > 0
    rois = logica_roi.listar_rois(t["id"])
    ok["rois"] = len(rois) >= N_ROI
    ok["roles"] = bool(rois) and all(r["rol"] in ("calibracion", "prueba") for r in rois)
    ejec = [e for e in logica_deteccion.listar_ejecuciones(t["id"], estado="completada")]
    ok["analizar"] = any(e["metodo"] == "actual" for e in ejec)
    ok["validar"] = bool(logica_validacion.ejecuciones_validadas(t["id"], metodo="actual", rol="prueba"))
    ok["metodos"] = any(e["metodo"] == "sun" for e in ejec) and bool(
        logica_validacion.ejecuciones_validadas(t["id"], metodo="sun", rol="prueba"))
    if carpeta_reportes:
        ok["reportes"] = bool(glob.glob(os.path.join(carpeta_reportes, "*.pdf")))
    return ok
