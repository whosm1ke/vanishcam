"""The way to OBS Virtual Camera: the block of shared memory from which its driver takes the picture.

OBS installs the driver and is not needed after that. The driver looks for a block with a known name: a header, then
three frames that are written in turn. The one who creates the block owns the camera until the block is closed.
"""

from __future__ import annotations

import ctypes
import mmap
import struct
import time
import winreg
from ctypes import wintypes
from typing import Any

import cv2
import numpy as np

DEVICE = "OBS Virtual Camera"
_DRIVER = r"SOFTWARE\Classes\CLSID\{A3FCE0F5-3493-419F-958A-ABA1250EC20B}"
_BLOCK = "OBSVirtualCamVideo"

# written, readable, state, three offsets, type, width, height, 100 ns between frames, 32 bytes in reserve
_HEADER = struct.Struct("<3I3I3I4xQ32x")
_STATE = 8                       # where the state is in the header
_STARTING, _READY, _STOPPING = 1, 2, 3
_FRAMES = 3
_STAMP = 32                      # bytes before the picture: the time of the frame and padding
_FILE_MAP_READ = 4
# BT.601 with the range of video, 16-240: blue, green, red, constant for each of the two colour channels
_COLOURS = np.array([[112.0, -74.203, -37.797, 128 * 255], [-18.214, -93.786, 112.0, 128 * 255]]) / 255


class CameraMissing(Exception):
    """The driver of the virtual camera is not installed."""


class CameraBusy(Exception):
    """Another program already sends its picture to the virtual camera."""


def installed() -> bool:
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _DRIVER))
        return True
    except OSError:
        return False


def _align(size: int) -> int:
    return (size + 31) & ~31


def _busy() -> bool:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenFileMappingW.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel32.OpenFileMappingW(_FILE_MAP_READ, False, _BLOCK)
    if handle:
        kernel32.CloseHandle(handle)
    return bool(handle)


def to_nv12(image: np.ndarray, out: np.ndarray) -> None:
    """BGR into the format of the driver: brightness of every pixel, then the average colour of every four."""
    height, width = image.shape[:2]
    out[:width * height] = cv2.cvtColor(image, cv2.COLOR_BGR2YUV_I420).reshape(-1)[:width * height]
    half = cv2.resize(image, (width // 2, height // 2), interpolation=cv2.INTER_AREA)
    cv2.transform(half, _COLOURS, dst=out[width * height:].reshape(height // 2, width // 2, 2))


class ObsCamera:
    """Sends frames to the virtual camera. Only one sender can exist at a time, in any program."""

    device = DEVICE

    def __init__(self, width: int, height: int, fps: float) -> None:
        if not installed():
            raise CameraMissing
        if _busy():
            raise CameraBusy
        self._step = 1.0 / fps
        self._next = time.perf_counter()
        self._written = 0
        size, offsets = _align(_HEADER.size), []
        for _ in range(_FRAMES):
            offsets.append(size)
            size = _align(size + _STAMP + width * height * 3 // 2)
        self._block = mmap.mmap(-1, size, tagname=_BLOCK)
        _HEADER.pack_into(self._block, 0, 0, 0, _STARTING, *offsets, 0, width, height, round(1e7 / fps))
        memory = np.frombuffer(self._block, np.uint8)
        self._offsets = offsets
        self._pictures = [memory[start + _STAMP:start + _STAMP + width * height * 3 // 2] for start in offsets]

    def send(self, image: np.ndarray) -> None:
        self._written = (self._written + 1) & 0xFFFFFFFF
        number = self._written % _FRAMES
        struct.pack_into("<I", self._block, 0, self._written)
        struct.pack_into("<Q", self._block, self._offsets[number], time.perf_counter_ns())
        to_nv12(image, self._pictures[number])
        struct.pack_into("<2I", self._block, 4, self._written, _READY)   # only now may the driver read this frame

    def sleep_until_next_frame(self) -> None:
        self._next += self._step
        time.sleep(max(0.0, self._next - time.perf_counter()))
        self._next = max(self._next, time.perf_counter() - 0.1)

    def close(self) -> None:
        if self._block.closed:
            return
        struct.pack_into("<I", self._block, _STATE, _STOPPING)
        self._pictures.clear()                   # the block cannot be closed while something points into it
        self._block.close()

    def __enter__(self) -> ObsCamera:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()
