# Guía de arquitectura

Documento para quien va a **mantener o ampliar** el programa de detección de deterioros en pavimentos flexibles (RGB).
Describe cómo está organizado el código, qué hace cada parte, cómo circulan los datos y qué reglas no deben romperse.
Para el uso del programa vea `MANUAL.md`; para instalarlo, `INSTALACION.md`; para recalibración y decisiones abiertas,
`CHECKLIST_TESIS.md`.

## Índice

1. [Visión general](#1-visión-general)
2. [Reglas de arquitectura](#2-reglas-de-arquitectura)
3. [Arranque de la aplicación](#3-arranque-de-la-aplicación)
4. [Núcleo de visión](#4-núcleo-de-visión)
5. [Métodos de detección](#5-métodos-de-detección)
6. [Parámetros y reproducibilidad](#6-parámetros-y-reproducibilidad)
7. [Modelo de datos](#7-modelo-de-datos)
8. [Capa de lógica](#8-capa-de-lógica)
9. [Interfaz y segundo plano](#9-interfaz-y-segundo-plano)
10. [Validación, calibración y estadística](#10-validación-calibración-y-estadística)
11. [Reportes, exportación y respaldo](#11-reportes-exportación-y-respaldo)
12. [Tutorial](#12-tutorial)
13. [Dependencias y empaquetado](#13-dependencias-y-empaquetado)
14. [Cómo extender el programa](#14-cómo-extender-el-programa)
15. [Decisiones de diseño](#15-decisiones-de-diseño)
16. [Limitaciones conocidas](#16-limitaciones-conocidas)

---

## 1. Visión general

Aplicación de escritorio en Python (Tkinter/ttk, SQLAlchemy sobre SQLite, OpenCV, NumPy, SciPy, scikit-image) que
analiza ortomosaicos o fotografías RGB de una vía, mide los deterioros encontrados y los contrasta con la inspección
de campo. No tiene inicio de sesión: es monousuario y los datos son locales.

```mermaid
flowchart TD
    V["Vistas Tk<br/>app/ui/vista_*.py"] --> P["Presentadores sin Tk<br/>app/ui/presentadores/"]
    P --> L["Lógica<br/>app/logica_*.py"]
    V --> L
    L --> D["Datos<br/>modelos.py · basedatos.py"]
    D --> S[("SQLite")]
    L --> N["Núcleo de visión<br/>app/nucleo/"]
    N --> I[("Imagen JPG / TIF")]
    P --> T["tareas.py<br/>hilo de trabajo"]
    T --> L
```

| Ubicación | Contenido |
|---|---|
| `main.py` | Punto de entrada y opciones de línea de órdenes |
| `app/nucleo/` | Procesamiento de imagen puro: sin base de datos ni interfaz |
| `app/logica_*.py` | Casos de uso: validan, leen y escriben la BD, preparan trabajos para el núcleo |
| `app/modelos.py`, `app/basedatos.py` | Esquema y sesiones |
| `app/ui/` | Ventana, pestañas, visor y presentadores |
| `scripts/` | Generación del ejemplo, capturas, PDF del tutorial, comparación de rendimiento |
| `tests/` | Pruebas con pytest |

**Convenciones.** Código y comentarios en español. Las coordenadas de imagen son píxeles del ortomosaico, con origen
arriba a la izquierda e `y` hacia abajo. Las distancias se calculan en metros a partir del GSD
(`gsd_m = gsd_cm / 100`). Los rectángulos se expresan como `(x0, y0, x1, y1)`.

## 2. Reglas de arquitectura

| Regla | Motivo | ¿Comprobada por `tests/test_ui_capas.py`? |
|---|---|---|
| `app/ui/` no importa `modelos`, `basedatos` ni `sqlalchemy`, y no usa `nueva_sesion` | La interfaz no conoce el esquema | Sí |
| Los presentadores, `visor_modelo.py` e `imagen_visor.py` no importan Tk | Se prueban sin pantalla | Sí |
| El núcleo no importa `app.ui` ni `app.tareas`; `logica_*` no importa `app.ui` | Dependencias en un solo sentido | Sí |
| El núcleo no importa la BD ni `logica_*` | Puede ejecutarse aislado y en un hilo | No (se cumple hoy, pero la prueba no lo vigila) |
| El hilo de trabajo no toca la BD ni Tk | SQLite y Tk no se comparten entre hilos | No (por diseño) |
| Solo `logica_*` abre sesiones y las sesiones no se anidan | SQLite en memoria comparte la conexión | No (por convención) |
| Nunca se carga el ortomosaico completo si el lector permite leer por partes | La memoria no debe crecer con la longitud de la vía | Pruebas de memoria aparte |

## 3. Arranque de la aplicación

`main.py` sigue este orden, pensado para poder avisar de librerías faltantes antes de importarlas:

1. Lee los argumentos. `--comprobar [ARCHIVO]` verifica las librerías y termina sin abrir ventanas.
2. Comprueba la versión de Python y la presencia de Tkinter.
3. `entorno_gui.asegurar_arranque()`: si falta una librería, ofrece instalarla y reinicia.
4. `registro.configurar()`: abre el archivo de registro rotativo.
5. `basedatos.inicializar(ruta)`: crea o abre la BD, verifica `PRAGMA user_version` y siembra el catálogo.
6. `logica_respaldo.respaldo_automatico()`: copia diaria.
7. Crea `VentanaPrincipal` y ofrece el tutorial si la BD está vacía.

| Opción | Efecto |
|---|---|
| `--bd RUTA` | Archivo SQLite. Prioridad: `--bd`, variable `PAVIMENTO_BD`, `./datos/pavimento.db` |
| `--log-dir CARPETA`, `--verbose` | Destino y nivel del registro |
| `--tutorial` | Abre el tutorial sobre una BD de práctica |
| `--comprobar [ARCHIVO]` | Autoprueba del entorno |

## 4. Núcleo de visión

### 4.1 Módulos

| Módulo | Responsabilidad |
|---|---|
| `pipeline.py` | `analizar_region()`: teselado, progreso, cancelación, fusión y registro de métodos |
| `lectura.py` | Lectores por ventanas con interfaz común y `abrir()` |
| `geo.py` | Transformación afín píxel ↔ coordenadas (convención GDAL) |
| `eje_via.py` | `EjeVia`: polilínea del eje; ángulo local, progresiva, lado y distancia lateral |
| `eje_automatico.py` | Deduce el eje a partir de la forma de los datos del mosaico |
| `calidad.py` | Máscara de píxeles válidos y calidad de imagen acumulada por tesela |
| `calzada.py` | Máscara automática de asfalto y `MascaraPoligono` |
| `preprocesado.py` | Normalización de iluminación, desviación absoluta mediana (MAD), utilidades |
| `grietas.py` | Segmentación, esqueleto, orientación, medidas y severidad orientativa |
| `cocodrilo.py` | Celdas y zonas de piel de cocodrilo |
| `baches.py` | Regiones distintas del pavimento local en CIELAB |
| `medidas.py` | Longitud de esqueleto, ancho por perfil de gris, contraste de Weber |
| `caracteristicas.py` | Estadísticos R, G, B y textura GLCM |
| `fusion.py` | Une piezas cortadas por los bordes de tesela |
| `sun.py` | Método de detección de Sun (2009) |
| `metadatos_dron.py` | Lee el XMP de DJI y estima el GSD |
| `parametros.py` | `Params`, valores versionados del motor |
| `estructuras.py` | `Deteccion`, `Calidad`, `ResultadoAnalisis` y excepciones |

### 4.2 Lectura de imágenes

Todos los lectores exponen `ancho`, `alto`, `gsd_cm`, `transformacion`, `epsg`, `leer(x0, y0, x1, y1)` (devuelve
`rgb` y una máscara `nodata` o `None`) y `cerrar()`.

| Lector | Cuándo sirve | ¿Lectura parcial? |
|---|---|---|
| `LectorRasterio` | GeoTIFF, con `rasterio` instalado (opcional) | Sí |
| `LectorTifffile` | GeoTIFF sin `rasterio`; LZW y otras compresiones requieren `imagecodecs` | Sí, por teselas |
| `LectorOpenCV` | PNG, JPG y otros | No: decodifica todo y por eso tiene un tope de tamaño |
| `LectorArray` | Arreglos en memoria (pruebas, ejemplos) | No aplica |

### 4.3 Análisis por teselas

`analizar_region(lector, region, p, eje, margen_m=1.0, tesela_px=1600, metodo, mascara_via, cancelar, progreso)`
divide la región en teselas. Cada una tiene un **núcleo** (donde se mide) y un **margen** de contexto (que solo evita
efectos de borde). Solo hay una ventana en memoria a la vez.

```mermaid
flowchart TD
    A["Validar parámetros y recortar la región"] --> B{"versión ≥ 3 y calzada_auto"}
    B -- sí --> C["Pasada previa: luminancia mediana del asfalto<br/>(hasta unas 16 teselas repartidas)"]
    B -- no --> D
    C --> D{"¿El método tiene preparación?"}
    D -- sí --> E["Pasadas previas para estadísticos globales"]
    D -- no --> F
    E --> F["Por cada tesela: leer con margen, máscara válida,<br/>calidad del núcleo, detectar"]
    F --> G["Conservar lo que tiene su centroide en el núcleo<br/>y marcar bordes cortados"]
    G --> H["Fusionar piezas"]
    H --> I["Añadir progresiva, lado de vía y área en px"]
    I --> J["ResultadoAnalisis"]
```

Detalles que conviene conocer:

- El margen en píxeles es `ceil(margen_m / gsd_m)`. La tesela debe medir al menos `max(512, 2 × margen)` px.
- Una región de menos de 8 px de lado se rechaza.
- Si el GSD del archivo difiere más de 2 % del de `Params`, se **usa el de `Params`** y se advierte.
- Sin eje de vía se asume un eje horizontal: en vías con curvas la clasificación longitudinal/transversal no es fiable.
- Una tesela con menos de 100 píxeles válidos no se analiza.
- La cancelación se consulta **entre** teselas y lanza `AnalisisCancelado`.
- `ResultadoAnalisis` incluye detecciones, calidad, región, número de teselas, huella de parámetros, método y
  advertencias.

### 4.4 Píxeles válidos y calidad

`mascara_valida` excluye, en este orden:

1. Píxeles sin datos (negro puro en manchas, o lo que indique el lector).
2. Vegetación: índice `2G − R − B` mayor que `exg_veg`.
3. Con versión ≥ 3: la franja `borde_nodata_m` junto a las zonas sin datos.
4. Con versión ≥ 3 y `calzada_auto`: lo que no parece asfalto. Se excluye lo coloreado (croma alto) y las **áreas**
   mucho más claras o más oscuras que la mediana del asfalto, más un margen alrededor.
5. Lo que quede fuera del polígono de la ROI, si lo tiene.

La calidad se resume como «Adecuada» o «No adecuada» según nitidez (mediana de la varianza del Laplaciano), brillo
medio y fracción de píxeles saturados.

## 5. Métodos de detección

### 5.1 Método `actual`

**Grietas** (`preprocesado.py`, `grietas.py`, `medidas.py`):

1. Gris e igualación de iluminación: `I − fondo_gaussiano + media`.
2. Transformada *black-hat* (resalta líneas oscuras) con un elemento elíptico de `grieta_kernel_m`.
3. Umbral robusto: `máx(mediana + grieta_k_mad × MAD, grieta_contraste_min)`. Se eliminan manchas de menos de 8 px.
   Esta es la máscara **previa**.
4. Cierre morfológico (`grieta_cierre_m`) y esqueletización.
5. Se descartan trazos cortos, los que pertenecen a una zona de piel de cocodrilo y, con versión ≥ 3, los trazos muy
   largos, rectos y sin ramas (cables, juntas, sombras).
6. Orientación por componentes principales, comparada con la dirección **local** del eje. Desviación ≤
   `tol_orient_deg` (45°): longitudinal; en caso contrario, transversal.
7. Ancho: mediana del ancho a media altura (FWHM) de perfiles de gris perpendiculares, corrigiendo el difuminado. Si
   no hay perfiles válidos se usa la distancia sobre la máscara previa (`metodo_ancho` indica cuál se usó).

**Piel de cocodrilo** (`cocodrilo.py`): busca *celdas*, regiones sin grieta, cerradas, con área entre `celda_min_m2`
y `celda_max_m2`. Las cercanas (`celda_union_m`) forman una *zona*, que necesita al menos `celdas_min` celdas y
`zona_min_m2`. Reporta área, número de celdas, área media de celda, densidad y longitud de grietas. **No** reporta
ancho ni severidad.

**Baches** (`baches.py`): en CIELAB se compara cada píxel con el fondo local (`bache_fondo_m`). Son candidatos los que
difieren en luminosidad o croma más que `máx(mínimo, 3 × MAD)`, excluidas las marcas viales claras y grises. Tras la
morfología se filtra por área, solidez y relación entre ejes. Longitud y ancho salen del rectángulo mínimo orientado.
La profundidad no se puede obtener de una imagen 2D.

### 5.2 Método `sun`

Basado en Yao Sun (2009). Detecta **solo grietas lineales**.

1. Realce `f − f_borroso + media de la calzada`.
2. Umbral fractal: manta de cobertura sobre bloques 3×3, con `k` ajustado por mínimos cuadrados en las escalas 2 a 9.
   `T = fix(sun_alfa × kmin + sun_beta)`, con 0.2247 y 40 (las constantes del código Matlab original; el texto de la
   tesis de Sun dice 0.22 y 45).
3. Tope del umbral: `T` efectivo `= min(T, media − sun_contraste_min)`. Sin él, una zona sana podría marcarse entera
   como grieta.
4. Cierre morfológico, limpieza de ruido, conexión de rupturas (reescrita para cualquier orientación), esqueleto y
   eliminación de componentes pequeños.
5. Las medidas se obtienen con `grietas.analizar_grietas`, así ambos métodos reportan las mismas columnas.

`kmin` es **global por región**: dos pasadas previas calculan la media de gris y luego `kmin`. Los bloques se anclan a
coordenadas globales múltiplos de 3 y solo cuentan los 100 % válidos, por lo que el resultado no depende del tamaño de
tesela.

### 5.3 Contrato de un método

```python
def metodo(rgb, valido, params, eje, origen, nucleo=None):   # + contexto=None si tiene preparación
    ...                                                       # devuelve list[Deteccion]

pipeline.registrar_metodo("nombre", metodo, preparacion=None, tipos=None)
```

- `origen` es la esquina de la ventana; las coordenadas devueltas son **globales**.
- `nucleo` está en coordenadas de la ventana; solo se mide dentro de él.
- `tipos` declara qué deterioros detecta, para comparar métodos solo en lo común.
- `preparacion` es una clase con `etapas`, `acumular(etapa, rgb, valido, origen, nucleo)`, `cerrar(etapa)` y
  `contexto`. Cada etapa relee la región completa.

### 5.4 Fusión entre teselas

Una grieta o zona de cocodrilo que cruza un borde aparece en dos piezas. `marcar_bordes` anota por dónde se cortó y
`fusionar` une (algoritmo *union-find*) las que se tocan a ambos lados, con una holgura de 12 px. Se suman longitud,
área y celdas; el ancho se pondera por longitud y la orientación se recalcula. Los mínimos de piel de cocodrilo se
aplican **después** de unir. Los baches no se unen: pertenecen a la tesela de su centroide.

## 6. Parámetros y reproducibilidad

`Params` es una *dataclass* versionada. Cada ejecución guarda en la BD los valores exactos (`params_json`), su versión
y su huella (SHA-1 recortado a 10 caracteres).

| Versión | Añade |
|---|---|
| 1 | Método `actual` |
| 2 | Parámetros `sun_*` |
| 3 | Máscara de calzada y filtros para imágenes reales (`calzada_*`, `borde_nodata_m`, `grieta_long_min_px`, `grieta_recta_larga_m`, `grieta_rectitud_min`) |

- `Params.desde_dict` lee versiones antiguas sin modificarlas; `migrar()` las lleva a la versión actual. Las reglas de
  la versión 3 solo se aplican si `version >= 3`, de modo que las ejecuciones anteriores se reproducen igual.
- Un análisis es **provisional** salvo que sus parámetros coincidan con los marcados como calibrados. La comparación
  ignora `gsd_cm`, que es un dato de cada tramo.
- Para `actual`, la huella de calibración usa solo los campos de la versión 1 (`huella_nucleo`), por lo que añadir
  parámetros de `sun` no invalida su calibración. Los campos de la versión 3 tampoco entran en esa huella.
- `sun` es siempre provisional mientras no se escriba `params_calibrados_huella_sun`, cosa que hoy nada hace.

## 7. Modelo de datos

18 tablas en SQLite. Se activan las claves foráneas, el modo WAL (en archivo) y los *SAVEPOINT*. La versión del
esquema es 1 (`PRAGMA user_version`): una BD más nueva se rechaza, y subir la versión exige escribir la migración.

```mermaid
erDiagram
    TRAMO ||--o{ EJE_VIA : tiene
    TRAMO ||--o{ VUELO_UAV : registra
    TRAMO ||--o{ INSPECCION : recibe
    TRAMO ||--o{ ROI : delimita
    TRAMO ||--o{ EJECUCION_ANALISIS : acumula
    INSPECCION ||--o{ PATOLOGIA : anota
    ROI |o--o{ PATOLOGIA : agrupa
    PATOLOGIA ||--o| GEOMETRIA : mide
    PATOLOGIA ||--o| SEVERIDAD : califica
    ROI ||--o{ GEOMETRIA_REFERENCIA : dibuja
    EJECUCION_ANALISIS ||--o{ DETECCION : produce
    EJECUCION_ANALISIS ||--o{ CARACTERISTICA_ROI : resume
    EJECUCION_ANALISIS ||--o| RENDIMIENTO_EJECUCION : mide
    EJECUCION_ANALISIS ||--o{ VALIDACION : evalua
    ROI ||--o{ VALIDACION : unidad
```

| Grupo | Tablas |
|---|---|
| Campo | `tramo`, `eje_via`, `vuelo_uav`, `condicion_ambiental`, `gcp`, `inspeccion`, `patologia`, `geometria`, `severidad` |
| Catálogo | `catalogo_patologia` (se siembran GLO, GTR, GPC y HUE; el resto se importa) |
| Regiones | `roi`, `geometria_referencia` |
| Análisis | `ejecucion_analisis`, `deteccion`, `caracteristica_roi`, `rendimiento_ejecucion` |
| Validación y ajustes | `validacion`, `configuracion` (pares clave-valor) |

Restricciones principales: el código de tramo es único; el de ROI es único dentro del tramo; `rol` es `calibracion`,
`prueba` o `sin_asignar`; `severidad.nivel` es Baja, Media o Alta; el observador de una inspección es 1 o 2; el estado
de una ejecución es `completada`, `cancelada` o `error`. La **severidad oficial** está en la tabla `severidad`;
`severidad_prelim` de una detección es solo orientativa.

## 8. Capa de lógica

| Módulo | Responsabilidad |
|---|---|
| `logica_comun.py` | `Campo` y `validar` (devuelve todos los errores juntos), excepciones, lectura tolerante de CSV |
| `logica_configuracion.py` | Configuración persistente, parámetros base, marca de provisional |
| `logica_tramos.py` | Ficha 1, ortomosaico (tamaño, GSD, transformación, EPSG), escala y eje de vía |
| `logica_fichas.py` | Altas, bajas y cambios de las fichas; patologías con geometría y severidad |
| `logica_roi.py` | ROI, progresivas, reparto calibración/prueba estratificado y reproducible, solapes |
| `logica_importacion.py` | ROI, eje, fichas y patologías desde CSV, GeoJSON o GeoPackage, con simulación y modo estricto |
| `logica_automatico.py` | Flujo de un solo archivo: crea tramo, deduce eje y corta secciones |
| `logica_deteccion.py` | Puente entre BD y núcleo |
| `logica_validacion.py`, `logica_calibracion.py`, `logica_estadistica.py`, `logica_comparacion.py` | Ver sección 10 |
| `logica_reportes.py`, `logica_exportacion.py`, `logica_respaldo.py` | Ver sección 11 |
| `logica_tutorial.py` | Ver sección 12 |
| `crs.py`, `geovector.py` | WGS84 ↔ UTM en Python puro; lectura de GeoJSON y GeoPackage sin GDAL |

### 8.1 Un análisis en tres pasos

| Paso | Función | Hilo | Acceso |
|---|---|---|---|
| Preparar | `preparar_analisis()` → `Trabajo` (solo datos simples) | Principal | Lee la BD |
| Calcular | `ejecutar_trabajo()` → `ResultadoTrabajo` | De trabajo | Lee la imagen; sin BD |
| Guardar | `guardar_resultado()` | Principal | Escribe la BD |

`analizar()` y `analizar_rois()` encadenan los tres pasos de forma síncrona para scripts y pruebas. Al guardar, si se
analizó el tramo completo, cada detección se asigna a la ROI **más pequeña** que contiene su centroide. Las
coordenadas de mapa (`este`, `norte`) solo existen si la imagen está georreferenciada. Los estadísticos RGB y de
textura se calculan solo para ROI de hasta 40 millones de píxeles. Los análisis cancelados o fallidos quedan anotados
con `registrar_incidencia()`.

### 8.2 Flujo de un solo archivo

`preparar_desde_imagen()` acepta `.jpg`, `.jpeg`, `.tif` y `.tiff`. Si la imagen es un corredor (con zonas sin datos),
deduce el eje y crea secciones poligonales de 20 m; si es un rectángulo completo, crea una cuadrícula. El máximo es
300 secciones. Quedan con rol `sin_asignar`: **no sirven como referencia de campo**. Esta función no analiza.

## 9. Interfaz y segundo plano

| Elemento | Responsabilidad |
|---|---|
| `ventana_principal.py` | Ventana, pestañas, tramo activo, menú y tutorial |
| `vista_*.py`, `panel_roi.py`, `dialogo_*.py` | Widgets: pintan y recogen texto sin interpretar |
| `presentadores/` | Lógica de pantalla sin Tk; devuelven `Resultado` |
| `widgets.py`, `estilos.py` | Formularios por esquema, tablas, avisos, tema y DPI |
| `visor.py` | Lienzo con zoom, desplazamiento, dibujo y selección |
| `visor_modelo.py` | Geometría del visor sin Tk |
| `imagen_visor.py` | Miniatura y lectura decimada de la zona visible en su propio hilo |
| `widget_figura.py` | Inserta gráficos de matplotlib |

`Contexto` guarda el tramo activo y emite eventos (`tramos`, `rois`, `eje`, `ortomosaico`, `ejecuciones`, `fichas`,
`validacion`, `params`, `bd`) para mantener las pestañas sincronizadas.

### 9.1 Segundo plano

`tareas.GestorTareas` mantiene **un** hilo, una cola de mensajes y un `threading.Event` de cancelación.

```mermaid
sequenceDiagram
    participant UI as Hilo principal
    participant L as logica_deteccion
    participant H as Hilo de trabajo
    UI->>L: preparar_analisis
    L-->>UI: Trabajo
    UI->>H: GestorTareas.iniciar
    loop cada 100 ms
        UI->>H: sondear
        H-->>UI: inicio, progreso, resultado, cancelado, error o fin
    end
    UI->>L: guardar_resultado o registrar_incidencia
```

Los trabajos encolados se ejecutan uno tras otro. Una cancelación o un error detienen la tanda, y `fin` es siempre el
último mensaje. Para otros cálculos pesados se usa `Calculo(etiqueta, funcion(cancelar, progreso))` con
`gestor_de_calculos()`: lo que haga falta de la BD se lee **antes** de crear el `Calculo`.

## 10. Validación, calibración y estadística

**Unidad de análisis = (ROI, tipo).** Cada ROI de prueba y cada uno de los cuatro tipos recibe exactamente un valor:
VP, FP, FN o VN.

- Referencia: `ROI.tipo_campo`, corregido por la presencia anotada en las fichas de patología (la ficha manda).
- Si la ROI tiene geometría de referencia, el `tipo_campo` se valida por solape (coeficiente de Dice ≥
  `umbral_solape`, con `tolerancia_ref_m`). Sin geometría, basta la presencia en la ROI.
- Solo las ROI de **prueba** se guardan en `validacion`; reevaluar no duplica filas.
- Un solape entre ROI de calibración y de prueba **bloquea** la validación (o solo advierte, si se pide).

**Calibración** (`logica_calibracion.py`): `preparar_calibracion` (lee la BD) → `ejecutar_calibracion` (búsqueda por
coordenadas, sin BD) → el usuario revisa el antes y después → `aplicar_calibracion(confirmar=True)`. Es el único
camino que marca los parámetros como calibrados. Usa solo ROI de calibración y optimiza F1 o kappa.

**Estadística** (`logica_estadistica.py`): sensibilidad, especificidad, precisión y exactitud con intervalo de Wilson;
F1; kappa de Cohen; matrices de confusión; error de medidas; McNemar y comparación descriptiva entre tramos. Una
división por cero devuelve `None`, nunca 0. Las opciones avanzadas se calculan siempre, pero solo se muestran si
`estadistica_avanzada` está activa. `graficos.py` devuelve objetos `Figure` sin usar `pyplot`, reutilizados en
pantalla y en PDF.

**Comparación de métodos** (`logica_comparacion.py`): usa ejecuciones validadas de `actual` y `sun` sobre ROI del
mismo rol; calcula métricas por método y tipo, McNemar, Bland-Altman y rendimiento (tiempo y RAM, con
`rendimiento.MedidorPico`).

### Valores de configuración

| Clave | Valor inicial | Uso |
|---|---|---|
| `tesela_px` / `margen_m` | 1600 / 1.0 | Teselado |
| `umbral_concordancia` | 0.60 | Kappa mínimo aceptable (confirmar con el asesor) |
| `umbral_solape` / `tolerancia_ref_m` | 0.30 / 0.10 | Validación con geometría |
| `objetivo_calibracion` | `f1` | `f1` o `kappa` |
| `estadistica_avanzada` | no | Mostrar pruebas adicionales |
| `respaldo_automatico` / `respaldos_a_conservar` | sí / 10 | Copias diarias |
| `tutorial_no_preguntar` | no | No ofrecer el tutorial |

## 11. Reportes, exportación y respaldo

- `logica_reportes.recopilar()` reúne todo en un diccionario (hilo principal). `reportes_tablas.py` es la **única**
  fuente de columnas y filas; `reportes_pdf.py` y `reportes_xlsx.py` solo escriben, en el hilo de cálculo.
- `logica_exportacion.py` genera GeoPackage (con `sqlite3`, sin GDAL) y GeoJSON, y verifica el GeoPackage releyéndolo.
- `logica_respaldo.py` usa la API de respaldo de SQLite, rota las copias diarias y hace una copia previa antes de
  restaurar.
- `registro.py` escribe un registro rotativo (1 MB × 5; variable `PAVIMENTO_LOG`) y captura excepciones no tratadas.
  `errores.py` las traduce a mensajes comprensibles.

## 12. Tutorial

Trabaja sobre una **BD de práctica** y un ejemplo sintético de semilla fija (`ejemplo_sintetico.py`); la BD real no se
modifica. El avance se deduce del contenido de la BD (`logica_tutorial.estado_pasos()`), así que sirve igual si el
usuario hace un paso a mano. «Hacerlo por mí» usa las mismas funciones que los botones de las vistas. Requiere una BD
en archivo para poder volver a la real.

## 13. Dependencias y empaquetado

- `entorno.DEPENDENCIAS` es la **única lista** de librerías de terceros. `requirements.txt` debe coincidir con las
  obligatorias, y `tests/test_entorno.py` falla si `app/` importa una librería no declarada.
- `entorno.py` usa solo la biblioteca estándar, porque se importa antes que NumPy y OpenCV.
- Una librería que falta al leer un archivo lanza `ErrorDependencia`, y la interfaz ofrece instalarla.
- El ejecutable se define en `pavimento_tesis.spec`; el flujo `.github/workflows/exe-windows.yml` compila el `.exe` y
  ejecuta en él la autoprueba.

```bash
pip install -r requirements-dev.txt
pytest                              # en Linux sin pantalla: xvfb-run -a pytest
pytest -m lento                     # vía sintética muy larga, mide memoria
python -m scripts.comparar_rendimiento
```

## 14. Cómo extender el programa

**Nuevo método de detección**

1. Cree `app/nucleo/mi_metodo.py` que cumpla el contrato de la sección 5.3.
2. Regístrelo con `pipeline.registrar_metodo` y haga que se importe desde `pipeline.py`, como `sun`.
3. Declare `tipos` si no detecta los cuatro y `preparacion` si necesita estadísticos de toda la región.
4. Añada pruebas, incluida una que compruebe que el resultado no cambia con el tamaño de tesela.
5. Revise las pantallas y `logica_comparacion.py`, pensadas hoy para comparar `actual` y `sun`.

**Nuevo parámetro**

Agréguelo a `Params`, suba `VERSION_PARAMS`, añada la versión a las soportadas, exclúyalo en `a_dict()` para versiones
anteriores y decida si debe formar parte de la huella de calibración.

**Cambio de esquema**

Agregar una tabla nueva lo resuelve `create_all`. Modificar una tabla existente exige subir `VERSION_ESQUEMA` y
escribir la migración, que hoy no existe.

## 15. Decisiones de diseño

| Decisión | Razón |
|---|---|
| No usar Pillow como alternativa de lectura | Tampoco permite leer parcialmente PNG o JPG |
| Medir solo en el núcleo de cada tesela | Evita contar dos veces; la fusión reconstruye lo cortado |
| Estadísticos globales en una preparación | Un umbral que depende de toda la imagen no debe variar con la tesela |
| Ancho por perfil de gris y no por la máscara | La máscara cerrada sobrestima el ancho |
| Estadísticos de ROI en JSON | Evita unas 20 columnas en `caracteristica_roi` |
| Validación por presencia, geometría opcional | La referencia de campo no siempre está digitalizada |
| Sin columna para el origen del GSD | Se deduce comparando con los metadatos, sin migrar la BD |
| Sin `ttkbootstrap`, shapely, fiona ni GDAL | Reducir dependencias |

## 16. Limitaciones conocidas

- Los umbrales se ajustaron con imágenes sintéticas y, los de calzada, a la vista con dos fotos de un DJI Mavic 3E.
  Deben recalibrarse con los tramos reales.
- El GSD estimado a partir de los metadatos de DJI usa la altura sobre el punto de despegue y puede ser muy erróneo;
  debe corregirse midiendo un objeto conocido.
- Una grieta que casi roza el borde de una tesela puede dejar un fragmento menor que la longitud mínima, que se
  descarta antes de unirse.
- La sombra tenue de un cable y las aceras de concreto gris pueden pasar como calzada.
- Anchos menores de unos 2 px no son medibles.