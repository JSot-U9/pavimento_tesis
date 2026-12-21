# Manual de usuario (breve)

Herramienta de apoyo a la tesis **«Metodología para la detección de deterioros y fallas estructurales en pavimentos
flexibles de zonas altoandinas mediante bandas RGB y procesamiento en Python»** (UNSAAC, 2026). Para instalarla vea
`INSTALACION.md`.

> **Dos reglas que conviene recordar**
> 1. La **severidad oficial** es la de la ficha de campo. La «severidad (ORIENTATIVA)» del programa solo sirve de apoyo.
> 2. Mientras los umbrales del motor no se calibren con ortomosaicos **reales**, todo resultado sale marcado
>    **PROVISIONAL**. No lo cite como evidencia final.

Los tres tramos de la tesis (≈ 1.2 km cada uno) se registran con los códigos **T1, T2 y T3**.

## Si es la primera vez: use el tutorial

Botón **Tutorial (F1)** arriba a la derecha (o la tecla F1, o el menú **Ayuda ▸ Tutorial guiado…**; también `tutorial.bat` en Windows
y `./tutorial.sh` en Linux/macOS). Si abre el programa con la base de datos vacía, se lo ofrece solo. Un panel a la derecha le explica cada paso
con un ejemplo sintético y puede hacerlo por usted con **«Hacerlo por mí»**. Usa una base de datos de práctica: sus datos reales no
se tocan; **«Salir del tutorial»** vuelve a ellos. Cuando termine, cree su propio tramo con los pasos de abajo o, más rápido, con «Analizar una imagen (JPG / TIF)…» (ver *Un solo archivo*). Hay una guía completa con capturas en `Tutorial_con_capturas.pdf` y en `TUTORIAL.md`.

## El flujo completo

```
1 Tramo ─► 2 Ortomosaico ─► 3 Eje de vía ─► 4 ROI ─► 5 Fichas ─► 6 Análisis ─► 7 Validación ─► 8 Métodos ─► 9 Reportes
```
Arriba de la ventana está el **tramo activo**: todas las pestañas trabajan con el tramo elegido.

### 1 · Tramo (pestaña *Tramos*)
1. **Nuevo** → complete la Ficha 1 (código `T1`, vía, ubicación, progresivas, ancho de calzada…). Los errores se
   muestran **todos juntos**, junto al campo correspondiente.
2. **Guardar**. Repita para T2 y T3.

### 2 · Ortomosaico (pestaña *Tramos*)
1. Con el tramo elegido: **Asignar ortomosaico…** y elija el archivo (GeoTIFF, PNG o JPG).
2. Si el archivo no trae la resolución, el programa la pide (**GSD en cm/píxel**). Si no está georreferenciado
   verá un aviso: podrá trabajar, pero **no podrá exportar a QGIS con coordenadas del mapa**.
3. El programa nunca carga el ortomosaico entero: dibuja una miniatura y lee solo lo que se ve.

#### Ortomosaicos GeoTIFF grandes (corredor de una carretera)
- Un GeoTIFF se lee por teselas (nunca entero), con `rasterio` o, si no está instalado, con `tifffile` + `imagecodecs`
  (`pip install imagecodecs`). Sin ninguno de los dos, un mosaico de más de 120 Mpx se rechaza con instrucciones.
- Las zonas sin datos (canal alfa o negro puro) se ignoran, y se excluye un margen de 30 cm junto a su borde: los
  mosaicos de fotogrametría traen ahí una franja clara que se confundía con baches (`borde_nodata_m`).
- **Eje automático**: si el mosaico es solo el corredor de la vía, el botón *Generar automático (forma del mosaico)* de
  *Tramos › Eje de vía* traza la línea media en unos segundos, de izquierda a derecha de la imagen. Sin eje, en una vía
  con curvas no se puede clasificar grietas longitudinales/transversales. Revíselo en el visor.
