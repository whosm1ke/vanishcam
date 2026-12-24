"""Running without a webcam, hands or OBS: a video file, gestures by schedule and an output that only counts frames.

python -m vanishcam --video room.mp4 --gestures "12:Victory 18:Victory" --no-obs --save call.mp4 --seconds 30
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

HOLD = 0.8                       # s; how long a scheduled gesture is shown
FILE = "file:"                   # a camera with this at the start of its path is a video file


@dataclass
class Simulation:
    video: Path | None = None
    gestures: list[tuple[float, tuple[str, ...]]] = field(default_factory=list)    # (second, poses of one or two hands)
    no_obs: bool = False
    save: Path | None = None
    seconds: float = 0.0
    started: float = field(default_factory=time.perf_counter)

    def poses(self, now: float) -> tuple[str, ...]:
        passed = now - self.started
        return next((poses for at, poses in self.gestures if at <= passed < at + HOLD), ())


active = Simulation()


def add_arguments(parser: argparse.ArgumentParser) -> None:
    group = parser.add_argument_group("testing without a webcam")
    group.add_argument("--video", type=Path, metavar="FILE", help="play this video in a loop instead of the webcam")
    group.add_argument("--gestures", type=schedule, default=[], metavar="'12:Victory 18:Closed_Fist+Closed_Fist'",
                       help="show these gestures at these seconds instead of looking for hands")
    group.add_argument("--no-obs", action="store_true", help="do not open OBS Virtual Camera")
    group.add_argument("--save", type=Path, metavar="FILE", help="write what the call sees to an .mp4 file (with --no-obs)")
    group.add_argument("--seconds", type=float, default=0.0, help="quit after this time")


def configure(options: argparse.Namespace) -> bool:
    """Returns True when something is simulated."""
    global active
    if options.video is not None and not options.video.is_file():
        raise FileNotFoundError(options.video)
    active = Simulation(options.video, options.gestures, options.no_obs, options.save, options.seconds)
    return bool(options.video or options.gestures or options.no_obs or options.seconds)


def schedule(text: str) -> list[tuple[float, tuple[str, ...]]]:
    result = []
    for item in text.split():
        second, _, poses = item.partition(":")
        if not poses:
            raise argparse.ArgumentTypeError(f"expected seconds:gesture, got {item}")
        result.append((float(second), tuple(poses.split("+"))))
    return sorted(result)


class FileCapture:
    """Behaves like cv2.VideoCapture of a camera: gives frames at the speed of the video and never ends."""

    def __init__(self, path: Path) -> None:
        self._capture = cv2.VideoCapture(str(path))
        self._step = 1.0 / (self._capture.get(cv2.CAP_PROP_FPS) or 30.0)
        self._next = time.perf_counter()

    def isOpened(self) -> bool:
        return self._capture.isOpened()

    def get(self, name: int) -> float:
        return self._capture.get(name)

    def read(self) -> tuple[bool, np.ndarray | None]:
        time.sleep(max(0.0, self._next - time.perf_counter()))
        self._next = max(self._next + self._step, time.perf_counter() - 0.1)
        ok, image = self._capture.read()
        if not ok:
            self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, image = self._capture.read()
        return ok, image

    def release(self) -> None:
        self._capture.release()


class FakeOutput:
    """Behaves like pyvirtualcam.Camera."""

    device = "simulated"

    def __init__(self, size: tuple[int, int], fps: int, save: Path | None) -> None:
        self._step = 1.0 / fps
        self._next = time.perf_counter()
        self._writer = cv2.VideoWriter(str(save), cv2.VideoWriter_fourcc(*"mp4v"), fps, size) if save else None

    def send(self, image: np.ndarray) -> None:
        if self._writer is not None:
            self._writer.write(image)

    def sleep_until_next_frame(self) -> None:
        self._next += self._step
        time.sleep(max(0.0, self._next - time.perf_counter()))
        self._next = max(self._next, time.perf_counter() - 0.1)

    def close(self) -> None:
        if self._writer is not None:
            self._writer.release()

    def __enter__(self) -> FakeOutput:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()
