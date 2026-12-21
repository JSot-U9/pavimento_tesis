@echo off
rem Instala el programa: crea un entorno propio (.venv) y descarga las librerias necesarias. Necesita internet.
rem Ejecutelo UNA vez (doble clic). Despues use iniciar.bat.
cd /d "%~dp0"
set PY=
for %%V in (3.12 3.13 3.11 3.10) do (
  if not defined PY (
    py -%%V -c "import tkinter" >nul 2>&1 && set "PY=py -%%V"
  )
)
if not defined PY (
  python -c "import sys, tkinter; assert sys.version_info >= (3, 10)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo.
  echo No se encontro Python 3.10 o superior con Tkinter.
  echo Instale Python 3.12 desde https://www.python.org/downloads/ marcando
  echo   "Add python.exe to PATH"  y  "tcl/tk and IDLE"
  echo y vuelva a ejecutar este archivo.
  start "" https://www.python.org/downloads/
  pause
  exit /b 1
)
echo Usando: %PY%
%PY% -m venv .venv
if errorlevel 1 ( echo No se pudo crear el entorno .venv & pause & exit /b 1 )
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo La instalacion fallo. Revise la conexion a internet y vuelva a ejecutar instalar.bat.
  echo Si usa un Python muy nuevo, instale Python 3.12 e intente de nuevo.
  pause
  exit /b 1
)
echo.
echo Comprobando la instalacion...
".venv\Scripts\python.exe" main.py --comprobar
if errorlevel 1 ( echo Hay problemas: copie el texto de arriba y envielo a quien le dio el programa. & pause & exit /b 1 )
echo.
echo Listo. Abra el programa con iniciar.bat
pause
