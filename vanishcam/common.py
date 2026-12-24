"""Shared by the video modules: sizes, passing frames between threads, small maths."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any

import numpy as np

from .settings import HEIGHT, WIDTH

MASK_W, MASK_H = 384, 216        # the mask is computed at this size, the graphics card smooths it later
ASPECT = WIDTH / HEIGHT
BLANK = np.full((HEIGHT, WIDTH, 3), 24, np.uint8)


def smoothstep(low: float, high: float, x: np.ndarray) -> np.ndarray:
    x = np.clip((x - low) / (high - low), 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


@dataclass(frozen=True)
class Frame:
    image: np.ndarray            # BGR, HEIGHT x WIDTH, never changes once published
    t: float


class Latest:
    """Holds the latest value: a writer never waits for a reader."""

    def __init__(self) -> None:
        self._changed = threading.Condition()
        self._item: Any = None
        self.version = 0

    def put(self, item: Any) -> None:
        with self._changed:
            self._item = item
            self.version += 1
            self._changed.notify_all()

    def get(self) -> Any:
        return self._item

    def wait_newer(self, version: int, timeout: float) -> tuple[int, Any]:
        """Returns (version, value), or (old version, None) when there is nothing new."""
        with self._changed:
            if self._changed.wait_for(lambda: self.version > version, timeout):
                return self.version, self._item
            return version, None
