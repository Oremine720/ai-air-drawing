"""Sanal tuval ve çizim mantığı.

``DrawingCanvas`` çizim katmanını bir maske ile birlikte tutar. Maske
sayesinde silme işlemi gerçek anlamda saydamlık sağlar (kamera görüntüsü
silinen yerden geri görünür). Sınıf ayrıca geri al / yinele, şekil çizimi,
temizleme ve kaydetme işlemlerini yönetir.
"""

from __future__ import annotations

import numpy as np
import cv2

from utils import save_image


class DrawingCanvas:
    """El hareketleriyle yapılan çizimleri saklayan ve işleyen tuval."""

    def __init__(self, width: int, height: int, history_limit: int = 25) -> None:
        self.width = width
        self.height = height
        self._history_limit = history_limit

        # Renk katmanı (BGR) ve tek kanallı maske (255 = çizili piksel).
        self.canvas = np.zeros((height, width, 3), dtype=np.uint8)
        self.mask = np.zeros((height, width), dtype=np.uint8)

        self._undo_stack: list[tuple[np.ndarray, np.ndarray]] = []
        self._redo_stack: list[tuple[np.ndarray, np.ndarray]] = []

        # Serbest çizimde önceki nokta (çizgileri birleştirmek için).
        self._last_point: tuple[int, int] | None = None
        # Şekil çiziminde başlangıç noktası.
        self._shape_origin: tuple[int, int] | None = None

    # ------------------------------------------------------------------ #
    #  Geçmiş yönetimi (Undo / Redo)
    # ------------------------------------------------------------------ #
    def _snapshot(self) -> None:
        """Mevcut durumu geri-al yığınına kaydeder."""
        self._undo_stack.append((self.canvas.copy(), self.mask.copy()))
        if len(self._undo_stack) > self._history_limit:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def undo(self) -> bool:
        if not self._undo_stack:
            return False
        self._redo_stack.append((self.canvas.copy(), self.mask.copy()))
        self.canvas, self.mask = self._undo_stack.pop()
        self._last_point = None
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            return False
        self._undo_stack.append((self.canvas.copy(), self.mask.copy()))
        self.canvas, self.mask = self._redo_stack.pop()
        self._last_point = None
        return True

    # ------------------------------------------------------------------ #
    #  Stroke (vuruş) yaşam döngüsü
    # ------------------------------------------------------------------ #
    def begin_stroke(self) -> None:
        """Yeni bir çizim vuruşu başlatır; geçmişe anlık görüntü ekler."""
        self._snapshot()
        self._last_point = None

    def end_stroke(self) -> None:
        """Aktif vuruşu sonlandırır."""
        self._last_point = None

    # ------------------------------------------------------------------ #
    #  Serbest çizim ve silme
    # ------------------------------------------------------------------ #
    def draw_to(self, point: tuple[int, int], color: tuple[int, int, int],
                thickness: int) -> None:
        """İmlecin önceki konumundan ``point`` noktasına çizgi çeker."""
        if self._last_point is None:
            self._last_point = point
            # Tek nokta için küçük bir daire bas (nokta çizimi).
            cv2.circle(self.canvas, point, thickness // 2, color, -1,
                       cv2.LINE_AA)
            cv2.circle(self.mask, point, thickness // 2, 255, -1, cv2.LINE_AA)
            return
        cv2.line(self.canvas, self._last_point, point, color, thickness,
                 cv2.LINE_AA)
        cv2.line(self.mask, self._last_point, point, 255, thickness,
                 cv2.LINE_AA)
        self._last_point = point

    def erase_to(self, point: tuple[int, int], thickness: int) -> None:
        """Maskeyi sıfırlayarak çizimi siler (kamera geri görünür)."""
        if self._last_point is None:
            self._last_point = point
        cv2.line(self.mask, self._last_point, point, 0, thickness)
        cv2.line(self.canvas, self._last_point, point, (0, 0, 0), thickness)
        cv2.circle(self.mask, point, thickness // 2, 0, -1)
        self._last_point = point

    # ------------------------------------------------------------------ #
    #  Şekil çizimi
    # ------------------------------------------------------------------ #
    def begin_shape(self, origin: tuple[int, int]) -> None:
        """Şekil çizimi için başlangıç noktasını kaydeder."""
        self._shape_origin = origin

    def shape_active(self) -> bool:
        return self._shape_origin is not None

    def preview_shape(self, tool: str, current: tuple[int, int],
                      color: tuple[int, int, int], thickness: int
                      ) -> tuple[np.ndarray, np.ndarray]:
        """Şekil önizlemesini geçici katmanlar üzerinde döndürür (kalıcı değil)."""
        canvas = self.canvas.copy()
        mask = self.mask.copy()
        if self._shape_origin is not None:
            self._render_shape(canvas, mask, tool, self._shape_origin,
                               current, color, thickness)
        return canvas, mask

    def commit_shape(self, tool: str, current: tuple[int, int],
                     color: tuple[int, int, int], thickness: int) -> None:
        """Önizlenen şekli kalıcı olarak tuvale işler."""
        if self._shape_origin is None:
            return
        self._snapshot()
        self._render_shape(self.canvas, self.mask, tool, self._shape_origin,
                           current, color, thickness)
        self._shape_origin = None

    @staticmethod
    def _render_shape(canvas: np.ndarray, mask: np.ndarray, tool: str,
                      p1: tuple[int, int], p2: tuple[int, int],
                      color: tuple[int, int, int], thickness: int) -> None:
        """Verilen iki nokta arasında istenen şekli çizer."""
        if tool == "Line":
            cv2.line(canvas, p1, p2, color, thickness, cv2.LINE_AA)
            cv2.line(mask, p1, p2, 255, thickness, cv2.LINE_AA)
        elif tool == "Rectangle":
            cv2.rectangle(canvas, p1, p2, color, thickness, cv2.LINE_AA)
            cv2.rectangle(mask, p1, p2, 255, thickness, cv2.LINE_AA)
        elif tool == "Circle":
            radius = int(np.hypot(p2[0] - p1[0], p2[1] - p1[1]))
            cv2.circle(canvas, p1, radius, color, thickness, cv2.LINE_AA)
            cv2.circle(mask, p1, radius, 255, thickness, cv2.LINE_AA)
        elif tool == "Triangle":
            apex = (p1[0], p2[1] - 2 * (p2[1] - p1[1]))
            # p1 başlangıç (tepe), tabanı imleç hizasında simetrik kur.
            dx = p2[0] - p1[0]
            pts = np.array([
                [p1[0], p1[1]],
                [p1[0] - dx, p2[1]],
                [p1[0] + dx, p2[1]],
            ], dtype=np.int32)
            cv2.polylines(canvas, [pts], True, color, thickness, cv2.LINE_AA)
            cv2.polylines(mask, [pts], True, 255, thickness, cv2.LINE_AA)

    # ------------------------------------------------------------------ #
    #  Genel işlemler
    # ------------------------------------------------------------------ #
    def clear(self) -> None:
        """Tuvali tamamen temizler (geri alınabilir)."""
        self._snapshot()
        self.canvas[:] = 0
        self.mask[:] = 0
        self._last_point = None
        self._shape_origin = None

    def is_empty(self) -> bool:
        return not self.mask.any()

    def composite(self, frame: np.ndarray,
                  canvas: np.ndarray | None = None,
                  mask: np.ndarray | None = None) -> np.ndarray:
        """Çizim katmanını kamera karesi üzerine bindirir."""
        canvas = self.canvas if canvas is None else canvas
        mask = self.mask if mask is None else mask
        bool_mask = mask.astype(bool)
        frame[bool_mask] = canvas[bool_mask]
        return frame

    def render_artwork(self, background: tuple[int, int, int] = (255, 255, 255)
                       ) -> np.ndarray:
        """Çizimi düz bir arka plan üzerine yerleştirip kaydetmeye hazırlar."""
        art = np.full((self.height, self.width, 3), background, dtype=np.uint8)
        bool_mask = self.mask.astype(bool)
        art[bool_mask] = self.canvas[bool_mask]
        return art

    def save(self, directory: str, ext: str = "png") -> str:
        """Çizimi beyaz arka plan üzerinde belirtilen klasöre kaydeder."""
        artwork = self.render_artwork()
        return save_image(artwork, directory, ext)
