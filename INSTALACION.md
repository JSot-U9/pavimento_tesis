# Instalación en Windows (y Linux)

Herramienta de apoyo a la tesis «Detección de deterioros en pavimentos flexibles con ortomosaicos RGB». Funciona sin
internet. Hay dos formas de instalarla: **desde el código** (recomendada mientras la tesis esté en desarrollo) o
**como programa empaquetado** (`.exe`, sin instalar Python).

## A. Desde el código (Python) — instalación automática

1. **Instale Python 3.12** (sirven 3.10 a 3.13) desde <https://www.python.org/downloads/>. En el instalador marque
   **«Add python.exe to PATH»** y deje marcado **«tcl/tk and IDLE»** (es Tkinter, la interfaz). Es lo único que hay que
   instalar a mano.
2. **Descomprima** el programa en una carpeta sin tildes, por ejemplo `C:\tesis\pavimento_tesis`.
3. Haga **doble clic en `instalar.bat`** (una sola vez, necesita internet). Busca un Python adecuado, crea un entorno propio
   (`.venv`), descarga **todas** las librerías de `requirements.txt` y al final ejecuta una comprobación que prueba de verdad
   que funcionan (lee un TIFF comprimido, crea un PDF y un Excel, abre la base de datos…).
4. **Para abrir el programa**: doble clic en `iniciar.bat`. Si aún no estaba instalado, lo instala primero.

En Linux/macOS: `./instalar.sh` y luego `./iniciar.sh` (Debian/Ubuntu: `sudo apt install python3-venv python3-tk` antes).

### Si falta una librería (no tiene que hacer nada especial)

El programa **comprueba sus librerías al abrir**. Si falta alguna muestra una ventana que dice cuál y para qué sirve, y con
**«Instalar ahora»** la descarga e instala sola (necesita internet) y reinicia el programa. Lo mismo ocurre si, al abrir un
ortomosaico, falta el componente para descomprimirlo (`imagecodecs`): el programa lo explica y ofrece instalarlo.

En cualquier momento: menú **Ayuda ▸ Comprobar instalación…** muestra qué hay instalado y qué falta, e instala lo que falta.

Desde la consola: `python main.py --comprobar` (o `--comprobar informe.txt` para guardar el resultado) imprime la lista y
termina con código 0 si todo funciona. Si le piden «el resultado de la comprobación», envíe ese texto.

### Instalación manual (equivale a `instalar.bat`)

```
cd C:\tesis\pavimento_tesis
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py --comprobar
python main.py
```
`pip install -r requirements-dev.txt` agrega lo necesario para ejecutar las pruebas (`python -m pytest -q`) y empaquetar.
Opcional: `pip install rasterio` (lectura GeoTIFF con GDAL); sin él se usa tifffile, que ya está incluido.

Para ver cómo funciona antes de usar sus datos: `tutorial.bat` (Windows) o `./tutorial.sh`, o el botón «Tutorial (F1)».
Es un tutorial guiado con datos de ejemplo y no toca su base de datos real.

## B. Programa empaquetado (`.exe`) con PyInstaller

**La forma más cómoda de que otra persona use el programa sin instalar nada.** Hay dos maneras de generarlo.

**B1. Automática en GitHub (recomendada).** El repositorio incluye `.github/workflows/exe-windows.yml`. En GitHub:
pestaña **Actions ▸ «Ejecutable de Windows» ▸ Run workflow**. Compila en un Windows limpio, ejecuta las pruebas, **comprueba el
`.exe`** (`pavimento_tesis.exe --comprobar`) y deja el resultado como artefacto descargable `pavimento_tesis_windows.zip`.
Si la comprobación falla, el flujo termina en rojo y no entrega un `.exe` roto.

**B2. A mano**, en un Windows con la instalación A funcionando:

```
.venv\Scripts\activate
pip install -r requirements-dev.txt
pyinstaller --noconfirm pavimento_tesis.spec
dist\pavimento_tesis\pavimento_tesis.exe --comprobar informe.txt
```

El resultado es la carpeta `dist\pavimento_tesis\`. **Cópiela entera** (no solo el `.exe`) a otro equipo y abra
`pavimento_tesis.exe`. No necesita Python en el equipo de destino.

> **Estado de esta verificación:** el `.spec` **se compiló en Linux** y el ejecutable resultante pasó `--comprobar` (incluida la
> lectura de un TIFF con compresión LZW) y abrió bajo pantalla virtual, pero **no se probó en Windows**: la primera ejecución del
> flujo de GitHub lo hará. Si el `.exe` falla al arrancar con «No module named …», agregue ese módulo a
> `ocultos` en `pavimento_tesis.spec`, o cambie `console=False` por `console=True` para ver el mensaje, y vuelva a
> empaquetar. Mientras tanto, la opción A es la que está probada.

## Dónde queda cada cosa

| Qué | Dónde |
|---|---|
| Base de datos | donde indique `--bd`; por defecto `datos\pavimento.db` dentro de la carpeta desde la que abre el programa (o la variable de entorno `PAVIMENTO_BD`) |
| Respaldos | carpeta `respaldos\` junto al archivo `.db` (copia diaria automática al abrir; se conservan las últimas 10) |
| Registro de errores | `%LOCALAPPDATA%\pavimento_tesis\logs\pavimento_tesis.log` (Linux: `~/.local/state/pavimento_tesis/logs`); cambie la carpeta con `--log-dir` o `PAVIMENTO_LOG_DIR` |
| Reportes y exportaciones | la carpeta que elija en la pestaña **Reportes** |

## Problemas frecuentes

| Mensaje o síntoma | Causa y solución |
|---|---|
| `ModuleNotFoundError: No module named 'tkinter'` | Reinstale Python marcando «tcl/tk and IDLE» (Linux: `sudo apt install python3-tk`). |
| `No module named 'xxx'` (cualquier librería) | Abra con `iniciar.bat` (usa el entorno `.venv` que tiene todo). Si abrió con otro Python, use Ayuda ▸ Comprobar instalación… o `pip install -r requirements.txt` con el entorno activado. |
| «No se pueden decodificar las teselas del TIFF… imagecodecs» | Falta el componente que descomprime el TIFF. El programa ofrece «Instalar ahora»; o `pip install imagecodecs`. |
| `instalar.bat` dice que no encuentra Python | Instale Python 3.12 marcando «Add python.exe to PATH» y «tcl/tk and IDLE». |
| pip dice «No matching distribution found» | Su Python es demasiado nuevo o antiguo para alguna librería: instale Python 3.12 y repita `instalar.bat` (borre antes la carpeta `.venv`). |
| «El archivo está abierto en otro programa» al generar un reporte | Cierre el Excel o el visor de PDF que tiene abierto el archivo anterior y vuelva a generar. |
| «Esquema más nuevo que el del programa» al abrir la BD | La base de datos la creó una versión más reciente del programa: actualice el programa o restaure un respaldo. |
| El programa no abre y no hay ventana | Revise el registro (ruta arriba) o ejecute `python main.py` desde la consola para ver el mensaje. |
| La ventana se ve muy pequeña/borrosa en pantallas de alta resolución | Clic derecho en `python.exe`/`pavimento_tesis.exe` → Propiedades → Compatibilidad → «Cambiar la configuración de PPP alto». |
