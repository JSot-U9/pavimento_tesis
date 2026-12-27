# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/entorno_gui.py
# QUÉ HACE: Ventanas (Tkinter) que avisan de librerías faltantes y ofrecen instalarlas.
# USA     : entorno.py
# LO USAN : ui/dependencias.py, ui/ventana_principal.py, main.py, tests/test_ui_entorno.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
entorno_gui.py
==============
Ventanas (Tkinter, biblioteca estándar) para avisar de librerías faltantes y OFRECER instalarlas.

    asegurar_arranque()                 al abrir el programa: si falta algo obligatorio, ofrece instalarlo y reiniciar.
                                        Devuelve True si se puede continuar.
    ofrecer_instalar(padre, deps, razon)   desde dentro del programa (p. ej. falta imagecodecs al abrir un TIF).
                                        Devuelve "instalado" | "cancelado" | "fallo".
    mostrar_estado(padre)               Ayuda ▸ «Comprobar instalación…»: tabla con lo instalado y lo que falta.

Solo usa la biblioteca estándar y `app.entorno`: debe poder abrirse aunque numpy, cv2, etc. no estén instalados.
"""
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional, Sequence

from app import entorno


class _DialogoInstalacion:
    """Ventana modal con texto explicativo, registro de pip y botones Instalar / Cerrar."""

    def __init__(self, padre, titulo: str, explicacion: str, deps: Sequence[entorno.Dependencia]):
        self.deps = list(deps)
        self.resultado = "cancelado"
        self._hilo = None
        self._cola = []
        self.win = tk.Toplevel(padre) if padre is not None else tk.Tk()
        self.win.title(titulo)
        self.win.geometry("640x430")
        if padre is not None:
            self.win.transient(padre)
        ttk.Label(self.win, text=explicacion, wraplength=600, justify="left").pack(anchor="w", padx=14, pady=(14, 6))
        lista = "\n".join(f"  • {d.paquete}: {d.para_que}" for d in self.deps)
        ttk.Label(self.win, text=lista, justify="left").pack(anchor="w", padx=14)
        self.texto = tk.Text(self.win, height=11, state="disabled", wrap="none", background="#f6f6f6",
                             font=("Consolas" if sys.platform.startswith("win") else "monospace", 9))
        self.texto.pack(fill="both", expand=True, padx=14, pady=10)
        pie = ttk.Frame(self.win)
        pie.pack(fill="x", padx=14, pady=(0, 12))
        self.estado = ttk.Label(pie, text="La instalación necesita conexión a internet (unos minutos).")
        self.estado.pack(side="left")
        self.btn_cerrar = ttk.Button(pie, text="Cerrar", command=self._cerrar)
        self.btn_cerrar.pack(side="right")
        self.btn_instalar = ttk.Button(pie, text="Instalar ahora", command=self._instalar)
        self.btn_instalar.pack(side="right", padx=6)
        self.win.protocol("WM_DELETE_WINDOW", self._cerrar)

    def _escribir(self, linea: str):
        self.texto.configure(state="normal")
        self.texto.insert("end", linea + "\n")
        self.texto.see("end")
        self.texto.configure(state="disabled")

    def _instalar(self):
        self.btn_instalar.configure(state="disabled")
        self.btn_cerrar.configure(state="disabled")
        self.estado.configure(text="Instalando… no cierre esta ventana.")
        paquetes = entorno.paquetes_pip(self.deps)
        resumen = {}

        def trabajo():
            resumen["ok"], resumen["texto"] = entorno.instalar(paquetes, salida=self._cola.append)

        self._hilo = threading.Thread(target=trabajo, daemon=True)
        self._hilo.start()
        self._vigilar(resumen)

    def _vigilar(self, resumen):
        while self._cola:
            self._escribir(self._cola.pop(0))
        if self._hilo.is_alive():
            self.win.after(150, self._vigilar, resumen)
            return
        self.btn_cerrar.configure(state="normal")
        if resumen.get("ok"):
            self.resultado = "instalado"
            self.estado.configure(text="Instalación completada.")
            self._escribir("\nListo. Cierre esta ventana para continuar.")
        else:
            self.resultado = "fallo"
            self.estado.configure(text="No se pudo instalar.")
            self._escribir("\n" + resumen.get("texto", "Error desconocido"))
            self.btn_instalar.configure(state="normal", text="Reintentar")

    def _cerrar(self):
        self.win.destroy()

    def mostrar(self) -> str:
        if isinstance(self.win, tk.Toplevel):
            self.win.grab_set()
            self.win.wait_window()
        else:
            self.win.mainloop()
        return self.resultado


# ▸ FUNCIÓN: Muestra la ventana de instalación con el registro de pip.
def ofrecer_instalar(padre, deps: Sequence[entorno.Dependencia], razon: str) -> str:
    """Muestra la ventana de instalación (ver módulo). `padre` es la ventana principal."""
    if entorno.es_congelado():
        messagebox.showerror("Falta un componente",
                             razon + "\n\nEste programa está empaquetado y no puede instalar librerías: descargue "
                                     "de nuevo el paquete completo.", parent=padre)
        return "fallo"
    return _DialogoInstalacion(padre, "Instalar componentes que faltan", razon, deps).mostrar()


def preguntar_reinicio(padre) -> bool:
    """Tras instalar con el programa abierto: algunas librerías solo se cargan al arrancar."""
    return messagebox.askyesno("Reiniciar el programa",
                               "Se instaló lo que faltaba. Para usarlo hay que reiniciar el programa.\n\n"
                               "Se cerrará esta ventana y se abrirá de nuevo (su trabajo ya está guardado).\n"
                               "¿Reiniciar ahora?", parent=padre)


# ▸ FUNCIÓN: Tabla de dependencias del menú Ayuda.
def mostrar_estado(padre, al_reiniciar=None) -> None:
    """Ayuda ▸ Comprobar instalación: tabla de dependencias y botón para instalar lo que falta."""
    win = tk.Toplevel(padre)
    win.title("Comprobar instalación")
    win.geometry("760x470")
    win.transient(padre)
    ttk.Label(win, text=f"Python {sys.version.split()[0]} · Tkinter: "
                        f"{'sí' if entorno.tkinter_disponible() else 'NO'}", padding=(12, 10, 12, 4)).pack(anchor="w")
    tabla = ttk.Treeview(win, columns=("paquete", "version", "estado", "uso"), show="headings", height=13)
    for c, t, w in (("paquete", "Paquete", 150), ("version", "Versión", 90), ("estado", "Estado", 130), ("uso", "Para qué", 360)):
        tabla.heading(c, text=t)
        tabla.column(c, width=w, anchor="w")
    tabla.tag_configure("falta", foreground="#b00020")
    tabla.pack(fill="both", expand=True, padx=12, pady=4)
    pie = ttk.Frame(win, padding=12)
    pie.pack(fill="x")
    msg = ttk.Label(pie, text="")
    msg.pack(side="left")
    btn = ttk.Button(pie, text="Instalar lo que falta")

    def llenar():
        tabla.delete(*tabla.get_children())
        hay = False
        for e in entorno.estado():
            d = e.dep
            if e.ok:
                est, tag = "Instalada", ""
            elif d.obligatoria:
                est, tag, hay = "FALTA" if not e.instalada else "Desactualizada", "falta", True
            else:
                est, tag = "No instalada (opcional)", ""
            tabla.insert("", "end", values=(d.paquete, e.version or "—", est, d.para_que), tags=(tag,))
        msg.configure(text="Todo lo obligatorio está instalado." if not hay else "Faltan componentes obligatorios.")
        btn.configure(state="normal" if hay else "disabled")

    def instalar():
        deps = entorno.faltantes()
        if deps and ofrecer_instalar(win, deps, "Estos componentes son necesarios para el programa.") == "instalado":
            llenar()
            if al_reiniciar and preguntar_reinicio(win):
                win.destroy()
                al_reiniciar()

    btn.configure(command=instalar)
    btn.pack(side="right")
    ttk.Button(pie, text="Cerrar", command=win.destroy).pack(side="right", padx=6)
    llenar()


# ▸ FUNCIÓN: Primera verificación de main.py: True si el programa puede continuar.
def asegurar_arranque() -> bool:
    """Se llama al inicio de main.py. True = se puede seguir; False = el usuario canceló o no se pudo."""
    if entorno.es_congelado():                    # el .exe lleva todo dentro; si algo faltara lo detecta --comprobar en CI
        return True
    falta = entorno.faltantes()
    if not falta:
        return True
    paquetes = entorno.paquetes_pip(falta)
    lista = ", ".join(d.paquete for d in falta)
    print(f"Faltan librerías de Python: {lista}", file=sys.stderr)
    if not entorno.tkinter_disponible():
        print("Instálelas con:\n  " + entorno.comando_manual(paquetes) +
              "\n(y reinstale Python con Tkinter: ver INSTALACION.md)", file=sys.stderr)
        return False
    if entorno.es_congelado():
        _aviso("Instalación incompleta", "Faltan componentes dentro del programa empaquetado (" + lista +
               ").\nDescargue de nuevo el paquete completo.")
        return False
    explicacion = ("Al programa le faltan librerías de Python para funcionar. Es normal la primera vez en un equipo "
                   "nuevo. Pulse «Instalar ahora» y se instalarán solas (necesita internet).")
    dlg = _DialogoInstalacion(None, "Falta instalar componentes", explicacion, falta)
    resultado = dlg.mostrar()
    if resultado != "instalado":
        print("Instalación no completada. Comando manual:\n  " + entorno.comando_manual(paquetes), file=sys.stderr)
        return False
    if entorno.faltantes():                       # p. ej. instalada, pero aún no importable en este proceso
        entorno.reiniciar()
        return False
    return True


def _aviso(titulo, texto):
    try:
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror(titulo, texto)
        r.destroy()
    except Exception:                                                  # noqa: BLE001
        pass
