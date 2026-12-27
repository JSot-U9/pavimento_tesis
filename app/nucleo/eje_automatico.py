# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/nucleo/eje_automatico.py
# QUÉ HACE: Deduce el eje de la vía a partir de la forma de la franja con datos del ortomosaico.
# USA     : nucleo/estructuras.py
# LO USAN : logica_automatico.py, logica_tramos.py, tests/test_tiff.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
eje_automatico.py
=================
Eje de vía AUTOMÁTICO a partir de la forma del ortomosaico.

Un ortomosaico de fotogrametría de una carretera suele ser solo el corredor de la vía: todo lo demás es «sin datos»
(canal alfa o píxeles negros). El eje es entonces la línea media (esqueleto) de esa franja:

  1. máscara de datos válidos a baja resolución (leída por teselas: no se carga el mosaico entero);
  2. componente conexa más grande;
  3. esqueleto morfológico y camino más largo de él (se descartan las ramitas del borde);
  4. suavizado, extensión hasta los bordes de la franja y simplificación (Douglas-Peucker).

Sentido: de izquierda a derecha de la imagen (o de arriba a abajo si la vía es más vertical). El usuario puede
corregirlo dibujando o importando su propio eje: lo que es «derecha» e «izquierda» depende del sentido.

Si el ortomosaico es un rectángulo completo (sin zonas sin datos) no hay forma de deducir el eje: se rechaza con un
mensaje claro.
"""
from collections import deque

import cv2
import numpy as np
from skimage.morphology import skeletonize

from app.nucleo.estructuras import ErrorLectura

LADO_MAX_PX = 1600            # lado mayor de la máscara de trabajo
TESELA_PX = 2048


# ▸ FUNCIÓN: Máscara reducida de las zonas con imagen.
def mascara_datos(lector, lado_max=LADO_MAX_PX, tesela=TESELA_PX):
    """(máscara bool de datos válidos a baja resolución, factor de reducción). Lee por teselas."""
    # ── FÓRMULA: Factor de reducción de la máscara
    #    f = ⌈lado mayor / lado_max⌉ ; tamaño reducido = ⌈tamaño / f⌉
    f = max(1, int(np.ceil(max(lector.ancho, lector.alto) / lado_max)))
    ancho_b, alto_b = -(-lector.ancho // f), -(-lector.alto // f)
    acum = np.zeros((alto_b, ancho_b), np.float32)
    tesela = max(f, (tesela // f) * f)                       # las teselas caen en bloques enteros de f píxeles
    for y in range(0, lector.alto, tesela):
        for x in range(0, lector.ancho, tesela):
            rgb, nodata = lector.leer(x, y, min(x + tesela, lector.ancho), min(y + tesela, lector.alto))
            valido = ~(nodata if nodata is not None else np.zeros(rgb.shape[:2], bool))
            valido &= rgb.reshape(-1, 3).any(axis=1).reshape(rgb.shape[:2])        # negro puro = sin datos
            h, w = valido.shape
            peq = cv2.resize(valido.astype(np.float32), (-(-w // f), -(-h // f)), interpolation=cv2.INTER_AREA)
            acum[y // f:y // f + peq.shape[0], x // f:x // f + peq.shape[1]] = peq
    return acum >= 0.5, f


def _camino_mas_largo(esq):
    """Camino más largo (diámetro) del esqueleto: dos barridos en anchura sobre los píxeles vecinos (8-conexión)."""
    ys, xs = np.nonzero(esq)
    pts = set(zip(ys.tolist(), xs.tolist()))
    if len(pts) < 2:
        return []
    vecinos = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]

    def bfs(origen):
        previo, cola = {origen: None}, deque([origen])
        ultimo = origen
        while cola:
            ultimo = cola.popleft()
            for dy, dx in vecinos:
                q = (ultimo[0] + dy, ultimo[1] + dx)
                if q in pts and q not in previo:
                    previo[q] = ultimo
                    cola.append(q)
        return ultimo, previo

    a, _ = bfs(next(iter(sorted(pts))))
    b, previo = bfs(a)
    camino, q = [], b
    while q is not None:
        camino.append(q)
        q = previo[q]
    return camino[::-1]


# ── FÓRMULA: Suavizado por media móvil
#    p'_i = promedio de p en [i − ventana, i + ventana]; se conservan los extremos
def _suavizar(p, ventana):
    if len(p) < 2 * ventana + 1:
        return p
    k = np.ones(2 * ventana + 1) / (2 * ventana + 1)
    pad = np.pad(p, ((ventana, ventana), (0, 0)), mode="edge")
    s = np.column_stack([np.convolve(pad[:, i], k, mode="valid") for i in range(2)])
    s[0], s[-1] = p[0], p[-1]
    return s


# ▸ FUNCIÓN: Adelgaza la franja, toma el camino más largo y lo suaviza.
def eje_desde_mascara(valido, f=1, tolerancia_px=2.0):
    """Vértices (x, y) en píxeles de la máscara (coordenadas de la imagen original si se pasa el factor `f`)."""
    n, etq, est, _ = cv2.connectedComponentsWithStats(valido.astype(np.uint8), connectivity=8)
    if n < 2:
        raise ErrorLectura("El ortomosaico no tiene zonas con datos")
    mayor = 1 + int(np.argmax(est[1:, cv2.CC_STAT_AREA]))
    comp = etq == mayor
    if comp.all() or (comp.mean() > 0.97):
        raise ErrorLectura("El ortomosaico es casi un rectángulo completo: no se puede deducir el eje de la forma de "
                           "los datos. Dibuje o importe el eje.")
    h0, w0 = comp.shape
    PAD = 30                                                  # la franja sigue más allá del borde de la imagen: evita ganchos
    comp = np.pad(comp, PAD, mode="edge")
    esq = skeletonize(comp)
    camino = _camino_mas_largo(esq)
    if len(camino) < 5:
        raise ErrorLectura("No se pudo trazar el eje (la zona con datos es demasiado pequeña)")
    p = np.array([(x, y) for y, x in camino], dtype=float)
    p = _suavizar(p, ventana=max(3, len(p) // 80))
    # el esqueleto se queda a medio ancho del extremo: se prolonga siguiendo la tangente hasta salir de la franja
    # ── FÓRMULA: Semiancho de la franja de la vía
    #    semiancho = máx. de la distancia al borde a lo largo del camino
    semiancho = float(cv2.distanceTransform(comp.astype(np.uint8), cv2.DIST_L2, 5)[
        np.round(p[:, 1]).astype(int), np.round(p[:, 0]).astype(int)].max())
    p = _prolongar(_recortar_extremos(p, semiancho), comp) - PAD
    dentro = (p[:, 0] >= 0) & (p[:, 0] <= w0 - 1) & (p[:, 1] >= 0) & (p[:, 1] <= h0 - 1)
    p = p[dentro]
    if len(p) < 2:
        raise ErrorLectura("No se pudo trazar el eje")
    aprox = cv2.approxPolyDP(p.astype(np.float32).reshape(-1, 1, 2), tolerancia_px, False).reshape(-1, 2)
    if abs(aprox[-1][0] - aprox[0][0]) >= abs(aprox[-1][1] - aprox[0][1]):
        if aprox[0][0] > aprox[-1][0]:
            aprox = aprox[::-1]
    elif aprox[0][1] > aprox[-1][1]:
        aprox = aprox[::-1]
    # ── FÓRMULA: Vuelta a píxeles de la imagen original
    #    X = (x + 0.5) · f  (centro del píxel reducido)
    return [((x + 0.5) * f, (y + 0.5) * f) for x, y in aprox]


# ── FÓRMULA: Recorte de los ganchos en los extremos
#    arco acumulado = Σ√(Δx² + Δy²); se conserva de 1.5·semiancho a (total − 1.5·semiancho)
def _recortar_extremos(p, semiancho):
    """Quita ~1 semiancho en cada extremo: allí el esqueleto se curva hacia el borde (gancho) y no representa el eje."""
    arco = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    if arco[-1] < 6 * semiancho:
        return p
    m = (arco >= 1.5 * semiancho) & (arco <= arco[-1] - 1.5 * semiancho)
    return p[m]


def _prolongar(p, comp, paso=1.0, max_pasos=400):
    alto, ancho = comp.shape
    for ini in (True, False):
        k = min(len(p) - 1, 25)
        d = (p[0] - p[k]) if ini else (p[-1] - p[-1 - k])
        n = np.hypot(*d)
        if n < 1e-9:
            continue
        # ── FÓRMULA: Vector unitario para prolongar el eje
        #    q_siguiente = q + paso · d/|d|
        d = d / n
        q, extra = (p[0] if ini else p[-1]).copy(), []
        for _ in range(max_pasos):
            q = q + d * paso
            x, y = int(round(q[0])), int(round(q[1]))
            if not (0 <= x < ancho and 0 <= y < alto) or not comp[y, x]:
                break
            extra.append(q.copy())
        if extra:
            e = np.array(extra)
            p = np.vstack([e[::-1], p]) if ini else np.vstack([p, e])
    return p


# ▸ FUNCIÓN: Función principal; devuelve los vértices del eje.
def eje_automatico(lector, tolerancia_m=0.15):
    """Eje (lista de (x, y) en píxeles del ortomosaico) deducido de la forma de los datos del `lector`."""
    valido, f = mascara_datos(lector)
    gsd_m = (lector.gsd_cm or 1.0) / 100.0
    v = eje_desde_mascara(valido, f, tolerancia_px=max(1.0, tolerancia_m / (gsd_m * f)))
    return [(float(min(max(x, 0.0), lector.ancho)), float(min(max(y, 0.0), lector.alto))) for x, y in v]
