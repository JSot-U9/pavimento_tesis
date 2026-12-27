# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : scripts/captura_tutorial_real.py
# QUÉ HACE: Genera las capturas anotadas del tutorial de un solo archivo.
# USA     : basedatos.py, ui/dialogo_reporte.py, ui/ventana_principal.py, tests/humo_ui.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
Capturas anotadas para el tutorial del flujo de UN SOLO ARCHIVO (.jpg / .tif).

Uso (sin pantalla):
  xvfb-run -a -s "-screen 0 1440x900x24" python scripts/captura_tutorial_real.py SALIDA ARCHIVO.tif [FOTO.jpg]

Cada captura sale con recuadros rojos numerados sobre los controles que explica el tutorial; el texto de la leyenda se
escribe en `leyendas.json` junto a las imágenes.
"""
import json
import os
import sys
import tempfile
import tkinter as tk
from tkinter import ttk

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, RAIZ)

from PIL import Image, ImageDraw, ImageFont, ImageGrab  # noqa: E402

from tests import humo_ui as h  # noqa: E402


# ▸ FUNCIÓN: Localiza un control de la ventana por su texto.
def buscar(raiz, texto=None, clase=None):
    """Primer widget (recursivo) cuyo `text` contiene `texto` o que es de la clase dada."""
    for w in raiz.winfo_children():
        try:
            t = str(w.cget("text"))
        except tk.TclError:
            t = ""
        if (texto and texto in t) or (clase and isinstance(w, clase) and not texto):
            return w
        r = buscar(w, texto, clase)
        if r is not None:
            return r
    return None


def caja(ventana, w, margen=3):
    ventana.update_idletasks()
    x = w.winfo_rootx() - ventana.winfo_rootx() - margen
    y = w.winfo_rooty() - ventana.winfo_rooty() - margen
    return (x, y, x + w.winfo_width() + 2 * margen, y + w.winfo_height() + 2 * margen)


# ▸ FUNCIÓN: Marca y rotula zonas sobre una captura.
def anotar(ruta, cajas):
    im = Image.open(ruta).convert("RGB")
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("DejaVuSans-Bold.ttf", 15)
    except OSError:
        f = ImageFont.load_default()
    for n, (x0, y0, x1, y1) in enumerate(cajas, start=1):
        d.rectangle((x0, y0, x1, y1), outline=(200, 30, 30), width=3)
        cx, cy = max(x0 - 4, 2), max(y0 - 4, 2)
        d.ellipse((cx - 2, cy - 2, cx + 18, cy + 18), fill=(200, 30, 30))
        d.text((cx + 3, cy), str(n), fill="white", font=f)
    im.save(ruta)


# ▸ FUNCIÓN: Ejecuta el recorrido.
def main(salida, tif, foto=None):
    os.makedirs(salida, exist_ok=True)
    tmp = tempfile.mkdtemp()
    ruta_bd = os.path.join(tmp, "datos", "pavimento.db")
    from app import basedatos
    basedatos.inicializar(ruta_bd)
    from app.ui import dialogo_reporte as dr
    from app.ui.ventana_principal import VentanaPrincipal
    v = VentanaPrincipal(ruta_bd=ruta_bd, abrir_bd=basedatos.inicializar, geometria="1440x880")
    v.update()
    ley = {}

    def cap(nombre, cajas, texto, ventana=None):
        ventana = ventana or v
        ruta = h.captura(ventana, os.path.join(salida, nombre))
        anotar(ruta, [caja(ventana, w) if not isinstance(w, tuple) else w for w in cajas])
        ley[nombre] = texto

    # 1 · botón del flujo de un solo archivo
    btn = buscar(v.v_tramos, "Analizar una imagen")
    cap("r01_tramos_boton.png", [btn], ["Pestaña «Tramos»: se abre con el programa.",
                                          "Botón «Analizar una imagen (JPG / TIF)…»: el único paso que necesita."])

    # 2 · diálogo
    dlg = dr.DialogoImportar(v, "Analizar una imagen", [("JPG o TIF", "*.jpg *.jpeg *.tif *.tiff")],
                             [("gsd", "Escala en cm/px (vacío = la del archivo)", "texto", (), ""),
                              ("seccion", "Longitud de cada sección (m)", "texto", (), "20")],
                             boton="Preparar y analizar")
    dlg.ruta.set(tif)
    dlg.geometry("+%d+%d" % (v.winfo_rootx() + 300, v.winfo_rooty() + 200))
    v.update()
    ent = buscar(dlg, clase=ttk.Entry)
    ex = buscar(dlg, "Examinar")
    ok = buscar(dlg, "Preparar")
    cap("r02_dialogo.png", [ent, ex, ok], [
        "Ruta del archivo: solo se admiten .jpg, .jpeg, .tif y .tiff.",
        "«Examinar…» abre el selector de archivos.",
        "«Preparar y analizar»: crea el tramo, deduce el eje y divide la vía en secciones."], dlg)
    dlg.destroy()

    # 3 · preparar (en el hilo principal, como hace la interfaz) y analizar todas las secciones
    r = v.v_tramos.pres.analizar_imagen(tif, "", "20")
    assert r.ok, r.texto_errores()
    tid = r.datos["tramo"]["id"]
    ley["_resumen_tif"] = {"n_rois": r.datos["n_rois"], "con_eje": r.datos["con_eje"],
                           "advertencias": r.datos["advertencias"]}
    v.update()
    v.nb.select(v.v_tramos)
    v.update()
    cap("r03_tramo_creado.png", [], ["El tramo se creó solo; el ortomosaico, la escala y el eje ya están asignados."])
    v.analizar_secciones(tid)
    a = v.v_analisis
    h.esperar(v, lambda: not a.pres.ocupado and a.btn_analizar.instate(["!disabled"]), 180)
    v.update()
    h.esperar(v, lambda: a.visor._mini is not None, 90)
    a.visor.ajustar()
    v.update()
    cap("r04_resultados.png", [a.tabla, a.visor.lienzo, a.btn_analizar], [
        "Tabla de detecciones: tipo, progresiva, longitud, ancho y área de cada una.",
        "Visor: el eje (línea amarilla) y las detecciones, con marcos de color por tipo.",
        "Botón «Analizar»: vuelve a ejecutar si cambia parámetros."])
    if a.pres.detecciones:
        a.tabla.seleccionar(a.pres.detecciones[0]["id"], notificar=True)
        v.update()
        cap("r05_seleccion.png", [a.tabla, a.visor.lienzo], [
            "Al elegir una fila, el visor se centra y resalta esa detección.",
            "Detección resaltada sobre el pavimento: compárela con la imagen real."])

    # 4 · foto JPG
    if foto:
        r2 = v.v_tramos.pres.analizar_imagen(foto, "", "20")
        assert r2.ok, r2.texto_errores()
        ley["_resumen_jpg"] = {"n_rois": r2.datos["n_rois"], "con_eje": r2.datos["con_eje"],
                               "advertencias": r2.datos["advertencias"]}
        v.update()
        v.nb.select(v.v_tramos)
        v.update()
        cap("r06_foto_aviso.png", [], ["Con una foto de dron la escala es una ESTIMACIÓN: el recuadro «Ortomosaico» lo avisa."])
        v.nb.select(v.v_analisis)
        v.update()
        h.esperar(v, lambda: a.visor._mini is not None, 90)
        a.visor.ajustar()
        v.update()
        medir = buscar(a.visor, "Medir")
        cap("r07_herramienta_medir.png", [medir, a.visor.lienzo], [
            "Herramienta «Medir»: haga clic en dos puntos de una distancia conocida (por ejemplo, el ancho de un carril).",
            "El programa pregunta cuántos metros son y corrige la escala del tramo."])
    with open(os.path.join(salida, "leyendas.json"), "w", encoding="utf-8") as f:
        json.dump(ley, f, ensure_ascii=False, indent=1)
    v.cerrar()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
