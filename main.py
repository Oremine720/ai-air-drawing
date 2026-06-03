"""AI Sanal Ressam - Uygulama giriş noktası.

Webcam görüntüsü üzerinden el hareketleriyle çizim yapmayı sağlayan
gerçek zamanlı uygulama. Tüm bileşenleri (el takibi, hareket çözümleme,
tuval, arayüz) bir araya getirir ve ana döngüyü yönetir.

Klavye kısayolları:
    q / ESC : Çıkış            c : Tuvali temizle
    s       : PNG kaydet       j : JPG kaydet
    z       : Geri al          y : Yinele
    t       : Tema değiştir    h : Yardımı göster/gizle
    1/2/3   : İnce/Orta/Kalın  m : Aracı değiştir
"""

from __future__ import annotations

import argparse
import sys

import cv2

from drawing_canvas import DrawingCanvas
from gesture_controller import GestureController, GestureMode
from hand_tracker import HandTracker
from ui import UI
from utils import COLORS, THICKNESS_LEVELS, TOOLS, FPSCounter, ensure_dir

WINDOW_NAME = "AI Sanal Ressam | AI Air Drawing"
DRAWINGS_DIR = "drawings"

# Renkler için klavye kısayolları (k = blacK, CMYK kuralı)
COLOR_KEYS = {
    "r": "Red", "b": "Blue", "g": "Green",
    "y": "Yellow", "p": "Purple", "k": "Black",
}


