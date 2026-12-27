# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : scripts/generar_tutorial_pdf.py
# QUÉ HACE: Genera Tutorial_con_capturas.pdf.
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
Genera `Tutorial_con_capturas.pdf` (tutorial reescrito: un solo archivo JPG/TIF + recorrido completo con el ejemplo).

Uso:  python scripts/generar_tutorial_pdf.py CARPETA_CAPTURAS_REALES SALIDA.pdf
  CARPETA_CAPTURAS_REALES = salida de scripts/captura_tutorial_real.py (r01…r07 + leyendas.json)
Las capturas del ejemplo sintético se toman de `capturas/` del proyecto.
"""
import json
import os
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, PageBreak, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)

from PIL import Image as PILImage

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FUENTES = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("DV", FUENTES + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DV-B", FUENTES + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DV-M", FUENTES + "DejaVuSansMono.ttf"))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV", boldItalic="DV-B")

AZUL = colors.HexColor("#1f4e79")
S = {
    "t1": ParagraphStyle("t1", fontName="DV-B", fontSize=24, leading=29, textColor=AZUL, spaceAfter=6),
    "t2": ParagraphStyle("t2", fontName="DV-B", fontSize=15, leading=19, textColor=AZUL, spaceAfter=6),
    "h": ParagraphStyle("h", fontName="DV-B", fontSize=16, leading=20, textColor=AZUL, spaceBefore=4, spaceAfter=6),
    "h3": ParagraphStyle("h3", fontName="DV-B", fontSize=12, leading=15, textColor=AZUL, spaceBefore=6, spaceAfter=3),
    "p": ParagraphStyle("p", fontName="DV", fontSize=9.6, leading=13.6, spaceAfter=5, alignment=TA_LEFT),
    "li": ParagraphStyle("li", fontName="DV", fontSize=9.6, leading=13.2, leftIndent=16, firstLineIndent=-16, spaceAfter=3),
    "cod": ParagraphStyle("cod", fontName="DV-M", fontSize=8.8, leading=12, leftIndent=10, spaceAfter=5,
                          backColor=colors.HexColor("#f2f2f2")),
    "aviso": ParagraphStyle("aviso", fontName="DV", fontSize=9.4, leading=13, backColor=colors.HexColor("#fff3d6"),
                            textColor=colors.HexColor("#7a4b00"), borderPadding=6, spaceBefore=4, spaceAfter=8),
    "ok": ParagraphStyle("ok", fontName="DV", fontSize=9.4, leading=13, backColor=colors.HexColor("#e6f4ea"),
                         textColor=colors.HexColor("#1e5b2b"), borderPadding=6, spaceBefore=4, spaceAfter=8),
    "celda": ParagraphStyle("celda", fontName="DV", fontSize=8.6, leading=11.2),
    "celdab": ParagraphStyle("celdab", fontName="DV-B", fontSize=8.6, leading=11.2),
}


def P(t, e="p"):
    return Paragraph(t, S[e])


def numeradas(items):
    return [Paragraph(f"<b>{i}</b>&nbsp;&nbsp;{t}", S["li"]) for i, t in enumerate(items, 1)]


def figura(ruta, leyenda, ancho_cm=16.6, alto_max_cm=10.5):
    w, h = PILImage.open(ruta).size
    ancho = ancho_cm * cm
    alto = ancho * h / w
    if alto > alto_max_cm * cm:
        alto = alto_max_cm * cm
        ancho = alto * w / h
    out = [Image(ruta, width=ancho, height=alto)]
    out += numeradas(leyenda)
    return KeepTogether(out + [Spacer(1, 6)])


def tabla(filas, anchos, cabecera=True):
    datos = [[Paragraph(str(c), S["celdab"] if (cabecera and i == 0) else S["celda"]) for c in f] for i, f in enumerate(filas)]
    t = Table(datos, colWidths=[a * cm for a in anchos], repeatRows=1 if cabecera else 0)
    est = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
           ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if cabecera:
        est.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe5f1")))
    t.setStyle(TableStyle(est))
    return t


def pie(canvas, doc):
    canvas.saveState()
    canvas.setFont("DV", 7.5)
    canvas.setFillColor(colors.HexColor("#555555"))
    canvas.drawString(2 * cm, 1.1 * cm, "Tutorial con capturas · programa de detección de deterioros (UNSAAC) · resultados PROVISIONALES")
    canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, str(doc.page))
    canvas.restoreState()


# ▸ FUNCIÓN: Arma el PDF con texto, tablas y figuras.
def construir(carpeta_real, salida):
    ley = json.load(open(os.path.join(carpeta_real, "leyendas.json"), encoding="utf-8"))
    cap = os.path.join(RAIZ, "capturas")
    doc = BaseDocTemplate(salida, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                          bottomMargin=1.8 * cm, title="Tutorial con capturas", author="UNSAAC · Ingeniería Civil")
    doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height)],
                                       onPage=pie)])
    e = []

    # ------------------------------------------------------------------ portada
    e += [Spacer(1, 3 * cm), P("Tutorial con capturas de pantalla", "t1"),
          P("Cómo analizar una vía con el programa de detección de deterioros partiendo de <u>un solo archivo</u> "
            "(.jpg o .tif)", "t2"),
          P("Este tutorial tiene tres partes: (1) el flujo más corto, que solo necesita la imagen de una carretera; "
            "(2) el recorrido completo con datos de ejemplo, que incluye la comparación con el «campo», la estadística y "
            "los reportes; y (3) la lista de pasos para trabajar con los tres tramos de la tesis."),
          P("<b>Cómo leer las capturas:</b> los recuadros rojos con número indican <b>dónde hacer clic o dónde mirar</b>. "
            "Debajo de cada imagen se explica qué significa cada número."),
          P("Las capturas de la parte 1 se tomaron con datos <b>reales</b> (el ortomosaico del tramo de Ccorao y una foto de dron). "
            "Los umbrales del programa son <b>PROVISIONALES</b>: lo que detecta es una primera lectura, no una medida "
            "validada. Para saber cuánto acierta hace falta compararlo con la inspección de campo (partes 2 y 3).", "aviso"),
          P("Tiempo estimado: parte 1, 10 minutos; parte 2, 20 minutos."), PageBreak()]

    # ------------------------------------------------------------------ requisitos
    e += [P("Antes de empezar", "h"),
          P("Necesita el programa instalado (vea <font name='DV-M'>INSTALACION.md</font>) y una imagen de la carretera:"),
          tabla([["Formato", "Qué admite", "Escala (cm/píxel)"],
                 ["<b>.tif / .tiff</b>", "Ortomosaico GeoTIFF, también muy grande (cientos de millones de píxeles). Una carretera por archivo. "
                  "Las zonas sin datos (transparentes) se ignoran.", "La trae el propio archivo; no hay que escribirla."],
                 ["<b>.jpg / .jpeg</b>", "Una fotografía (por ejemplo, de un dron DJI) o un ortomosaico exportado a JPG.",
                  "Una foto de dron la <b>estima</b> con la altura de vuelo, pero puede estar mal; hay que confirmarla con «Medir» (paso 6)."]],
                [2.4, 9.0, 5.6]),
          Spacer(1, 6),
          P("Para abrir un TIF comprimido (LZW, deflate…) sin rasterio instale <font name='DV-M'>imagecodecs</font>: "
            "<font name='DV-M'>pip install imagecodecs</font>. El programa avisa si falta."),
          P("Abra el programa desde una terminal, <b>dentro de la carpeta del programa</b> (la que contiene main.py):"),
          P("python main.py", "cod"),
          P("La primera vez puede ofrecerle un tutorial guiado con datos de ejemplo (parte 2); ahora ciérrelo y siga aquí.")]
    e.append(PageBreak())

    # ------------------------------------------------------------------ parte 1
    e += [P("Parte 1 · Una imagen, un clic", "t2"),
          P("Paso 1 · Abrir el diálogo", "h"),
          P("Todo el trabajo se hace en las pestañas de arriba. En <b>Tramos</b>, abajo a la izquierda, está el botón que "
            "inicia el flujo de un solo archivo."),
          figura(os.path.join(carpeta_real, "r01_tramos_boton.png"), ley["r01_tramos_boton.png"]),
          P("Paso 2 · Elegir la imagen", "h"),
          P("Pulse el botón. En el diálogo elija el archivo; deje la escala vacía (el TIF la trae) y la sección en 20 m. "
            "<b>Solo se aceptan .jpg, .jpeg, .tif y .tiff</b>; con cualquier otro formato el programa lo explica y no hace nada."),
          figura(os.path.join(carpeta_real, "r02_dialogo.png"), ley["r02_dialogo.png"], alto_max_cm=7),
          P("<b>¿Qué es la «sección»?</b> El programa corta la carretera en tramos cortos (20 m por defecto) y analiza cada uno por "
            "separado. Con secciones cortas puede ver en qué parte de la vía hay más deterioros. Hasta 300 secciones por tramo.", "p"),
          P("Paso 3 · Qué hace el programa solo", "h"),
          P("Al pulsar «Preparar y analizar» el programa, sin que usted haga nada más:"),
          ] + numeradas([
              "<b>Crea el tramo</b> con el nombre del archivo y le asigna la imagen (y su escala, si el archivo la trae).",
              "<b>Deduce el eje de la vía</b> a partir de la forma del mosaico (la línea media del corredor de datos) de izquierda a "
              "derecha de la imagen.",
              "<b>Corta la vía en secciones</b> poligonales que siguen la calzada (S001, S002…) o, si la imagen es un rectángulo "
              "completo (una foto), en una cuadrícula.",
              "<b>Analiza todas las secciones</b> y abre la pestaña «Análisis» con el resultado."]) + [
          P(f"Con el ortomosaico de Ccorao: {ley['_resumen_tif']['n_rois']} secciones de 20 m, eje deducido, y el análisis completo en "
            "menos de un minuto.", "ok"),
          P("<b>Importante.</b> Las secciones son regiones de trabajo, <u>no</u> inspección de campo. Por eso se guardan con el rol "
            "«sin_asignar» y el tipo «sano» como simple marcador: no cuentan como referencia para validar. El eje deducido es una "
            "propuesta: <b>revísela en el visor</b> (paso 5).", "aviso"),
          figura(os.path.join(carpeta_real, "r03_tramo_creado.png"), ley["r03_tramo_creado.png"], alto_max_cm=9),
          PageBreak(),
          P("Paso 4 · Leer los resultados", "h"),
          P("El visor dibuja la imagen, el eje (línea amarilla), las secciones (recuadros grises) y las detecciones. La tabla de abajo "
            "lista cada detección con su <b>tipo</b>, la <b>progresiva</b> (distancia a lo largo del eje), el <b>lado</b> de la vía y sus "
            "<b>medidas</b>: longitud (m), ancho y área (m²)."),
          figura(os.path.join(carpeta_real, "r04_resultados.png"), ley["r04_resultados.png"], alto_max_cm=11),
          P("<b>Tipos de detección.</b> <i>Longitudinal</i> y <i>transversal</i> (grietas, según su ángulo respecto del eje), "
            "<i>piel de cocodrilo</i> (zona de grietas interconectadas) y <i>bache</i>. La severidad que muestra el programa es solo "
            "orientativa: la oficial es la de la ficha de campo."),
          P("<b>Cada sección es una ejecución.</b> El desplegable «Ejecución» lista una por sección; elija otra para ver sus "
            "detecciones. La pestaña «Resumen por tipo» cuenta lo que hay en la ejecución elegida."),
          figura(os.path.join(carpeta_real, "r05_seleccion.png"), ley["r05_seleccion.png"], alto_max_cm=10.5),
          P("Paso 5 · Revisar y corregir", "h"),
          ] + numeradas([
              "<b>Compruebe el eje</b> en el visor. Si el trazo o el sentido no son los que quiere, use «Dibujar eje» (clic en cada "
              "vértice y Enter para terminar) o importe uno en CSV/GeoJSON desde la pestaña Tramos.",
              "<b>Mire las detecciones sobre la imagen.</b> Marcas viales, sombras, parches, juntas y vehículos pueden aparecer como "
              "grietas o baches (falsos positivos). El programa excluye lo que no es calzada y los cables o bordillos rectos muy "
              "largos, pero no es perfecto.",
              "<b>Si cambia el eje o los parámetros</b>, vuelva a pulsar «Analizar». Los análisis anteriores se conservan en «Ejecución».",
              "<b>Para delimitar una zona a mano</b> use «ROI poligonal» en el visor (clic en cada vértice, Enter para cerrar)."]) + [
          PageBreak(),
          P("Paso 6 · Si la imagen es un JPG: confirmar la escala", "h"),
          P("Una foto de dron no trae georreferencia. El programa estima la escala con la altura de vuelo y la distancia focal, y "
            "<b>lo avisa</b>. Esa estimación puede equivocarse mucho: en las fotos recibidas daba 0.90 cm/px, pero la escala real "
            "estaba cerca de 1.7 cm/px, porque la altura es relativa al punto de despegue y la vía estaba en una ladera. Todas las "
            "longitudes, anchos y áreas dependen de esta escala."),
          figura(os.path.join(carpeta_real, "r06_foto_aviso.png"), ley["r06_foto_aviso.png"], alto_max_cm=9.5),
          P("Para corregirla, mida en la imagen algo de longitud conocida (por ejemplo el ancho de un carril, medido en campo con wincha):"),
          ] + numeradas([
              "Abra la pestaña <b>Análisis</b> y elija la herramienta <b>Medir</b> en la barra del visor.",
              "Haga clic en un extremo del objeto y luego en el otro (ayúdese con el zoom).",
              "El programa pregunta <b>cuántos metros</b> son. Escríbalos y acepte: la escala del tramo se corrige.",
              "Si ya había análisis hechos con la escala anterior, el programa lo advierte: <b>repítalos</b>."]) + [
          figura(os.path.join(carpeta_real, "r07_herramienta_medir.png"), ley["r07_herramienta_medir.png"], alto_max_cm=9.5),
          P("Una foto rectangular no tiene corredor de datos, así que no se puede deducir el eje: se divide en cuadrícula. "
            "Dibuje o importe el eje si quiere que el programa distinga longitudinales de transversales.", "aviso"),
          P("Paso 7 · Lo que este flujo NO hace", "h"),
          P("Con solo la imagen el programa <b>detecta y mide</b>, pero no puede decir <b>cuánto acierta</b>: para eso necesita la "
            "referencia de campo (qué vio el inspector y dónde). Validar, calcular sensibilidad, precisión, F1 o kappa y comparar "
            "métodos exige ROI y fichas de campo. Eso se ve en la parte 2 con un ejemplo y se aplica a su tesis en la parte 3."),
          PageBreak()]

    # ------------------------------------------------------------------ parte 2
    e += [P("Parte 2 · Recorrido completo con el ejemplo", "t2"),
          P("El programa trae un <b>tutorial guiado</b> con una imagen sintética (una calzada de 12 m con una grieta transversal, una "
            "longitudinal, piel de cocodrilo, un bache y un trozo sano). Como usted sabe qué hay y dónde, puede comprobar si el "
            "programa lo encuentra. No hace falta generar ni copiar archivos: todo viene dentro del programa y trabaja en una base de "
            "datos de práctica, así que <b>sus datos reales no se tocan</b>."),
          P("Cómo iniciarlo: botón <b>Tutorial (F1)</b> arriba a la derecha, la tecla <b>F1</b> o el menú Ayuda → «Tutorial guiado con "
            "datos de ejemplo…». A la derecha aparece un panel con los pasos; cada uno explica qué es, qué hacer y qué debería ver, "
            "y el botón <b>Hacerlo por mí</b> lo ejecuta para que usted vea el resultado."),
          figura(os.path.join(cap, "tutorial_01_bienvenida.png"), [
              "Panel del modo tutorial (derecha): lista de pasos con su avance y la explicación del paso actual.",
              "Zona de trabajo (izquierda): las mismas pestañas del programa real."], alto_max_cm=9),
          P("Los pasos del tutorial", "h3"),
          tabla([["Paso", "Qué se hace", "Qué debería ver"],
                 ["1 · Tramo", "Crear el tramo T1 (0 a 12 m).", "T1 en la tabla y en «Tramo activo»."],
                 ["2 · Ortomosaico", "Asignar la imagen sintética con GSD 0.5 cm/px (un PNG no trae escala).", "«2400 × 1400 px · 0.5 cm/px»."],
                 ["3 · Eje", "Importar el eje (dos vértices).", "Descripción del eje importado."],
                 ["4 · ROI de campo", "Importar las 5 ROI: lo que «vio el inspector».", "R01 a R05 sobre la imagen."],
                 ["5 · Roles", "Repartir las ROI en calibración y prueba (proporción 0.5, semilla 42).", "Cada ROI con su rol."],
                 ["6 · Analizar", "Analizar las ROI de prueba con el método «actual».", "Detecciones en la tabla y sobre la imagen."],
                 ["7 · Resultados", "Leer tipo, progresiva, lado y medidas.", "Transversal casi vertical; longitudinal casi horizontal."],
                 ["8 · Validar", "Comparar lo detectado con el campo: VP, FP, FN, VN.", "Tabla por ROI y tipo con totales."],
                 ["9 · Estadística", "Sensibilidad, especificidad, precisión, exactitud, F1, concordancia, kappa e IC de Wilson.",
                  "Métricas con intervalos muy anchos (pocas unidades) o «n/d» donde no hay datos."],
                 ["10 · Métodos", "Comparar «actual» y «sun» con las mismas ROI y la misma referencia.", "Métricas, tiempo y memoria por método."],
                 ["11 · Reportes", "Generar PDF, Excel y CSV.", "Lista de archivos creados."]],
                [3.0, 8.0, 6.0]),
          Spacer(1, 6),
          P("Con datos sintéticos y pocas unidades <b>no se puede concluir</b> qué método es mejor ni qué exactitud tiene el programa: el "
            "ejemplo solo comprueba que el flujo funciona. «Salir del tutorial» devuelve su base de datos real.", "aviso"),
          PageBreak(),
          P("Cómo se ven los resultados clave", "h3"),
          figura(os.path.join(cap, "05_analisis_resultados.png"), [
              "Visor con las ROI y las detecciones del ejemplo.", "Tabla de detecciones con sus medidas."], alto_max_cm=8.5),
          figura(os.path.join(cap, "09_validacion.png"), [
              "Validación: VP, FP, FN y VN por ROI y por tipo, con los totales.",
              "Aviso PROVISIONAL: recuerda que los umbrales no están calibrados con datos reales."], alto_max_cm=8.5),
          figura(os.path.join(cap, "12_estadistica_metricas.png"), [
              "Métricas por tipo con su intervalo de confianza de Wilson al 95 %."], alto_max_cm=8.5),
          PageBreak(),
          figura(os.path.join(cap, "19_metodos_comparacion.png"), [
              "Comparación de dos métodos con las mismas ROI y la misma referencia.",
              "Advertencia metodológica: con pocas unidades las diferencias no son concluyentes."], alto_max_cm=8.5),
          figura(os.path.join(cap, "17_reportes_pestana.png"), [
              "Reportes generados (PDF, Excel y CSV) del tramo activo."], alto_max_cm=8.5),
          PageBreak()]

    # ------------------------------------------------------------------ parte 3
    e += [P("Parte 3 · Con los tres tramos de la tesis", "t2"),
          P("Cada carretera tiene su propio archivo .tif, así que se trabaja <b>un tramo por archivo</b>. Para cada uno:"),
          ] + numeradas([
              "<b>Prepare la imagen</b> con «Analizar una imagen (JPG / TIF)…» (parte 1). Revise el eje y corríjalo si hace falta.",
              "<b>Complete la ficha del tramo</b> (código, vía, progresivas, ancho de calzada, número de carriles) en la pestaña Tramos. "
              "Las progresivas del plan son aproximadamente 0+000 a 1+000 km por tramo.",
              "<b>Registre las fichas de campo</b> en la pestaña Fichas: vuelo UAV, condiciones ambientales, puntos de control (GCP), "
              "inspección visual y patologías (tipo, severidad, medidas). La severidad oficial es la de la inspección.",
              "<b>Cree las ROI de campo</b>: una por cada deterioro registrado, enlazada al código de la ficha. Impórtelas desde CSV, "
              "GeoJSON o GeoPackage, o dibújelas en el visor (rectángulo o polígono).",
              "<b>Reparta las ROI</b> en calibración y prueba (pestaña Análisis → ROI → «Asignar roles…»).",
              "<b>Analice</b> las ROI y <b>calibre</b> los umbrales solo con las de calibración, confirmando el cambio.",
              "<b>Valide</b> con las ROI de prueba (pestaña Validación) y mire la <b>Estadística</b>: sensibilidad, precisión, F1, "
              "concordancia y kappa con sus intervalos.",
              "<b>Compare métodos</b> si lo necesita y <b>genere los reportes</b> (PDF, Excel, CSV, exportación a QGIS).",
              "<b>Haga respaldo</b> de la base de datos antes de cerrar (pestaña Reportes)."]) + [
          Spacer(1, 6),
          P("Regla de oro", "h3"),
          P("Los umbrales serán PROVISIONALES hasta calibrarlos con las ROI de calibración de estos tramos. Mientras tanto, presente "
            "toda cifra de detección como provisional y no extraiga conclusiones sobre la exactitud del método.", "aviso"),
          P("Si algo no sale como se espera", "h"),
          tabla([["Síntoma", "Qué hacer"],
                 ["Dice que falta un decodificador al abrir un TIF", "Instale <font name='DV-M'>imagecodecs</font> (<font name='DV-M'>pip install imagecodecs</font>) o rasterio."],
                 ["«Formato no admitido»", "El flujo de un solo archivo solo acepta .jpg, .jpeg, .tif y .tiff. Convierta la imagen."],
                 ["No se pudo deducir el eje", "La imagen es un rectángulo completo (sin zonas sin datos). Dibuje el eje en el visor o impórtelo."],
                 ["El eje va en sentido contrario o se sale", "Dibuje otro eje («Dibujar eje») o impórtelo; luego vuelva a analizar."],
                 ["Las medidas parecen absurdas en una foto", "Confirme la escala con «Medir» (paso 6) y repita los análisis."],
                 ["Muchas detecciones fuera de la calzada o sobre marcas viales", "Es un límite conocido (falsos positivos). Delimite la zona con «ROI poligonal» y revise a mano."],
                 ["Tarda o usa mucha memoria con un TIF enorme", "Cierre otros programas; el análisis de un ortomosaico de 235 Mpx tarda del orden de 15 s y unos 700 MB."],
                 ["Un error inesperado", "El programa sigue abierto y sus datos guardados están a salvo. Adjunte el archivo de registro (ruta en INSTALACION.md) al pedir ayuda."]],
                [6.0, 11.0])]
    doc.build(e)


if __name__ == "__main__":
    construir(sys.argv[1], sys.argv[2])
