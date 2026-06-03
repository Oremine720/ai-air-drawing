"""MediaPipe Tasks tabanlı el takip modülü.

MediaPipe'ın yeni sürümlerinde (0.10.18+) eski ``mp.solutions.hands`` API'si
kaldırılmıştır. Bu modül, güncel ve geleceğe dönük **MediaPipe Tasks** API'sini
(``HandLandmarker``) kullanır. Gerekli model dosyası (`hand_landmarker.task`)
ilk çalıştırmada otomatik olarak indirilir.

``HandTracker`` sınıfı, ham kamera karesini alır, elleri algılar ve uygulamanın
geri kalanının kolayca kullanabileceği ``Hand`` nesnelerine dönüştürür.
"""

from __future__ import annotations

import os
import time
import urllib.request
from dataclasses import dataclass, field

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from utils import ensure_dir

# Resmî, önceden eğitilmiş el modeli (float16) ve indirileceği konum.
_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
_MODEL_PATH = os.path.join("assets", "hand_landmarker.task")

# MediaPipe el noktası indeksleri (okunabilirlik için isimlendirildi)
WRIST = 0
THUMB_TIP = 4
THUMB_IP = 3
INDEX_TIP = 8
INDEX_PIP = 6
MIDDLE_TIP = 12
MIDDLE_PIP = 10
RING_TIP = 16
RING_PIP = 14
PINKY_TIP = 20
PINKY_PIP = 18

_FINGER_TIPS = (THUMB_TIP, INDEX_TIP, MIDDLE_TIP, RING_TIP, PINKY_TIP)
_FINGER_PIPS = (THUMB_IP, INDEX_PIP, MIDDLE_PIP, RING_PIP, PINKY_PIP)


def _ensure_model(path: str = _MODEL_PATH) -> str:
    """Model dosyasını yoksa indirir ve yolunu döndürür."""
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    ensure_dir(os.path.dirname(path) or ".")
    print("Hand landmark modeli indiriliyor (ilk calistirma)...")
    try:
        urllib.request.urlretrieve(_MODEL_URL, path)
    except Exception as exc:  # ağ hatası vb.
        raise RuntimeError(
            f"Model indirilemedi: {exc}\nElle indirip '{path}' konumuna "
            f"koyabilirsiniz:\n{_MODEL_URL}") from exc
    print(f"Model hazir: {path}")
    return path


@dataclass
class Hand:
    """Algılanan tek bir eli temsil eder.

    ``landmarks`` listesi 21 adet (x, y) piksel koordinatı içerir.
    """

    landmarks: list[tuple[int, int]]
    handedness: str  # "Left" veya "Right"
    fingers_up: list[bool] = field(default_factory=list)

    def point(self, index: int) -> tuple[int, int]:
        """İstenen el noktasının piksel koordinatını döndürür."""
        return self.landmarks[index]

    @property
    def index_tip(self) -> tuple[int, int]:
        return self.landmarks[INDEX_TIP]

    @property
    def thumb_tip(self) -> tuple[int, int]:
        return self.landmarks[THUMB_TIP]

    @property
    def fingers_count(self) -> int:
        """Açık (yukarıda) olan parmak sayısını döndürür."""
        return sum(self.fingers_up)


class HandTracker:
    """MediaPipe Tasks HandLandmarker'ı saran yüksek seviyeli el takipçisi."""

    def __init__(
        self,
        max_hands: int = 2,
        detection_confidence: float = 0.6,
        tracking_confidence: float = 0.5,
        model_path: str | None = None,
    ) -> None:
        """
        Args:
            max_hands: Aynı anda takip edilecek maksimum el sayısı.
            detection_confidence: Algılama için minimum güven eşiği.
            tracking_confidence: Takip için minimum güven eşiği.
            model_path: Özel model yolu (varsayılan otomatik indirilen).
        """
        model = _ensure_model(model_path or _MODEL_PATH)
        options = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=model),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=max_hands,
            min_hand_detection_confidence=detection_confidence,
            min_hand_presence_confidence=detection_confidence,
            min_tracking_confidence=tracking_confidence,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        # VIDEO modu, artan (monotonik) zaman damgası bekler.
        self._last_ts_ms = -1

    def _next_timestamp(self) -> int:
        """Kesinlikle artan bir milisaniye zaman damgası üretir."""
        ts = int(time.perf_counter() * 1000)
        if ts <= self._last_ts_ms:
            ts = self._last_ts_ms + 1
        self._last_ts_ms = ts
        return ts

    def process(self, frame_bgr: np.ndarray) -> list[Hand]:
        """Bir kareyi işler ve algılanan ``Hand`` nesnelerini döndürür."""
        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(
            mp_image, self._next_timestamp())

        hands: list[Hand] = []
        if not result.hand_landmarks:
            return hands

        for idx, hand_landmarks in enumerate(result.hand_landmarks):
            label = "Right"
            if idx < len(result.handedness) and result.handedness[idx]:
                label = result.handedness[idx][0].category_name

            landmarks = [
                (int(lm.x * w), int(lm.y * h)) for lm in hand_landmarks
            ]
            hand = Hand(landmarks=landmarks, handedness=label)
            hand.fingers_up = self._compute_fingers_up(hand)
            hands.append(hand)
        return hands

    @staticmethod
    def _compute_fingers_up(hand: Hand) -> list[bool]:
        """Her parmağın açık olup olmadığını belirler.

        İşaret/orta/yüzük/serçe parmakları için uç noktanın PIP ekleminden
        yukarıda olması (daha küçük y) açık kabul edilir. Başparmak için ise
        el yönüne (sağ/sol) göre yatay (x) karşılaştırma yapılır.
        """
        lm = hand.landmarks
        fingers: list[bool] = []

        # Başparmak - yatay eksende değerlendirilir
        if hand.handedness == "Right":
            fingers.append(lm[THUMB_TIP][0] < lm[THUMB_IP][0])
        else:
            fingers.append(lm[THUMB_TIP][0] > lm[THUMB_IP][0])

        # Diğer dört parmak - dikey eksende değerlendirilir
        for tip, pip in zip(_FINGER_TIPS[1:], _FINGER_PIPS[1:]):
            fingers.append(lm[tip][1] < lm[pip][1])

        return fingers

    def close(self) -> None:
        """MediaPipe kaynaklarını serbest bırakır."""
        self._landmarker.close()

    def __enter__(self) -> "HandTracker":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
