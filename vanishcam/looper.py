"""The one-person band: layers of yourself with sound that play in a loop. And the motion echo."""

from __future__ import annotations

import math
import threading
import time
from bisect import bisect_left
from collections import deque
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import cv2
import numpy as np

from .audio import RATE, AudioHub
from .base import log
from .common import ASPECT, MASK_H, MASK_W
from .i18n import Text, why
from .i18n import t as text
from .options import opt
from .scene import Sprite
from .settings import HEIGHT, WIDTH

if TYPE_CHECKING:
    from .video import Matte

_CLOSE = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
DETAIL = {"low": 360, "medium": 540, "high": 720}
TINTS = ((1.0, 0.35, 0.45), (0.35, 0.75, 1.0), (1.0, 0.8, 0.3), (0.5, 1.0, 0.55), (0.8, 0.5, 1.0), (1.0, 0.55, 0.2),
         (0.3, 1.0, 0.9), (1.0, 0.5, 0.85))


@dataclass(frozen=True)
class Cut:
    """A person cut out of the frame."""

    image: np.ndarray
    alpha: np.ndarray
    box: tuple[float, float, float, float]
    foot: tuple[float, float]


def cut_out(matte: Matte, lines: int) -> Cut | None:
    """Cuts the person out with margins. lines: the height to shrink the frame to."""
    # Half-transparent places, where a hand blends with the room, must be solid in a copy.
    body = cv2.morphologyEx(matte.body, cv2.MORPH_CLOSE, _CLOSE)
    body = np.clip((body - 0.12) / 0.5, 0.0, 1.0)
    rows, columns = np.where(body.max(axis=1) > 0.3)[0], np.where(body.max(axis=0) > 0.3)[0]
    if len(rows) < 4 or len(columns) < 4:
        return None
    top, bottom = max(rows[0] - 3, 0), min(rows[-1] + 4, MASK_H)
    left, right = max(columns[0] - 3, 0), min(columns[-1] + 4, MASK_W)
    x0, x1 = left * WIDTH // MASK_W, right * WIDTH // MASK_W
    y0, y1 = top * HEIGHT // MASK_H, bottom * HEIGHT // MASK_H
    image = matte.frame.image[y0:y1, x0:x1]
    if lines < HEIGHT:
        scale = lines / HEIGHT
        image = cv2.resize(image, (max(int((x1 - x0) * scale), 2), max(int((y1 - y0) * scale), 2)),
                           interpolation=cv2.INTER_AREA)
    alpha = (body[top:bottom, left:right] * 255).astype(np.uint8)
    middle = float((body.max(axis=0) * np.arange(MASK_W)).sum() / max(body.max(axis=0).sum(), 1e-3)) / MASK_W
    return Cut(image, alpha, (x0 / WIDTH, y0 / HEIGHT, x1 / WIDTH, y1 / HEIGHT), (middle, bottom / MASK_H))


@dataclass
class _Shot:
    at: float                    # place in the loop, seconds
    picture: Future              # the compressed frame
    alpha: np.ndarray
    box: tuple[float, float, float, float]


@dataclass
class Layer:
    number: int
    seconds: float
    audio: np.ndarray            # mono, exactly one loop, already shifted to the common start
    shots: list[_Shot]
    foot: tuple[float, float]
    envelope: np.ndarray         # loudness per 1/30 s, 0 to 1
    backwards: bool = False
    muted: bool = False
    decoded: tuple[int, np.ndarray] | None = None

    def shot(self, position: float) -> int:
        fps = opt["loop.fps"]
        position = math.floor(position * fps) / fps
        if self.backwards:
            position = self.seconds - position
        times = [shot.at for shot in self.shots]
        index = bisect_left(times, position)
        near = [i % len(times) for i in (index - 1, index)]
        return min(near, key=lambda i: min(abs(times[i] - position), self.seconds - abs(times[i] - position)))

    def loudness(self, position: float) -> float:
        return float(self.envelope[int(position * 30) % len(self.envelope)]) if len(self.envelope) else 0.0


@dataclass
class _Take:
    """A recording in progress."""

    start: float
    seconds: float | None        # None: the length is not known yet
    shots: list[tuple[float, Future, np.ndarray, tuple, tuple]] = field(default_factory=list)


