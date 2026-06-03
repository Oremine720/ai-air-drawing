"""Yardımcı fonksiyonlar ve sınıflar.

Bu modül; FPS ölçümü, koordinat yumuşatma, klasör yönetimi, dosya kaydı
ve genel amaçlı matematik yardımcılarını içerir. Tüm bileşenler diğer
modüller tarafından paylaşıldığı için bağımlılıkları minimum tutulmuştur.
"""

from __future__ import annotations

import math
import os
import time
from datetime import datetime

import cv2
import numpy as np


# --------------------------------------------------------------------------- #
#  Renk paleti (BGR formatında - OpenCV uyumlu)
# --------------------------------------------------------------------------- #
COLORS: dict[str, tuple[int, int, int]] = {
    "Red": (60, 76, 231),
    "Blue": (219, 152, 52),
    "Green": (113, 204, 46),
    "Yellow": (15, 196, 241),
    "Purple": (182, 89, 155),
    "Black": (30, 30, 30),
}

# Kalem kalınlık seviyeleri (etiket -> piksel)
THICKNESS_LEVELS: dict[str, int] = {
    "Thin": 4,
    "Medium": 9,
    "Bold": 16,
}

# Desteklenen çizim araçları / şekiller
TOOLS: tuple[str, ...] = ("Free", "Line", "Rectangle", "Circle", "Triangle")


def ensure_dir(path: str) -> str:
    """Klasör yoksa oluşturur ve mutlak yolunu döndürür."""
    os.makedirs(path, exist_ok=True)
    return os.path.abspath(path)


def clamp(value: float, low: float, high: float) -> float:
    """Bir değeri [low, high] aralığına sıkıştırır."""
    return max(low, min(high, value))


def distance(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    """İki nokta arasındaki Öklid mesafesini hesaplar."""
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


class FPSCounter:
    """Hareketli ortalama tabanlı, kararlı bir FPS sayacı."""

    def __init__(self, smoothing: float = 0.9) -> None:
        self._smoothing = smoothing
        self._last_time = time.perf_counter()
        self._fps = 0.0

    def update(self) -> float:
        """Her karede çağrılır ve güncel (yumuşatılmış) FPS değerini döndürür."""
        now = time.perf_counter()
        delta = now - self._last_time
        self._last_time = now
        if delta > 0:
            instant = 1.0 / delta
            self._fps = (self._smoothing * self._fps +
                         (1.0 - self._smoothing) * instant)
        return self._fps

    @property
    def value(self) -> float:
        return self._fps


class PointSmoother:
    """İşaret parmağı koordinatlarını yumuşatmak için EMA filtresi.

    Düşük ``alpha`` daha yumuşak ama gecikmeli; yüksek ``alpha`` daha tepkisel
    sonuç verir. Ek olarak küçük titreşimleri yok etmek için bir ölü bölge
    (deadzone) uygular.
    """

    def __init__(self, alpha: float = 0.4, deadzone: float = 1.5) -> None:
        self.alpha = alpha
        self.deadzone = deadzone
        self._point: tuple[float, float] | None = None

    def reset(self) -> None:
        self._point = None

    def update(self, point: tuple[float, float]) -> tuple[int, int]:
        if self._point is None:
            self._point = point
        else:
            if distance(point, self._point) > self.deadzone:
                self._point = (
                    self.alpha * point[0] + (1 - self.alpha) * self._point[0],
                    self.alpha * point[1] + (1 - self.alpha) * self._point[1],
                )
        return int(self._point[0]), int(self._point[1])


def timestamped_filename(prefix: str = "drawing", ext: str = "png") -> str:
    """Çakışmayan, zaman damgalı bir dosya adı üretir."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    return f"{prefix}_{stamp}.{ext}"


def save_image(image: np.ndarray, directory: str, ext: str = "png") -> str:
    """Görüntüyü ``directory`` içine kaydeder ve tam yolunu döndürür.

    JPG kaydında alfa/uyumsuzluk sorunlarını önlemek için kalite ayarı
    uygulanır. Hata durumunda anlamlı bir istisna fırlatır.
    """
    ext = ext.lower().lstrip(".")
    if ext not in ("png", "jpg", "jpeg"):
        raise ValueError(f"Desteklenmeyen format: {ext}")

    ensure_dir(directory)
    filename = timestamped_filename(ext="jpg" if ext == "jpeg" else ext)
    full_path = os.path.join(directory, filename)

    params: list[int] = []
    if ext in ("jpg", "jpeg"):
        params = [cv2.IMWRITE_JPEG_QUALITY, 95]
    else:
        params = [cv2.IMWRITE_PNG_COMPRESSION, 3]

    if not cv2.imwrite(full_path, image, params):
        raise IOError(f"Görüntü kaydedilemedi: {full_path}")
    return full_path


def overlay_alpha(background: np.ndarray, overlay: np.ndarray,
                  x: int, y: int, alpha: float = 1.0) -> None:
    """``overlay`` görüntüsünü ``background`` üzerine (x, y) konumuna karıştırır.

    Sınır taşmalarını güvenli şekilde kırparak yerinde (in-place) çalışır.
    """
    bh, bw = background.shape[:2]
    oh, ow = overlay.shape[:2]

    if x >= bw or y >= bh:
        return

    x1, y1 = max(0, x), max(0, y)
    x2, y2 = min(bw, x + ow), min(bh, y + oh)
    ox1, oy1 = x1 - x, y1 - y
    ox2, oy2 = ox1 + (x2 - x1), oy1 + (y2 - y1)

    roi = background[y1:y2, x1:x2]
    ovl = overlay[oy1:oy2, ox1:ox2]
    cv2.addWeighted(ovl, alpha, roi, 1 - alpha, 0, roi)
