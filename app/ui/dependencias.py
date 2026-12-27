# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/ui/dependencias.py
# QUÉ HACE: Reacción de la interfaz cuando una operación falla porque falta una librería.
# USA     : entorno.py, entorno_gui.py
# LO USAN : ui/ventana_principal.py, ui/vista_tramos.py, tests/test_ui_entorno.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
dependencias.py (ui)
====================
Qué hace la interfaz cuando una operación falla porque FALTA UNA LIBRERÍA de Python (p. ej. imagecodecs al abrir un
GeoTIFF comprimido): explica qué falta, ofrece instalarla desde el propio programa y, si se instaló, ofrece reiniciar.
"""
from tkinter import messagebox

from app import entorno, entorno_gui


# ▸ FUNCIÓN: Ofrece instalarla si el resultado indica que falta.
def gestionar(padre, resultado, titulo="Falta una librería") -> bool:
    """Si `resultado` (Resultado de un presentador) falló por librerías faltantes, ofrece instalarlas.

    Devuelve True si el caso quedó atendido (instaló, canceló o reinició) y la vista NO debe mostrar otro error;
    False si el fallo no era por una librería y la vista debe seguir con su manejo normal."""
    modulos = getattr(resultado, "modulos_faltantes", ())
    if resultado.ok or not modulos:
        return False
    deps = []
    for m in modulos:
        d = entorno.dependencia_de_modulo(m)
        if d is not None and d not in deps:
            deps.append(d)
    if not deps:
        return False
    razon = resultado.texto_errores() + "\n\n¿Quiere instalarla ahora? (necesita internet)"
    estado = entorno_gui.ofrecer_instalar(padre, deps, razon)
    if estado == "instalado":
        if entorno_gui.preguntar_reinicio(padre):
            reiniciar(padre)
        else:
            messagebox.showinfo(titulo, "Cuando reinicie el programa podrá repetir la operación.", parent=padre)
    elif estado == "fallo":
        messagebox.showerror(titulo, "No se pudo instalar automáticamente.\nInstálela a mano con:\n  " +
                             entorno.comando_manual(entorno.paquetes_pip(deps)), parent=padre)
    return True


# ▸ FUNCIÓN: Abre una copia nueva del programa y cierra la actual.
def reiniciar(padre):
    """Abre una copia nueva del programa y cierra la ventana actual."""
    entorno.reiniciar()
    ventana = padre.winfo_toplevel()
    cerrar = getattr(ventana, "cerrar", None)
    (cerrar or ventana.destroy)()
