#!/bin/sh
# Instala el programa: crea un entorno propio (.venv) y descarga las librerias necesarias. Necesita internet.
cd "$(dirname "$0")" || exit 1
PY=""
for c in python3.12 python3.13 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c "import sys, tkinter; assert sys.version_info >= (3, 10)" >/dev/null 2>&1; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  echo "No se encontro Python 3.10 o superior con Tkinter."
  echo "Debian/Ubuntu: sudo apt install python3 python3-venv python3-tk   (macOS: brew install python-tk)"
  exit 1
fi
echo "Usando: $PY"
"$PY" -m venv .venv || { echo "No se pudo crear .venv (Debian/Ubuntu: sudo apt install python3-venv)"; exit 1; }
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt || { echo "La instalacion fallo: revise internet."; exit 1; }
.venv/bin/python main.py --comprobar && echo "Listo. Abra el programa con ./iniciar.sh"
