@echo off
rem Abre el programa. Si todavia no esta instalado, ejecuta primero instalar.bat.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  call instalar.bat
  if errorlevel 1 exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" main.py %*
