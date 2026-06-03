"""Modern, OpenCV tabanlı kullanıcı arayüzü katmanı.

``UI`` sınıfı; renk paleti, kalınlık seçimi, araç/şekil butonları, eylem
butonları (Temizle, Kaydet, Geri Al, Yinele, Tema), bilgi paneli ve
geçici bildirimleri yönetir. Butonlar, "SELECT" hareketiyle (işaret + orta
parmak) imleç bir butonun üzerinde kısa süre bekletildiğinde (dwell)
tetiklenir.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import cv2
import numpy as np

from utils import COLORS, THICKNESS_LEVELS, TOOLS, overlay_alpha


# Tema renk paletleri (BGR)
THEMES = {
    "dark": {
        "panel": (32, 30, 28),
        "panel_alt": (52, 48, 44),
        "text": (235, 235, 235),
        "text_dim": (170, 170, 170),
        "accent": (231, 180, 60),
        "border": (90, 86, 80),
        "good": (113, 204, 46),
    },
    "light": {
        "panel": (245, 245, 245),
        "panel_alt": (225, 225, 225),
        "text": (40, 40, 40),
        "text_dim": (110, 110, 110),
        "accent": (200, 120, 30),
        "border": (180, 180, 180),
        "good": (60, 160, 40),
    },
}


@dataclass
class Button:
    """Tıklanabilir bir arayüz öğesi."""

    bid: str               # benzersiz kimlik (örn. "color:Red")
    rect: tuple[int, int, int, int]  # (x, y, w, h)
    label: str = ""
    swatch: tuple[int, int, int] | None = None  # renk önizleme kutusu

    def contains(self, point: tuple[int, int]) -> bool:
        x, y, w, h = self.rect
        return x <= point[0] <= x + w and y <= point[1] <= y + h

    @property
    def center(self) -> tuple[int, int]:
        x, y, w, h = self.rect
        return x + w // 2, y + h // 2


class UI:
    """Tüm arayüz çizimini ve etkileşimini yöneten sınıf."""

    def __init__(self, width: int, height: int,
                 dwell_seconds: float = 0.5,
                 cooldown_seconds: float = 0.6) -> None:
        self.width = width
        self.height = height
        self.theme_name = "dark"
        self.dwell_seconds = dwell_seconds
        self.cooldown_seconds = cooldown_seconds

        self.buttons: list[Button] = []
        self._build_layout()

        # Dwell (bekleme ile tıklama) durumu
        self._hover_id: str | None = None
        self._hover_start: float = 0.0
        self._last_fire_time: float = 0.0

        # Bildirim durumu
        self._notification: str = ""
        self._notification_until: float = 0.0

    # ------------------------------------------------------------------ #
    #  Yerleşim (layout) kurulumu
    # ------------------------------------------------------------------ #
    def _build_layout(self) -> None:
        """Tüm butonların ekran üzerindeki konumlarını hesaplar."""
        self.buttons.clear()
        pad = 10
        size = 46
        x = pad
        y = pad

        # 1) Renk paleti
        for name, color in COLORS.items():
            self.buttons.append(
                Button(bid=f"color:{name}", rect=(x, y, size, size),
                       label=name, swatch=color))
            x += size + 8

        x += 16  # ayraç
        # 2) Kalem kalınlıkları
        for label in THICKNESS_LEVELS:
            self.buttons.append(
                Button(bid=f"thick:{label}", rect=(x, y, size, size),
                       label=label[0]))  # T / M / B
            x += size + 8

        x += 16
        # 3) Araç / şekil butonları
        tool_icons = {"Free": "~", "Line": "/", "Rectangle": "[]",
                      "Circle": "O", "Triangle": "^"}
        for tool in TOOLS:
            self.buttons.append(
                Button(bid=f"tool:{tool}", rect=(x, y, size, size),
                       label=tool_icons.get(tool, tool[0])))
            x += size + 8

        # 4) Eylem butonları - sağ üst köşeye yaslı
        actions = [("undo", "<"), ("redo", ">"), ("clear", "CLR"),
                   ("save", "SAVE"), ("theme", "THM")]
        ax = self.width - pad
        for bid, label in reversed(actions):
            w = 70 if len(label) > 1 else size
            ax -= w
            self.buttons.append(
                Button(bid=f"action:{bid}", rect=(ax, y, w, size),
                       label=label))
            ax -= 8

    # ------------------------------------------------------------------ #
    #  Etkileşim
    # ------------------------------------------------------------------ #
    def update_hover(self, cursor: tuple[int, int] | None,
                     active: bool) -> str | None:
        """İmleç durumunu işler ve tetiklenen butonun kimliğini döndürür.

        Args:
            cursor: İmleç koordinatı (SELECT modunda) veya None.
            active: İmlecin seçim için aktif olup olmadığı.

        Returns:
            Tetiklenen butonun ``bid`` değeri ya da None.
        """
        now = time.time()
        if not active or cursor is None:
            self._hover_id = None
            return None

        hovered = next((b for b in self.buttons if b.contains(cursor)), None)
        if hovered is None:
            self._hover_id = None
            return None

        # Aynı buton üzerinde bekleme süresini ölç
        if hovered.bid != self._hover_id:
            self._hover_id = hovered.bid
            self._hover_start = now
            return None

        if now - self._last_fire_time < self.cooldown_seconds:
            return None

        if now - self._hover_start >= self.dwell_seconds:
            self._last_fire_time = now
            self._hover_start = now
            return hovered.bid
        return None

    def hover_progress(self) -> float:
        """Aktif butonun dwell ilerlemesini [0, 1] aralığında döndürür."""
        if self._hover_id is None:
            return 0.0
        denom = max(self.dwell_seconds, 1e-6)
        return min(1.0, (time.time() - self._hover_start) / denom)

    def toggle_theme(self) -> None:
        self.theme_name = "light" if self.theme_name == "dark" else "dark"

    def notify(self, message: str, duration: float = 2.0) -> None:
        """Ekranda geçici bir bildirim gösterir."""
        self._notification = message
        self._notification_until = time.time() + duration

    # ------------------------------------------------------------------ #
    #  Çizim
    # ------------------------------------------------------------------ #
    def draw(self, frame: np.ndarray, *, fps: float, color_name: str,
             color: tuple[int, int, int], tool: str, thickness_label: str,
             mode: str, cursor: tuple[int, int] | None) -> None:
        """Tüm arayüzü kare üzerine çizer."""
        theme = THEMES[self.theme_name]
        self._draw_top_bar(frame, theme, color_name, tool, thickness_label)
        self._draw_info_panel(frame, theme, fps, color_name, color, tool,
                              thickness_label, mode)
        self._draw_cursor(frame, theme, cursor, mode, color)
        self._draw_notification(frame, theme)

    def _draw_top_bar(self, frame, theme, color_name, tool,
                      thickness_label) -> None:
        """Üst araç çubuğunu ve butonları çizer."""
        # Yarı saydam arka plan şeridi
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (self.width, 66), theme["panel"], -1)
        cv2.addWeighted(overlay, 0.82, frame, 0.18, 0, frame)

        for btn in self.buttons:
            x, y, w, h = btn.rect
            selected = (
                btn.bid == f"color:{color_name}"
                or btn.bid == f"tool:{tool}"
                or btn.bid == f"thick:{thickness_label}"
            )
            # Buton zemini
            bg = btn.swatch if btn.swatch else theme["panel_alt"]
            cv2.rectangle(frame, (x, y), (x + w, y + h), bg, -1, cv2.LINE_AA)

            # Seçili öğe için vurgulu çerçeve
            border = theme["accent"] if selected else theme["border"]
            cv2.rectangle(frame, (x, y), (x + w, y + h), border,
                          2 if selected else 1, cv2.LINE_AA)

            # Etiket (renk kutuları hariç)
            if not btn.swatch and btn.label:
                self._put_centered(frame, btn.label, btn.rect, theme["text"],
                                   0.5)

        self._draw_hover_ring(frame, theme)

    def _draw_hover_ring(self, frame, theme) -> None:
        """Dwell ilerlemesini gösteren dairesel göstergeyi çizer."""
        if self._hover_id is None:
            return
        btn = next((b for b in self.buttons if b.bid == self._hover_id), None)
        if btn is None:
            return
        progress = self.hover_progress()
        cx, cy = btn.center
        radius = 16
        cv2.ellipse(frame, (cx, cy), (radius, radius), -90, 0,
                    int(360 * progress), theme["accent"], 3, cv2.LINE_AA)

    def _draw_info_panel(self, frame, theme, fps, color_name, color, tool,
                         thickness_label, mode) -> None:
        """Sol-alt köşede durum bilgisi panelini çizer."""
        px, py, pw, ph = 10, self.height - 156, 260, 146
        overlay = frame.copy()
        cv2.rectangle(overlay, (px, py), (px + pw, py + ph),
                      theme["panel"], -1)
        cv2.addWeighted(overlay, 0.78, frame, 0.22, 0, frame)
        cv2.rectangle(frame, (px, py), (px + pw, py + ph),
                      theme["border"], 1, cv2.LINE_AA)

        fps_color = theme["good"] if fps >= 30 else (60, 76, 231)
        lines = [
            (f"FPS : {fps:5.1f}", fps_color),
            (f"Tool: {tool}", theme["text"]),
            (f"Size: {thickness_label}", theme["text"]),
            (f"Mode: {mode}", theme["text_dim"]),
        ]
        ty = py + 26
        for text, col in lines:
            cv2.putText(frame, text, (px + 14, ty),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, col, 1, cv2.LINE_AA)
            ty += 25

        # Kalıcı kullanım ipucu
        cv2.putText(frame, "Menu icin 2 parmak kaldir", (px + 14, ty + 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, theme["accent"], 1,
                    cv2.LINE_AA)

        # Aktif renk önizlemesi
        cv2.rectangle(frame, (px + pw - 42, py + 12),
                      (px + pw - 14, py + 40), color, -1, cv2.LINE_AA)
        cv2.rectangle(frame, (px + pw - 42, py + 12),
                      (px + pw - 14, py + 40), theme["border"], 1, cv2.LINE_AA)
        cv2.putText(frame, color_name, (px + pw - 70, py + 58),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, theme["text_dim"], 1,
                    cv2.LINE_AA)

    def _draw_cursor(self, frame, theme, cursor, mode, color) -> None:
        """El imlecini moda göre farklı şekilde çizer."""
        if cursor is None:
            return
        if mode == "DRAW":
            cv2.circle(frame, cursor, 8, color, -1, cv2.LINE_AA)
            cv2.circle(frame, cursor, 9, (255, 255, 255), 1, cv2.LINE_AA)
        elif mode == "ERASE":
            cv2.circle(frame, cursor, 22, (255, 255, 255), 2, cv2.LINE_AA)
            cv2.circle(frame, cursor, 2, (255, 255, 255), -1, cv2.LINE_AA)
        elif mode == "SELECT":
            cv2.drawMarker(frame, cursor, theme["accent"],
                           cv2.MARKER_CROSS, 22, 2, cv2.LINE_AA)
        else:
            cv2.circle(frame, cursor, 6, theme["text_dim"], 1, cv2.LINE_AA)

    def _draw_notification(self, frame, theme) -> None:
        """Süresi dolmamış bildirimi ekranın ortasında gösterir."""
        if time.time() > self._notification_until or not self._notification:
            return
        text = self._notification
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
        cx = (self.width - tw) // 2
        cy = self.height - 60
        overlay = frame.copy()
        cv2.rectangle(overlay, (cx - 20, cy - th - 14),
                      (cx + tw + 20, cy + 14), theme["panel"], -1)
        cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)
        cv2.rectangle(frame, (cx - 20, cy - th - 14),
                      (cx + tw + 20, cy + 14), theme["accent"], 1, cv2.LINE_AA)
        cv2.putText(frame, text, (cx, cy), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                    theme["text"], 2, cv2.LINE_AA)

    @staticmethod
    def _put_centered(frame, text, rect, color, scale) -> None:
        """Metni verilen dikdörtgenin ortasına yazar."""
        x, y, w, h = rect
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
        tx = x + (w - tw) // 2
        ty = y + (h + th) // 2
        cv2.putText(frame, text, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, scale,
                    color, 1, cv2.LINE_AA)