class AirDrawingApp:
    """Uygulamanın tüm yaşam döngüsünü yöneten ana sınıf."""

    def __init__(self, camera_index: int = 0, width: int = 1280,
                 height: int = 720, max_hands: int = 2) -> None:
        self.cap = self._open_camera(camera_index, width, height)
        # Kameranın gerçekte sağladığı çözünürlüğü kullan.
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or width
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or height

        self.tracker = HandTracker(max_hands=max_hands)
        self.controllers = [GestureController() for _ in range(max_hands)]
        self.canvas = DrawingCanvas(self.width, self.height)
        self.ui = UI(self.width, self.height)
        self.fps_counter = FPSCounter()

        # Aktif çizim ayarları
        self.color_name = "Red"
        self.color = COLORS[self.color_name]
        self.thickness_label = "Medium"
        self.tool = "Free"

        # Durum bayrakları
        self._drawing = False
        self._erasing = False
        self._shape_current: tuple[int, int] | None = None
        self._shape_preview = None
        self._show_help = False
        self._primary_cursor: tuple[int, int] | None = None

        ensure_dir(DRAWINGS_DIR)

    # ------------------------------------------------------------------ #
    #  Kurulum
    # ------------------------------------------------------------------ #
    @staticmethod
    def _open_camera(index: int, width: int, height: int) -> cv2.VideoCapture:
        """Kamerayı açar; başarısız olursa anlamlı bir hata fırlatır."""
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)  # Windows için DSHOW
        if not cap.isOpened():
            cap = cv2.VideoCapture(index)  # yedek arka uç
        if not cap.isOpened():
            raise RuntimeError(
                f"Kamera açılamadı (index={index}). Bağlantıyı kontrol edin.")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        cap.set(cv2.CAP_PROP_FPS, 30)
        return cap

    @property
    def thickness(self) -> int:
        return THICKNESS_LEVELS[self.thickness_label]

    @property
    def eraser_thickness(self) -> int:
        return max(self.thickness * 3, 38)

    # ------------------------------------------------------------------ #
    #  Ana döngü
    # ------------------------------------------------------------------ #
    def run(self) -> None:
        """Uygulamayı başlatır ve kapanana kadar çalıştırır."""
        cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WINDOW_NAME, self.width, self.height)
        self.ui.notify("Hosgeldiniz! Cizmek icin isaret parmaginizi kaldirin",
                       3.0)
        try:
            while True:
                ok, frame = self.cap.read()
                if not ok:
                    print("Kameradan kare okunamadi.", file=sys.stderr)
                    break

                frame = cv2.flip(frame, 1)  # ayna görüntüsü
                hands = self.tracker.process(frame)
                mode_str = self._update(hands)

                self._render(frame, mode_str)
                cv2.imshow(WINDOW_NAME, frame)

                if not self._handle_keyboard():
                    break
                # Pencere kapatma düğmesi kontrolü
                if cv2.getWindowProperty(WINDOW_NAME,
                                         cv2.WND_PROP_VISIBLE) < 1:
                    break
        finally:
            self.cleanup()

    def _update(self, hands) -> str:
        """Hareketleri çözümler, arayüz ve çizimi günceller; mod adını döndürür."""
        states = []
        for i, hand in enumerate(hands[:len(self.controllers)]):
            states.append(self.controllers[i].update(hand))
        for i in range(len(hands), len(self.controllers)):
            self.controllers[i].reset()

        # 1) Arayüz seçimi - SELECT modundaki ilk eli kullan
        select_state = next(
            (s for s in states if s.mode == GestureMode.SELECT), None)
        cursor = select_state.cursor if select_state else None
        fired = self.ui.update_hover(cursor, select_state is not None)
        if fired:
            self._handle_action(fired)

        # 2) Çizim - birincil el (ilk algılanan)
        self._shape_preview = None
        if states:
            self._primary_cursor = states[0].cursor
            return self._handle_drawing(states[0])
        # El yoksa devam eden vuruşları kapat
        self._primary_cursor = None
        self._finish_active_stroke()
        return "IDLE"

    def _handle_drawing(self, state) -> str:
        """Birincil elin durumuna göre tuval üzerinde işlem yapar."""
        mode = state.mode
        cursor = state.cursor

        if mode == GestureMode.DRAW:
            if self.tool == "Free":
                if not self._drawing:
                    self.canvas.begin_stroke()
                    self._drawing = True
                self.canvas.draw_to(cursor, self.color, self.thickness)
            else:  # şekil aracı
                if not self.canvas.shape_active():
                    self.canvas.begin_shape(cursor)
                self._shape_current = cursor
                self._shape_preview = self.canvas.preview_shape(
                    self.tool, cursor, self.color, self.thickness)
            return "DRAW"

        if mode == GestureMode.ERASE:
            if not self._erasing:
                self.canvas.begin_stroke()
                self._erasing = True
            self.canvas.erase_to(cursor, self.eraser_thickness)
            return "ERASE"

        # DRAW/ERASE dışındaki modlar: devam eden işlemleri sonlandır
        self._finish_active_stroke()
        return "SELECT" if mode == GestureMode.SELECT else "IDLE"

    def _finish_active_stroke(self) -> None:
        """Aktif serbest çizim, silme veya şekil işlemini tamamlar."""
        if self._drawing:
            self.canvas.end_stroke()
            self._drawing = False
        if self._erasing:
            self.canvas.end_stroke()
            self._erasing = False
        if self.canvas.shape_active() and self._shape_current is not None:
            self.canvas.commit_shape(self.tool, self._shape_current,
                                     self.color, self.thickness)
            self._shape_current = None

    # ------------------------------------------------------------------ #
    #  Eylemler
    # ------------------------------------------------------------------ #
    def _handle_action(self, bid: str) -> None:
        """Arayüz butonundan gelen komutu işler."""
        kind, _, value = bid.partition(":")
        if kind == "color":
            self.color_name = value
            self.color = COLORS[value]
            self.ui.notify(f"Renk: {value}")
        elif kind == "thick":
            label = next(k for k in THICKNESS_LEVELS if k.startswith(value)
                         or k[0] == value)
            self.thickness_label = label
            self.ui.notify(f"Kalinlik: {label}")
        elif kind == "tool":
            self.tool = value
            self.ui.notify(f"Arac: {value}")
        elif kind == "action":
            self._handle_named_action(value)

    def _handle_named_action(self, name: str) -> None:
        """Geri al / yinele / temizle / kaydet / tema eylemleri."""
        if name == "undo":
            self.ui.notify("Geri alindi" if self.canvas.undo()
                           else "Geri alinacak islem yok")
        elif name == "redo":
            self.ui.notify("Yinelendi" if self.canvas.redo()
                           else "Yinelenecek islem yok")
        elif name == "clear":
            self.canvas.clear()
            self.ui.notify("Tuval temizlendi")
        elif name == "save":
            self._save("png")
        elif name == "theme":
            self.ui.toggle_theme()
            self.ui.notify(f"Tema: {self.ui.theme_name}")

    def _save(self, ext: str) -> None:
        """Çizimi kaydeder ve sonucu bildirir."""
        if self.canvas.is_empty():
            self.ui.notify("Tuval bos - kaydedilecek cizim yok")
            return
        try:
            path = self.canvas.save(DRAWINGS_DIR, ext)
            self.ui.notify(f"Kaydedildi: {path.split(chr(92))[-1]}")
            print(f"Cizim kaydedildi: {path}")
        except (IOError, ValueError) as exc:
            self.ui.notify("Kayit hatasi!")
            print(f"Kayit hatasi: {exc}", file=sys.stderr)

    # ------------------------------------------------------------------ #
    #  Çizim (render)
    # ------------------------------------------------------------------ #
    def _render(self, frame, mode_str: str) -> None:
        """Tuvali ve arayüzü kare üzerine bindirir."""
        if self._shape_preview is not None:
            canvas_layer, mask_layer = self._shape_preview
            self.canvas.composite(frame, canvas_layer, mask_layer)
        else:
            self.canvas.composite(frame)

        fps = self.fps_counter.update()
        self.ui.draw(
            frame,
            fps=fps,
            color_name=self.color_name,
            color=self.color,
            tool=self.tool,
            thickness_label=self.thickness_label,
            mode=mode_str,
            cursor=self._primary_cursor,
        )
        if self._show_help:
            self._draw_help(frame)

    def _draw_help(self, frame) -> None:
        """Klavye kısayolları yardımını çizer."""
        lines = [
            "KLAVYE KISAYOLLARI",
            "q/ESC: Cikis    c: Temizle",
            "s: PNG    j: JPG kaydet",
            "z: Geri al    x: Yinele",
            "t: Tema    m: Arac degistir",
            "1/2/3: Ince/Orta/Kalin",
            "Renk: r/b/g/y/p/k",
            "",
            "HAREKETLER",
            "Isaret parmagi: Ciz",
            "Isaret+Orta: Menu sec (bekle)",
            "Basparmak+Isaret (pinch): Sil",
        ]
        x, y = self.width // 2 - 150, 110
        overlay = frame.copy()
        cv2.rectangle(overlay, (x - 20, y - 30),
                      (x + 320, y + len(lines) * 24), (30, 30, 30), -1)
        cv2.addWeighted(overlay, 0.8, frame, 0.2, 0, frame)
        for line in lines:
            cv2.putText(frame, line, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (235, 235, 235), 1, cv2.LINE_AA)
            y += 24

    # ------------------------------------------------------------------ #
    #  Klavye
    # ------------------------------------------------------------------ #
    def _handle_keyboard(self) -> bool:
        """Klavye girdisini işler. Çıkış istenirse False döndürür."""
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):  # q veya ESC
            return False
        if key == ord("c"):
            self.canvas.clear()
            self.ui.notify("Tuval temizlendi")
        elif key == ord("s"):
            self._save("png")
        elif key == ord("j"):
            self._save("jpg")
        elif key == ord("z"):
            self.canvas.undo()
            self.ui.notify("Geri alindi")
        elif key == ord("x"):
            self.canvas.redo()
            self.ui.notify("Yinelendi")
        elif key == ord("t"):
            self.ui.toggle_theme()
        elif key == ord("h"):
            self._show_help = not self._show_help
        elif key == ord("m"):
            idx = (TOOLS.index(self.tool) + 1) % len(TOOLS)
            self.tool = TOOLS[idx]
            self.ui.notify(f"Arac: {self.tool}")
        elif key in (ord("1"), ord("2"), ord("3")):
            label = list(THICKNESS_LEVELS)[key - ord("1")]
            self.thickness_label = label
            self.ui.notify(f"Kalinlik: {label}")
        elif chr(key) in COLOR_KEYS:
            self.color_name = COLOR_KEYS[chr(key)]
            self.color = COLORS[self.color_name]
            self.ui.notify(f"Renk: {self.color_name}")
        return True

    def cleanup(self) -> None:
        """Tüm kaynakları serbest bırakır."""
        self.cap.release()
        self.tracker.close()
        cv2.destroyAllWindows()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="AI Sanal Ressam - El hareketleriyle cizim uygulamasi")
    parser.add_argument("--camera", type=int, default=0,
                        help="Kamera indeksi (varsayilan: 0)")
    parser.add_argument("--width", type=int, default=1280,
                        help="Kamera genisligi (varsayilan: 1280)")
    parser.add_argument("--height", type=int, default=720,
                        help="Kamera yuksekligi (varsayilan: 720)")
    parser.add_argument("--max-hands", type=int, default=2,
                        help="Maksimum el sayisi (varsayilan: 2)")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        app = AirDrawingApp(camera_index=args.camera, width=args.width,
                            height=args.height, max_hands=args.max_hands)
    except RuntimeError as exc:
        print(f"Baslatma hatasi: {exc}", file=sys.stderr)
        return 1
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
