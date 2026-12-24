"""Live video in the window. The frame is shrunk here, the graphics card puts it into a texture."""

from __future__ import annotations

import weakref
from collections.abc import Callable

import cv2
import numpy as np
from PySide6.QtCore import Property, QRectF, Signal
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickItem, QQuickWindow, QSGSimpleTextureNode
from shiboken6 import isValid

HAND_BONES = ((0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11), (11, 12),
              (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17))
BRASS, PALE = (65, 164, 217), (217, 224, 220)    # BGR

# Source name -> a function that returns (frame version, frame or None).
sources: dict[str, Callable[[], tuple[int, np.ndarray | None]]] = {}


def hands() -> list:
    """Replaced by the shell with the hands of the gesture thread."""
    return []


def _corner(radius: int) -> np.ndarray:
    """Transparency of the top left corner: rounding without a separate layer."""
    y, x = np.mgrid[0:radius, 0:radius] + 0.5
    return np.clip(radius - np.hypot(radius - x, radius - y) + 0.5, 0.0, 1.0).astype(np.float32)[..., None]


class VideoView(QQuickItem):
    sourceChanged = Signal()
    mirrorChanged = Signal()
    radiusChanged = Signal()
    handsChanged = Signal()
    liveChanged = Signal()
    _all: weakref.WeakSet[VideoView] = weakref.WeakSet()

    def __init__(self, parent: QQuickItem | None = None) -> None:
        super().__init__(parent)
        self.setFlag(QQuickItem.Flag.ItemHasContents, True)
        self._source, self._mirror, self._radius, self._hands = "call", True, 10, False
        self._shown: tuple = ()
        self._image: QImage | None = None
        self._pixels: np.ndarray | None = None
        self._texture = self._node = None
        self._live = False
        VideoView._all.add(self)

    def _get_source(self) -> str:
        return self._source

    def _set_source(self, value: str) -> None:
        if value != self._source:
            self._source, self._shown = value, ()
            self.sourceChanged.emit()

    def _get_mirror(self) -> bool:
        return self._mirror

    def _set_mirror(self, value: bool) -> None:
        self._mirror, self._shown = value, ()
        self.mirrorChanged.emit()

    def _get_radius(self) -> int:
        return self._radius

    def _set_radius(self, value: int) -> None:
        self._radius, self._shown = value, ()
        self.radiusChanged.emit()

    def _get_hands(self) -> bool:
        return self._hands

    def _set_hands(self, value: bool) -> None:
        self._hands = value
        self.handsChanged.emit()

    source = Property(str, _get_source, _set_source, notify=sourceChanged)
    mirror = Property(bool, _get_mirror, _set_mirror, notify=mirrorChanged)     # mirrored only for the person themselves
    radius = Property(int, _get_radius, _set_radius, notify=radiusChanged)
    showHands = Property(bool, _get_hands, _set_hands, notify=handsChanged)
    live = Property(bool, lambda self: self._live, notify=liveChanged)          # whether there is something to show

    @classmethod
    def refresh_all(cls) -> None:
        for view in list(cls._all):
            if not isValid(view):                # QML has already deleted the item, but the wrapper is still alive
                cls._all.discard(view)
                continue
            window = view.window()
            if window is not None and window.isVisible() and view.isVisible() and view.width() > 8:
                view._refresh(window)

    def _refresh(self, window: QQuickWindow) -> None:
        version, frame = sources[self._source]() if self._source in sources else (0, None)
        ratio = window.effectiveDevicePixelRatio()
        size = max(int(round(self.width() * ratio)), 2), max(int(round(self.height() * ratio)), 2)
        key = version, size
        if key == self._shown:
            return
        self._shown = key
        if (frame is not None) != self._live:
            self._live = frame is not None
            self.liveChanged.emit()
        if frame is None:
            self._image = None
            self.update()
            return
        pixels = self._draw(frame, size, int(self._radius * ratio))
        self._image = QImage(pixels.data, size[0], size[1], size[0] * 4, QImage.Format.Format_RGBA8888_Premultiplied)
        self._pixels = pixels                    # QImage does not copy the memory
        self.update()

    def _draw(self, frame: np.ndarray, size: tuple[int, int], radius: int) -> np.ndarray:
        height, width = frame.shape[:2]
        wanted = size[0] / size[1]               # crop the extra at the edges, keep the proportions
        if width / height > wanted:
            cut = int((width - height * wanted) / 2)
            frame = frame[:, cut:width - cut] if cut else frame
        else:
            cut = int((height - width / wanted) / 2)
            frame = frame[cut:height - cut] if cut else frame
        method = cv2.INTER_AREA if size[0] < frame.shape[1] else cv2.INTER_LINEAR
        small = cv2.resize(frame, size, interpolation=method)
        if self._mirror:
            small = cv2.flip(small, 1)
        if self._hands:
            self._draw_hands(small, size)
        pixels = cv2.cvtColor(small, cv2.COLOR_BGR2RGBA)
        radius = min(radius, size[0] // 2, size[1] // 2)
        if radius > 0:
            corner = _corner(radius)
            for rows, columns, part in ((slice(None, radius), slice(None, radius), corner),
                                        (slice(None, radius), slice(-radius, None), corner[:, ::-1]),
                                        (slice(-radius, None), slice(None, radius), corner[::-1]),
                                        (slice(-radius, None), slice(-radius, None), corner[::-1, ::-1])):
                pixels[rows, columns] = (pixels[rows, columns] * part).astype(np.uint8)
        return pixels

    @staticmethod
    def _draw_hands(image: np.ndarray, size: tuple[int, int]) -> None:
        thick = max(2, size[0] // 240)
        for hand in hands():
            points = [(int((1.0 - x) * size[0]), int(y * size[1])) for x, y in hand.points]
            for start, end in HAND_BONES:
                cv2.line(image, points[start], points[end], BRASS if hand.pose else PALE, thick, cv2.LINE_AA)

    def updatePaintNode(self, node: QSGSimpleTextureNode | None, _data: object) -> QSGSimpleTextureNode | None:
        """Called by Qt before the window is drawn."""
        if self._image is None:
            if node is not None:
                node.setRect(QRectF())           # no frame: keep the node but draw nothing
            return node
        if node is None:
            node = self._node = QSGSimpleTextureNode()
        texture = self.window().createTextureFromImage(self._image, QQuickWindow.CreateTextureOption.TextureHasAlphaChannel)
        node.setTexture(texture)
        node.setRect(QRectF(0, 0, self.width(), self.height()))
        self._texture = texture                  # keep it while it is being drawn
        return node
