"""El hareketlerini uygulama komutlarına çeviren modül.

``GestureController`` tek bir ``Hand`` nesnesini alır ve onu anlamlı bir
moda (çizim, silme, seçim, boşta) dönüştürür. Ayrıca işaret parmağı
ucunu yumuşatılmış bir imleç koordinatına çevirir.

Tanımlı hareketler:
    * DRAW   : Yalnızca işaret parmağı yukarıda.
    * ERASE  : Başparmak ve işaret parmağı birbirine yakın (pinch).
    * SELECT : İşaret + orta parmak yukarıda (menülerde imleç, çizmez).
    * IDLE   : Diğer tüm durumlar.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

from hand_tracker import Hand, INDEX_TIP, THUMB_TIP
from utils import PointSmoother, distance


class GestureMode(Enum):
    """Bir elin bulunabileceği etkileşim modları."""

    IDLE = auto()
    DRAW = auto()
    ERASE = auto()
    SELECT = auto()


@dataclass
class GestureState:
    """Tek bir kare için çözümlenmiş hareket durumu."""

    mode: GestureMode
    cursor: tuple[int, int]
    pinch_distance: float
    fingers_up: list[bool]


class GestureController:
    """Ham el verisini yüksek seviyeli hareket durumlarına dönüştürür."""

    def __init__(
        self,
        pinch_threshold: int = 45,
        smoothing_alpha: float = 0.45,
    ) -> None:
        """
        Args:
            pinch_threshold: Silgi modunu tetikleyen başparmak-işaret mesafesi.
            smoothing_alpha: İmleç yumuşatma katsayısı (0-1).
        """
        self.pinch_threshold = pinch_threshold
        self._smoother = PointSmoother(alpha=smoothing_alpha)

    def reset(self) -> None:
        """El kaybolduğunda yumuşatıcıyı sıfırlar (zıplamayı önler)."""
        self._smoother.reset()

    def update(self, hand: Hand) -> GestureState:
        """Bir el için hareket durumunu hesaplar."""
        index_tip = hand.point(INDEX_TIP)
        thumb_tip = hand.point(THUMB_TIP)
        cursor = self._smoother.update(index_tip)
        pinch = distance(index_tip, thumb_tip)

        mode = self._classify(hand, pinch)
        return GestureState(
            mode=mode,
            cursor=cursor,
            pinch_distance=pinch,
            fingers_up=hand.fingers_up,
        )

    def _classify(self, hand: Hand, pinch: float) -> GestureMode:
        """Parmak durumuna göre etkileşim modunu belirler."""
        # fingers_up: [thumb, index, middle, ring, pinky]
        _, index, middle, ring, pinky = hand.fingers_up

        # Silgi: başparmak ve işaret parmağı birbirine değecek kadar yakın.
        if pinch < self.pinch_threshold and index:
            return GestureMode.ERASE

        # Seçim/imleç: işaret + orta parmak yukarıda (çizim yapılmaz).
        if index and middle and not ring and not pinky:
            return GestureMode.SELECT

        # Çizim: yalnızca işaret parmağı yukarıda.
        if index and not middle and not ring and not pinky:
            return GestureMode.DRAW

        return GestureMode.IDLE