class LoopStation:
    """Several threads control it (keys, gestures, the window), the engine takes frames and copies, PortAudio takes sound."""

    def __init__(self, hub: AudioHub, notify: Callable[[Text], None]) -> None:
        self.layers: list[Layer] = []
        self.paused = False
        self._hub = hub
        self._notify = notify
        self._lock = threading.RLock()
        self._take: _Take | None = None
        self._origin = 0.0                       # the time when the start of the loop plays
        self._length = 0.0                       # length of the loop, seconds
        self._numbers = 0
        self._chain = False
        self._clicks: list[tuple[float, bool]] = []          # when the metronome clicks, and whether it is the first beat
        self._pool = ThreadPoolExecutor(4, "loops")
        self._mic_until = 0.0
        self._click = self._make_click(1000.0), self._make_click(1600.0)

    @staticmethod
    def _make_click(hz: float) -> np.ndarray:
        t = np.arange(int(0.035 * RATE)) / RATE
        return (np.sin(2 * math.pi * hz * t) * np.exp(-t * 130) * 0.8).astype(np.float32)

    # ── State for the interface ──

    @property
    def active(self) -> bool:
        return bool(self.layers) or self._take is not None

    @property
    def recording(self) -> bool:
        take = self._take
        return take is not None and time.perf_counter() >= take.start

    @property
    def finishing(self) -> bool:
        """Whether record() now keeps the copy. Otherwise it drops a copy whose length is already set."""
        take = self._take
        return take is not None and time.perf_counter() >= take.start and take.seconds is None

    @property
    def counting_in(self) -> bool:
        take = self._take
        return take is not None and time.perf_counter() < take.start

    def status(self) -> str:
        now, take = time.perf_counter(), self._take
        if take is not None and now < take.start:
            beat = 60.0 / opt["loop.bpm"]
            return text("band.status_countdown", n=max(math.ceil((take.start - now) / beat), 1))
        if take is not None:
            passed = f"{now - take.start:.1f}"
            return text("band.status_recording_of", seconds=passed, total=f"{take.seconds:.1f}") if take.seconds else \
                text("band.status_recording", seconds=passed)
        if not self.layers:
            return text("band.status_empty")
        return text(f"band.status_{'paused' if self.paused else 'playing'}", n=len(self.layers), seconds=f"{self._length:.1f}")

    def position(self) -> float:
        """Where we are in the loop: 0 to 1."""
        return ((time.perf_counter() - self._origin) % self._length) / self._length if self._length else 0.0

    # ── Control ──

    def record(self) -> None:
        """One button for everything: start, finish the first layer, cancel the next one."""
        with self._lock:
            now = time.perf_counter()
            take = self._take
            if take is None:
                self._chain = opt["loop.chain"]
                self._begin(now)
            elif now < take.start:
                self._abort()
            elif take.seconds is None:
                take.seconds = max(now - take.start, 0.5)
                self._complete(take)
            else:
                self._abort()

    def _begin(self, now: float) -> None:
        try:
            if not self._hub.listening:
                self._hub.open_mic()
                now = time.perf_counter()        # opening takes a moment, the recording starts after it
        except Exception as error:
            log.exception("Microphone not opened")
            self._notify(Text("notice.record_failed", reason=why(error)))
            return
        self.paused = False
        beat = 60.0 / opt["loop.bpm"]
        count_in = opt["loop.count_in"]
        if self.layers:                          # the next layers always match the first one
            if opt["loop.mode"] == "bars" and not self._chain:
                wait = count_in * beat
                start = self._origin + math.ceil((now + wait - self._origin) / self._length) * self._length
            else:
                start = now
            seconds: float | None = self._length
        elif opt["loop.mode"] == "bars":
            start = now + 0.15 + count_in * beat
            seconds = opt["loop.bars"] * opt["loop.beats"] * beat
        else:
            start, seconds, count_in = now, None, 0
        self._take = _Take(start, seconds)
        self._clicks = []
        if opt["loop.mode"] == "bars" and opt["loop.click"]:
            beats = opt["loop.beats"]
            total = count_in + int(round((seconds or 0) / beat))
            self._clicks = [(start + (n - count_in) * beat, (n - count_in) % beats == 0) for n in range(total)
                            if start + (n - count_in) * beat > now]
        elif opt["loop.mode"] == "bars" and count_in:
            self._clicks = [(start + (n - count_in) * beat, n == 0) for n in range(count_in)]
        self._hub.play(self._mix)

    def _abort(self) -> None:
        self._take, self._clicks, self._chain = None, [], False
        self._mic_until = time.perf_counter() + 5.0

    def undo(self) -> None:
        with self._lock:
            if self._take is not None:
                self._abort()
            elif self.layers:
                self.layers = self.layers[:-1]
                self._forget_if_empty()

    def remove(self, number: int) -> None:
        with self._lock:
            self.layers = [layer for layer in self.layers if layer.number != number]
            self._forget_if_empty()

    def clear(self) -> None:
        with self._lock:
            self._abort()
            self.layers = []
            self._forget_if_empty()

    def _forget_if_empty(self) -> None:
        if not self.layers:
            self._length = 0.0
            self.paused = False

    def pause(self) -> None:
        self.paused = not self.paused

    # ── Recording ──

    def collect(self, matte: Matte) -> None:
        """The engine passes every new frame with a mask here."""
        with self._lock:
            take = self._take
            if take is None:
                return
            at = matte.frame.t - opt["loop.video_shift"] / 1000.0
            if at < take.start or (take.seconds is not None and at > take.start + take.seconds):
                return
        cut = cut_out(matte, min(DETAIL[opt["loop.detail"]], HEIGHT))
        if cut is not None:
            picture = self._pool.submit(cv2.imencode, ".jpg", cut.image, [cv2.IMWRITE_JPEG_QUALITY, 88])
            take.shots.append((at, picture, cut.alpha, cut.box, cut.foot))

    def tick(self) -> None:
        """The engine calls it every frame: ends a recording in time and closes the devices nobody needs."""
        now = time.perf_counter()
        with self._lock:
            take = self._take
            if take is not None:
                if take.seconds is None and now - take.start >= opt["loop.max_seconds"]:
                    take.seconds = float(opt["loop.max_seconds"])
                if take.seconds is not None and now >= take.start + take.seconds:
                    self._complete(take)
            idle = self._take is None and not self.layers
            # The copies play without the microphone. It is closed under the lock, or a recording could begin right now.
            wants_level = opt["light.on"] and opt["light.react"] == "mic"
            if self._take is None and self._hub.listening and not wants_level and now > self._mic_until:
                self._hub.close_mic()
        if idle and self._hub.playing:
            self._hub.stop()

    def _complete(self, take: _Take) -> None:
        """A layer starts playing at once, and the last milliseconds of sound are added as soon as they arrive."""
        seconds = float(take.seconds)
        count = int(round(seconds * RATE))
        if not self.layers:
            self._origin, self._length = take.start, count / RATE
        self._numbers += 1
        shift = opt["loop.audio_shift"] / 1000.0
        roll = int(round(((take.start - self._origin) % self._length) * RATE)) % count
        shots = sorted((_Shot((at - self._origin) % self._length, picture, alpha, box)
                        for at, picture, alpha, box, _foot in take.shots), key=lambda s: s.at)
        feet = np.array([foot for *_rest, foot in take.shots] or [(0.5, 1.0)])
        layer = Layer(self._numbers, self._length, np.zeros(count, np.float32), shots,
                      (float(np.median(feet[:, 0])), float(np.median(feet[:, 1]))), np.zeros(1, np.float32),
                      backwards=opt["loop.reverse"] and len(self.layers) % 2 == 1)
        self._fill_audio(layer, take.start + shift, count, roll, final=False)
        limit = opt["loop.layers"]
        self.layers = [*self.layers, layer][-limit:]
        self._take = None
        self._pool.submit(self._finish, layer, take.start + shift, count, roll)
        if self._chain and len(self.layers) < limit:
            self._begin(time.perf_counter())
        else:
            self._chain = False
            self._mic_until = time.perf_counter() + 5.0

    def _finish(self, layer: Layer, start: float, count: int, roll: int) -> None:
        try:
            deadline = time.perf_counter() + 1.0
            while self._hub.heard_until() < start + count / RATE and time.perf_counter() < deadline:
                time.sleep(0.01)
            self._fill_audio(layer, start, count, roll, final=True)
        except Exception:
            log.exception("Could not finish the layer")

    def _fill_audio(self, layer: Layer, start: float, count: int, roll: int, final: bool) -> None:
        sound = self._hub.take(start, count) * opt["loop.gain"]
        gate = opt["loop.gate"]
        if gate > 0:
            window = RATE // 50
            loud = np.sqrt(np.convolve(sound * sound, np.ones(window) / window, mode="same"))
            sound = sound * np.clip(loud / gate, 0.0, 1.0) ** 2
        edge = min(int(0.008 * RATE), count // 4)     # loop seams without clicks
        sound[:edge] *= np.linspace(0, 1, edge)
        if final:
            sound[-edge:] *= np.linspace(1, 0, edge)
        sound = np.roll(sound, roll)
        if final and opt["loop.echo"] > 0:
            delay = int(60.0 / opt["loop.bpm"] * 0.75 * RATE) if opt["loop.mode"] == "bars" else int(0.28 * RATE)
            sound = sound + sum(np.roll(sound, delay * k) * opt["loop.echo"] ** k for k in range(1, 5))
        if layer.backwards:
            sound = sound[::-1].copy()
        if final:
            step = RATE // 30
            blocks = sound[:len(sound) // step * step].reshape(-1, step)
            loud = np.sqrt((blocks * blocks).mean(axis=1)) if len(blocks) else np.zeros(1)
            layer.envelope = (loud / max(float(loud.max()), 0.01)).astype(np.float32)
        layer.audio = sound.astype(np.float32)

    # ── Sound ──

    def _mix(self, start: float, frames: int, for_call: bool) -> np.ndarray:
        """PortAudio calls it from its own thread: no locks and no long computations."""
        out = np.zeros((frames, 2), np.float32)
        layers, length = self.layers, self._length
        if layers and length and not self.paused:
            first = int(round((start - self._origin) * RATE))
            for index, layer in enumerate(layers):
                if layer.muted:
                    continue
                sound = np.take(layer.audio, np.arange(first, first + frames), mode="wrap")
                pan = 0.5 + 0.28 * (-1) ** index * min(index, 3) / 3
                out[:, 0] += sound * math.cos(pan * math.pi / 2) * 1.2
                out[:, 1] += sound * math.sin(pan * math.pi / 2) * 1.2
            out *= opt["loop.call"] if for_call else opt["loop.monitor"]
        if not for_call:
            for at, accent in list(self._clicks):
                offset = int(round((at - start) * RATE))
                click = self._click[accent]
                if -len(click) < offset < frames:
                    low, high = max(offset, 0), min(offset + len(click), frames)
                    out[low:high] += click[low - offset:high - offset, None] * opt["loop.click_volume"]
        return np.tanh(out)                      # many layers together do not overload the sound

    def loudness(self, now: float) -> float:
        if not self.layers or self.paused:
            return 0.0
        position = (now - self._origin) % self._length
        return max((layer.loudness(position) for layer in self.layers if not layer.muted), default=0.0)

    # ── Copies ──

    def sprites(self, now: float) -> list[Sprite]:
        layers, length = [layer for layer in self.layers if layer.shots and not layer.muted], self._length
        if not layers or not length:
            return []
        position = 0.0 if self.paused else (now - self._origin) % length
        pictures = list(self._pool.map(lambda layer: self._picture(layer, position), layers))
        result = []
        for index, (layer, picture) in enumerate(zip(layers, pictures, strict=False)):
            if picture is None:
                continue
            image, shot = picture
            result.append(self._place(layer, shot, image, index, len(layers), now, position))
        return result

    @staticmethod
    def _picture(layer: Layer, position: float) -> tuple[np.ndarray, _Shot] | None:
        index = layer.shot(position)
        shot = layer.shots[index]
        if layer.decoded is None or layer.decoded[0] != index:
            ok, data = shot.picture.result()
            if not ok:
                return None
            layer.decoded = (index, cv2.imdecode(data, cv2.IMREAD_COLOR))
        return layer.decoded[1], shot

    def _place(self, layer: Layer, shot: _Shot, image: np.ndarray, index: int, total: int, now: float,
               position: float) -> Sprite:
        layout, spread, size = opt["loop.layout"], opt["loop.spread"], opt["loop.size"]
        rank, side = index // 2 + 1, -1.0 if index % 2 == 0 else 1.0
        smaller = max(1.0 - opt["loop.depth_step"] * rank, 0.2)
        move, scale, angle, flip, front, depth = (0.0, 0.0), 1.0, 0.0, False, opt["loop.order"] == "front", -float(rank)
        dim = opt["loop.dim"] * rank
        if layout == "recorded":
            dim, depth = 0.0, float(index)
        elif layout == "choir":
            move, scale = (side * rank * spread, -0.03 * rank), size * smaller
        elif layout == "fan":
            move, scale, angle = (side * rank * spread * 0.75, 0.0), size * smaller, side * rank * 0.17
        elif layout == "line":
            move, scale = (side * (rank * spread * 1.35), 0.0), size * 0.8
        elif layout == "mirror":
            flip = index % 2 == 0
            over = (1.0 - 2.0 * layer.foot[0]) * ASPECT if flip else 0.0
            move, scale = (over + side * (rank - 1) * spread, 0.0), size * smaller
        elif layout == "orbit":
            turn = 2 * math.pi * (index / total + now * 0.07)
            move, scale = (math.cos(turn) * spread * 2.0, 0.0), size * (0.85 + 0.2 * math.sin(turn))
            front, depth, dim = math.sin(turn) > 0, math.sin(turn), opt["loop.dim"] * (1 - math.sin(turn))
        elif layout == "stairs":
            move = (index + 1) * spread * 0.8, -(index + 1) * 0.07
            scale = size * max(1 - opt["loop.depth_step"] * (index + 1), 0.2)
            depth, dim = -float(index), opt["loop.dim"] * (index + 1)
        loud = 0.0 if self.paused else layer.loudness(position) * opt["loop.pulse"]
        beat = 60.0 / opt["loop.bpm"] if opt["loop.mode"] == "bars" else self._length / 8
        angle += opt["loop.sway"] * 0.09 * math.sin(math.pi * now / max(beat, 0.1) + index)
        tint = TINTS[(layer.number - 1) % len(TINTS)] if opt["loop.tints"] else None
        return Sprite(image, shot.alpha, shot.box, layer.foot, (move[0], move[1] - 0.03 * loud), scale * (1 + 0.10 * loud),
                      angle, flip, opt["loop.opacity"], min(dim, 0.85), opt["loop.look"], tint, front, depth)

    def close(self) -> None:
        self._hub.close()
        self._pool.shutdown(wait=False, cancel_futures=True)


class EchoTrail:
    """"Motion echo": remembers the last few seconds and shows you from the past."""

    def __init__(self) -> None:
        self._past: deque[tuple[float, Cut]] = deque()

    def collect(self, matte: Matte) -> None:
        cut = cut_out(matte, 360)
        if cut is not None:
            self._past.append((matte.frame.t, cut))
        oldest = matte.frame.t - opt["echo.copies"] * opt["echo.delay"] / 1000.0 - 0.2
        while self._past and self._past[0][0] < oldest:
            self._past.popleft()

    def clear(self) -> None:
        self._past.clear()

    def sprites(self, now: float) -> list[Sprite]:
        past = list(self._past)
        if not past:
            return []
        times, latest, result = [at for at, _cut in past], past[-1][0], []
        for copy in range(1, opt["echo.copies"] + 1):
            wanted = latest - copy * opt["echo.delay"] / 1000.0
            if wanted < times[0] - 0.05:
                break
            _at, cut = past[min(bisect_left(times, wanted), len(past) - 1)]
            opacity = opt["echo.opacity"] * (1.0 - opt["echo.fade"]) ** (copy - 1)
            tint = None
            if opt["echo.rainbow"]:
                hue = (copy / 7.0 + now * 0.05) * 6.0
                tint = tuple(min(max(abs((hue + s) % 6 - 3) - 1, 0.0), 1.0) * 0.85 + 0.15 for s in (0, 4, 2))
            result.append(Sprite(cut.image, cut.alpha, cut.box, cut.foot,
                                 (opt["echo.shift_x"] * copy, -opt["echo.shift_y"] * copy),
                                 max(1.0 + opt["echo.scale"] * copy, 0.1), 0.0, opt["echo.mirror"] and copy % 2 == 1,
                                 opacity, 0.0, opt["echo.look"], tint, opt["echo.order"] == "front", -100.0 - copy))
        return result