- Una vía de ~1 km a 1.5 cm/px ocupa unos 66 000 px de largo; el análisis procesa teselas y tarda del orden de segundos
  por cada 100 Mpx de mosaico con datos.

#### Fotos de dron (JPG de DJI) y escala
Una foto de dron no trae los cm/píxel como un GeoTIFF. Si deja el GSD vacío, el programa lo **estima** con los metadatos
de la foto (altura de vuelo / distancia focal en píxeles) y se lo advierte. **Esa estimación puede estar muy lejos de la
realidad**: DJI mide la altura desde el punto de despegue, no desde la calzada. En las fotos de prueba (vía en ladera,
Cusco) da 0.90 cm/px, pero un auto de 4.4 m mide ~255 px, es decir ~1.7 cm/px. Antes de analizar:
1. En *Análisis*, herramienta **Medir**: clic en los dos extremos de algo de tamaño conocido (largo de un auto, ancho de
   carril, separación de marcas) y escriba la distancia real en metros. El programa fija el GSD y avisa si ya había análisis.
2. Si trabaja con un ortomosaico generado por fotogrametría, use el GSD que informa ese programa (usa el modelo del terreno).
A 1.5-2 cm/px **no se ven grietas de 1-3 mm**: solo grietas gruesas, piel de cocodrilo y baches. Las áreas y longitudes sí
son medibles, el ancho de grieta no es fiable.

### 3 · Eje de vía (pestaña *Tramos* o el visor)
El eje es una polilínea a lo largo de la calzada; de él salen la **progresiva**, el **lado de la vía** y el ángulo con el
que se decide si una grieta es longitudinal o transversal.
- **Importar** desde CSV, GeoJSON o GeoPackage (de QGIS), o
- **Dibujar** en el visor (pestaña *Análisis* → herramienta *Dibujar eje*): clic = vértice, doble clic o Enter =
  terminar, Retroceso = quitar el último, Esc = cancelar.

### 4 · ROI (pestaña *Análisis*, panel ROI)
Una **ROI** es un rectángulo del ortomosaico donde el campo registró algo (o nada: tipo `sano`).
1. **Importar** las ROI desde la capa de QGIS (CSV/GeoJSON/GPKG) — hay **vista previa** con errores y advertencias antes de
   confirmar — o dibujarlas con *Dibujar ROI*.
   En una vía con curvas use **ROI poligonal** (clic en cada vértice, Enter para cerrar): solo se analiza dentro del polígono
   y el área de la ROI es la del polígono.
   En ortofotos reales el programa excluye solo, dentro de la ROI, lo que **no es asfalto**: lo coloreado (vehículos de color,
   techos, suelo, líneas amarillas), lo muy claro (marcas blancas, vehículos blancos) y lo muy oscuro (sombras, neumáticos),
   con un margen alrededor. Se controla con los parámetros `calzada_*` (*Parámetros…*) y `calzada_auto = 0` lo desactiva.
   Además se descartan los trazos de más de 12 m casi rectos (cables, sombras de cables, juntas), que no son grietas.
   Límites: la cuneta o acera de concreto gris pasa como calzada (dibuje la ROI sobre el carril) y la sombra tenue de un
   cable de pocos píxeles puede seguir saliendo; revise esas detecciones en *Validación*.
2. Asigne el **rol**: *calibración* (se usan para ajustar los umbrales) o *prueba* (las únicas que cuentan en la
   validación). **Que no se solapen una de calibración con una de prueba**: el programa lo detecta y bloquea la validación.
   «Asignar roles» reparte automáticamente (estratificado y reproducible).

### 5 · Fichas (pestaña *Fichas*)
Vuelos UAV (F5), condiciones ambientales (F8), GCP (F9), inspecciones y **patologías** (F2) con su **severidad** (F3) y
**medidas de campo** (F4; el ancho siempre en **mm**). Vincule cada patología a su ROI. Estos datos son la referencia
contra la que se valida y aparecen en el reporte.

