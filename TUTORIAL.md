# Tutorial

Este tutorial reemplaza al anterior (que exigía generar archivos con el prototipo). Tiene un **PDF con capturas**
(`Tutorial_con_capturas.pdf`, en esta carpeta) y esta versión en texto. Tres partes:

1. **Una imagen, un clic**: analizar una carretera con solo un archivo `.jpg` o `.tif`.
2. **Recorrido completo con el ejemplo**: tutorial guiado integrado en el programa (tecla **F1**).
3. **Con los tres tramos de la tesis**: lista de pasos.

> Los umbrales son **PROVISIONALES**. Lo que el programa detecta es una primera lectura, no una medida validada: para saber
> cuánto acierta hay que compararlo con la inspección de campo (partes 2 y 3).

## Parte 1 · Una imagen, un clic

Requisitos: el programa instalado (`INSTALACION.md`) y la imagen (`.tif/.tiff` o `.jpg/.jpeg`). Para un TIF comprimido sin
rasterio: `pip install imagecodecs`. Abra el programa con `python main.py` (dentro de la carpeta del programa).

1. Pestaña **Tramos** → botón **Analizar una imagen (JPG / TIF)…** (abajo a la izquierda).
2. Elija el archivo. Deje la escala vacía (un TIF la trae) y la sección en 20 m. Pulse **Preparar y analizar**.
   Solo se aceptan `.jpg`, `.jpeg`, `.tif` y `.tiff`.
3. El programa, solo: crea el tramo, **deduce el eje** de la vía a partir de la forma del mosaico, **corta la vía en secciones**
   (S001, S002…; cuadrícula si la imagen es un rectángulo completo) y **analiza todas**.
4. En **Análisis**: el visor muestra eje, secciones y detecciones; la tabla da tipo, progresiva, lado, longitud, ancho y área.
   Cada sección es una ejecución: cámbiela en el desplegable «Ejecución».
5. **Revise**: el eje (si va mal, «Dibujar eje» o importe uno), las detecciones (marcas viales, sombras, parches y vehículos
   pueden dar falsos positivos) y vuelva a pulsar «Analizar» si cambia algo. «ROI poligonal» delimita una zona a mano.
6. **Foto JPG**: la escala es una ESTIMACIÓN con la altura de vuelo (en las fotos recibidas daba 0.90 cm/px y la real rondaba
   1.7). Confírmela: herramienta **Medir** del visor → dos clics sobre algo de longitud conocida (p. ej. el ancho de un carril) →
   escriba los metros. Repita los análisis hechos antes.
7. Las secciones **no son inspección de campo**: tienen rol «sin_asignar» y tipo «sano» como marcador; no sirven para validar.

## Parte 2 · Recorrido completo con el ejemplo

Botón **Tutorial (F1)** (o menú Ayuda). Trabaja con una calzada sintética de 12 m (grieta transversal, longitudinal, piel de
cocodrilo, bache y un trozo sano) en una **base de datos de práctica**: sus datos reales no se tocan. Cada paso explica qué es,
qué hacer y qué debería ver; **Hacerlo por mí** lo ejecuta. Pasos: tramo → ortomosaico (0.5 cm/px) → eje → ROI de campo →
roles calibración/prueba → analizar → resultados → validar (VP/FP/FN/VN) → estadística → comparar métodos → reportes.
Con datos sintéticos no se puede concluir qué método es mejor: solo se comprueba que el flujo funciona.

## Parte 3 · Con los tres tramos de la tesis

Cada carretera tiene su propio `.tif`: **un tramo por archivo**. Para cada uno:

1. «Analizar una imagen (JPG / TIF)…» (parte 1); revise el eje.
2. Complete la ficha del tramo (progresivas ≈ 0+000 a 1+000 km, ancho de calzada, carriles).
3. Fichas de campo (pestaña **Fichas**): vuelo, condiciones ambientales, GCP, inspección y patologías.
4. ROI de campo (una por deterioro registrado, enlazada a su ficha): importe CSV/GeoJSON/GeoPackage o dibújelas.
5. Reparta las ROI en calibración y prueba (Análisis → ROI → «Asignar roles…»).
6. Analice y calibre los umbrales **solo** con las de calibración (con confirmación).
7. Valide con las de prueba (**Validación**) y vea la **Estadística** (sensibilidad, precisión, F1, concordancia, kappa e IC).
8. Compare métodos si hace falta y genere los reportes (**Reportes**); haga un respaldo antes de cerrar.

## Si algo no sale como se espera

| Síntoma | Qué hacer |
|---|---|
| Falta un decodificador al abrir un TIF | `pip install imagecodecs` (o rasterio) |
| «Formato no admitido» | Convierta a `.jpg` o `.tif` |
| No se pudo deducir el eje | La imagen es un rectángulo completo: dibuje o importe el eje |
| Medidas absurdas en una foto | Confirme la escala con «Medir» y repita los análisis |
| Muchas detecciones sobre marcas viales o fuera de la calzada | Límite conocido: delimite con «ROI poligonal» y revise a mano |
| Un error inesperado | El programa sigue abierto y sus datos están a salvo; adjunte el registro (ver `INSTALACION.md`) |
