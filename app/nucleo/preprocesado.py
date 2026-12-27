# ════════════════════════════════════════════════════════════════════════════════════════════════════════
# ARCHIVO : app/nucleo/preprocesado.py
# QUÉ HACE: Utilidades de imagen y corrección de iluminación previa a la detección.
# LO USAN : nucleo/baches.py, nucleo/cocodrilo.py, nucleo/grietas.py, nucleo/pipeline.py, nucleo/sun.py
# ════════════════════════════════════════════════════════════════════════════════════════════════════════
"""
preprocesado.py
===============
Utilidades de imagen y normalización de la iluminación (Sun, 2009, cap. 3):
    I_norm = I - gauss(I) + media(I)
"""
import cv2
import numpy as np


# ── FÓRMULA: Tamaño de kernel: entero impar dentro de [mínimo, máximo]
#    n = acotar(redondear(n)); si es par se suma 1
def impar(n, minimo, maximo):
    """Entero impar acotado entre minimo y maximo (tamaños de kernel morfológico)."""
    n = max(minimo, min(maximo, int(round(n))))
    return n if n % 2 == 1 else n + 1


# ── FÓRMULA: Gaussiana de σ grande, calculada en una imagen reducida
#    s = máx(1, mín(⌊σ/6⌋, lado_menor/8)) → reducir 1/s, filtrar con σ/s y volver al tamaño original
def blur_grande(img, sigma):
    """Gaussiana de sigma grande (reduce primero la imagen para que sea rápida)."""
    h, w = img.shape[:2]
    s = max(1, min(int(sigma // 6), min(h, w) // 8))
    if s > 1:
        pequena = cv2.resize(img, None, fx=1.0 / s, fy=1.0 / s, interpolation=cv2.INTER_AREA)
        pequena = cv2.GaussianBlur(pequena, (0, 0), max(sigma / s, 0.5))
        return cv2.resize(pequena, (w, h), interpolation=cv2.INTER_LINEAR)
    return cv2.GaussianBlur(img, (0, 0), max(sigma, 0.5))


# ── FÓRMULA: Desviación absoluta mediana escalada (MAD)
#    MAD = 1.4826 · mediana(|x − mediana(x)|)   (equivale a σ si los datos son normales)
def mad_robusto(x):
    """Desviación absoluta mediana escalada (equivale a sigma si los datos son normales)."""
    x = np.asarray(x, dtype=np.float32).ravel()
    if x.size == 0:
        return 0.0
    return float(np.median(np.abs(x - np.median(x))) * 1.4826)


# ▸ FUNCIÓN: Uniformiza la iluminación usando solo la calzada.
def preprocesar(gris, valido, p):
    """Normaliza la iluminación del tono de gris (uint8) usando solo la calzada válida."""
    # ── FÓRMULA: Normalización de la iluminación (Sun, 2009)
    #    I_norm = I − gauss(I) + media(I), recortada a 0–255
    #    σ (px) = iluminacion_sigma_m / gsd_m, con mínimo 5 y tope de un tercio del lado menor
    g = gris.astype(np.float32)
    media = float(g[valido].mean()) if valido.any() else float(g.mean())
    g = np.where(valido, g, media)                    # evita bordes falsos fuera de la calzada
    sigma = max(5.0, p.iluminacion_sigma_m / p.gsd_m)
    sigma = min(sigma, max(3.0, min(g.shape) / 3.0))
    fondo = blur_grande(g, sigma)
    return np.clip(g - fondo + media, 0, 255).astype(np.uint8)