### 6 · Análisis (pestaña *Análisis*)
1. Elija el alcance: **ROI** seleccionada, **todas las ROI de un rol**, la **ventana** visible o el **tramo** entero.
2. **Analizar**. Corre en segundo plano: hay barra de progreso y **Cancelar**.
3. Resultados: tabla de detecciones, resumen por tipo y medidas de la detección elegida. Si los parámetros siguen sin
   calibrar, todo dice **PROVISIONAL**.

### 7 · Validación y estadística (pestañas *Validación* y *Estadística*)
1. **Validación → Validar y guardar**: compara lo detectado con el campo en las ROI de **prueba**. Para cada ROI y cada
   tipo resulta **una** de: VP (detectó y había), FP (detectó y no había), FN (no detectó y había), VN (ni había ni detectó).
   Los **FP y FN se registran** (se guardan por ROI y tipo).
2. **Calibración** (opcional, solo con las ROI de calibración): propone umbrales y muestra el *antes/después*.
   **No se guarda nada hasta que usted confirma**; después valide de nuevo con las ROI de prueba.
3. **Estadística**: sensibilidad, especificidad, precisión y concordancia (%) con **intervalo de Wilson al 95 %**;
   **kappa** (mínimo aceptable 0.60); error de las medidas contra la Ficha 4; Tablas 2-4; comparación descriptiva entre
   tramos. Un valor **n/d** significa «no hay casos para calcularlo» (nunca 0). Con **n < 5** el intervalo no es fiable.
   Las pruebas avanzadas (McNemar, Bland-Altman, correlaciones…) están ocultas; se muestran con la casilla de arriba.

### 8 · Comparar métodos (pestaña *Métodos*)
1. Asigne el rol **prueba** a las ROI con referencia de campo (pestaña *Análisis*) y cargue su ficha/referencia.
2. En *Métodos* deje A = `actual` y B = `sun` y pulse **Analizar y validar con ambos**: se analizan las mismas ROI con los mismos parámetros y se validan.
   Puede **Cancelar**; lo ya hecho queda guardado. **Comparar lo ya validado** no vuelve a analizar.
3. Lea las tablas (métricas por método y tipo; tiempo y RAM) y la **conclusión**, que solo repite cifras calculadas. `sun` detecta únicamente grietas
   lineales, por eso se compara en longitudinal y transversal.
4. Con pocas unidades (< 10) la prueba McNemar no permite concluir; el texto lo avisa. Todo sale **PROVISIONAL** hasta calibrar con T1–T3.
5. En *Reportes* los PDF/Excel incluyen la comparación cuando ambos métodos están validados.

### 9 · Reportes (pestaña *Reportes*)
**Reporte del tramo activo**
1. Marque los formatos: **PDF** (informe completo), **Excel** (una hoja por tabla, con filtros) y/o **CSV** (detecciones y
   validación). Escriba, si quiere, título, autor e institución para la portada.
2. Elija la **carpeta de destino**.
3. **Vista previa…** muestra qué ejecuciones se usan, cuántas detecciones hay, las **conclusiones** (solo cifras
   calculadas) y las advertencias. Si no hay validación, el reporte lo dice y **no emite conclusiones de desempeño**.
4. **Generar**. Al terminar aparecen los archivos; doble clic para abrirlos.

Detalles útiles:
- **Los falsos positivos no entran al conteo** de las Tablas 2-4 (casilla activa por defecto), pero **siguen registrados**:
  en el Excel/CSV de detecciones la columna «Incluida en el conteo» dice *No* y «Estado de validación» dice *FP*.
- **CSV para Excel en español**: marque la casilla para usar «;» como separador y la coma como decimal. Los CSV llevan
  codificación UTF-8 con BOM (las tildes se ven bien en Excel).
- Si un archivo no se puede escribir porque está **abierto en Excel o en el visor de PDF**, el programa lo dice y
  genera los demás; cierre el archivo y vuelva a generar.

