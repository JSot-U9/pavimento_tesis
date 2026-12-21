#!/bin/sh
# Abre el programa. Si todavia no esta instalado, ejecuta primero ./instalar.sh
cd "$(dirname "$0")" || exit 1
[ -x .venv/bin/python ] || ./instalar.sh || exit 1
exec .venv/bin/python main.py "$@"