**Exportar a QGIS**
1. Elija **GeoPackage** (un archivo con tres capas) o **GeoJSON** (un archivo por capa) y las capas: **detecciones**, **ROI**,
   **eje de vía**.
2. **Exportar…** El archivo queda en el **CRS del ortomosaico** (o en WGS84 si lo pide) y se verifica volviéndolo a leer.
3. En QGIS: *Capa → Añadir capa → Añadir capa vectorial*. Los atributos incluyen tipo, longitud, ancho, área, % de área
   afectada, progresiva, lado, severidad (ORIENTATIVA), estado de validación y si entra al conteo.
4. Sin georreferenciación no se exporta (se explica por qué). La opción «coordenadas de imagen» genera las capas en píxeles
   (con y invertida), que **no se superponen** a otras capas en QGIS.

**Respaldo de la base de datos**
- Se crea una **copia automática diaria** al abrir el programa (carpeta `respaldos` junto a la base de datos; se conservan las
  últimas 10). **Crear respaldo ahora** hace una copia manual; **Guardar copia en…** la escribe donde usted elija
  (por ejemplo, un pendrive).
- **Restaurar**: elija el respaldo y confirme. Antes de reemplazar, el programa guarda una copia de la base actual
  (`…_antes_de_restaurar.db`), así que nada se pierde.
- Haga una copia a otro disco **antes de cada salida a campo o de la entrega de resultados**.

## Si algo falla
- **Falta una librería** (mensaje «No se pueden decodificar las teselas…», «Falta una librería…»): el programa ofrece **instalarla solo**; también en **Ayuda ▸ Comprobar instalación…**. Detalles en `INSTALACION.md`.
- Los mensajes dicen **qué pasó y qué hacer** (archivo abierto en otro programa, disco lleno, memoria insuficiente…).
- Los detalles técnicos quedan en el **archivo de registro** (ruta en `INSTALACION.md`); adjúntelo si pide ayuda.
- El programa sigue abierto después de un error; sus datos guardados están en la base de datos y en `respaldos`.

## Glosario mínimo
| Término | Significado |
|---|---|
| ROI | región de interés (rectángulo) en el ortomosaico |
| Rol *calibración* / *prueba* | ROI para ajustar umbrales / ROI para medir el desempeño |
| VP, FP, FN, VN | verdadero positivo, falso positivo, falso negativo, verdadero negativo |
| Concordancia (%) | (VP + VN) / total × 100 |
| Kappa | acuerdo entre campo y programa descontando el azar (≥ 0.60 = aceptable) |
| IC de Wilson | intervalo de confianza al 95 % de una proporción |
| PROVISIONAL | calculado con umbrales aún no calibrados con datos reales |
| GSD | tamaño del píxel en el terreno (cm/píxel) |

## Un solo archivo: analizar una imagen JPG o TIF

Pestaña **Tramos → «Analizar una imagen (JPG / TIF)…»**. Solo se necesita la imagen (`.jpg`, `.jpeg`, `.tif`, `.tiff`); no hacen falta CSV de ROI, eje, GCP ni fichas.

1. Elija el archivo. Opcional: escala en cm/px (vacío = la del GeoTIFF o la estimada de los metadatos del dron) y longitud de sección (20 m por defecto).
2. El programa crea el tramo, deduce el eje si la imagen es un corredor de vía (zonas sin datos alrededor) y corta la vía en secciones poligonales (`S001…`). Si la imagen es un rectángulo completo (foto de dron) la divide en cuadrícula.
3. Analiza todas las secciones y abre la pestaña Análisis con los resultados.

Límites: las secciones son ROI con tipo marcador «sano» y rol «sin_asignar» (sin verificación de campo; no sirven para validar hasta que se revisen). En un JPG sin georreferencia la escala es estimada: calíbrela con la herramienta Medir. Los demás flujos (CSV, GeoJSON…) siguen disponibles.
