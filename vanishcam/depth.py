"""Scene depth: a neural network on the graphics card through DirectML, or a simple guess from the silhouette."""

from __future__ import annotations

import threading
import time

import cv2
import numpy as np

from .base import log
from .common import MASK_H, MASK_W
from .i18n import t
from .models import DEPTH_MODEL
from .options import opt

SIZES = {"fine": (518, 294), "fast": (308, 168)}     # multiples of 14: the network requires it
FAST_ENOUGH = 22.0               # ms per frame: this much can be waited in every frame
USABLE = 150.0                   # slower than that runs on the side, and the frame takes the latest finished relief
_MEAN = np.array([0.485, 0.456, 0.406], np.float32) * 255
_STD = np.array([0.229, 0.224, 0.225], np.float32) * 255


class _Network:
    def __init__(self, device: int, size: tuple[int, int]) -> None:
        import onnxruntime

        onnxruntime.disable_telemetry_events()       # builds for Windows have telemetry on by default
        options = onnxruntime.SessionOptions()
        options.log_severity_level = 3
        options.enable_mem_pattern = False
        # With a fixed size DirectML compiles the whole network: ten times faster than with a variable one.
        for name, value in (("batch_size", 1), ("height", size[1]), ("width", size[0])):
            options.add_free_dimension_override_by_name(name, value)
        self._session = onnxruntime.InferenceSession(
            DEPTH_MODEL.path.read_bytes(), options, providers=[("DmlExecutionProvider", {"device_id": device})],
            enable_fallback=0)
        if self._session.get_providers()[0] != "DmlExecutionProvider":
            raise RuntimeError("DirectML is not available")
        self._input = self._session.get_inputs()[0].name
        self.size = size
        self.device = device

    def run(self, image: np.ndarray) -> np.ndarray:
        small = cv2.resize(image, self.size, interpolation=cv2.INTER_LINEAR)
        data = (cv2.cvtColor(small, cv2.COLOR_BGR2RGB).astype(np.float32) - _MEAN) / _STD
        result = self._session.run(None, {self._input: data.transpose(2, 0, 1)[None]})[0]
        return cv2.resize(np.squeeze(result).astype(np.float32), (MASK_W, MASK_H), interpolation=cv2.INTER_LINEAR)

    def measure(self, image: np.ndarray) -> float:
        self.run(image)
        times = []
        for _ in range(4):
            started = time.perf_counter()
            self.run(image)
            times.append(time.perf_counter() - started)
        return float(np.median(times)) * 1000


class DepthService:
    """Picks the fastest graphics card. If none is fast enough, `ready` stays False."""

    def __init__(self) -> None:
        self._networks: dict[str, _Network] = {}
        self._lock = threading.Lock()
        self._state, self._ms = "off", 0.0
        self.late = False                # the relief is computed on the side and lags a little
        self._auto = "fast"
        self._latest: np.ndarray | None = None
        self._busy = threading.Event()

    @property
    def status(self) -> str:
        return t(f"depth.{self._state}", ms=f"{self._ms:.0f}")

    @property
    def ready(self) -> bool:
        return bool(self._networks) and opt["light.depth"] != "simple"

    def start(self, image: np.ndarray) -> None:
        """Loads the network and measures its speed. Takes seconds, so call it in a background thread."""
        if self._networks or not DEPTH_MODEL.is_ready():
            return
        best: _Network | None = None
        best_ms = float("inf")
        for device in range(3):
            try:
                network = _Network(device, SIZES["fast"])
                milliseconds = network.measure(image)
            except Exception as error:
                log.info("Depth, graphics card %d: %s", device, str(error).splitlines()[0][:120])
                if device == 0 and isinstance(error, ImportError):
                    break
                continue
            log.info("Depth, graphics card %d: %.1f ms", device, milliseconds)
            if milliseconds < best_ms:
                best, best_ms = network, milliseconds
        if best is None or best_ms > USABLE:
            self._state = "too_slow" if best else "no_directml"
            log.info("Depth: %s", self._state)
            return
        networks = {"fast": best}
        self.late = best_ms > FAST_ENOUGH
        try:
            fine = None if self.late else _Network(best.device, SIZES["fine"])
            if fine is not None and fine.measure(image) <= FAST_ENOUGH:
                networks["fine"] = fine
        except Exception:
            log.exception("Detailed relief is not available")
        self._auto = "fine" if "fine" in networks else "fast"
        with self._lock:
            self._networks = networks
        self._state, self._ms = "detailed" if "fine" in networks else "late" if self.late else "fast", best_ms
        log.info("Depth: neural network, %s, from %.0f ms per frame", self._state, best_ms)

    def live(self, image: np.ndarray) -> np.ndarray | None:
        """Relief for the current frame or, on a slow graphics card, the latest finished one."""
        if not self.late:
            return self.infer(image)
        if not self._busy.is_set():
            self._busy.set()
            threading.Thread(target=self._infer_aside, args=(image,), name="depth", daemon=True).start()
        return self._latest

    def _infer_aside(self, image: np.ndarray) -> None:
        try:
            self._latest = self.infer(image)
        except Exception:
            log.exception("Depth failed")
        finally:
            self._busy.clear()

    def infer(self, image: np.ndarray) -> np.ndarray | None:
        """Relative closeness: a bigger number is closer to the camera. None when there is no network."""
        with self._lock:
            if not self._networks:
                return None
            wanted = opt["light.depth"] if opt["light.depth"] in SIZES else self._auto
            return self._networks.get(wanted, self._networks["fast"]).run(image)


class HeightMap:
    """Turns relative depth into a steady height: 0 is the wall, about 0.6 is the person.

    The network picks its own scale for every frame, so the picture "breathes". The captured room fixes that:
    areas without the person must stay at the same depth as in the room.
    """

    def __init__(self) -> None:
        self.plate: np.ndarray | None = None         # height of the empty room
        self._plate_raw: np.ndarray | None = None
        self._low = 0.0
        self._span = 0.0
        self._fit = np.array([1.0, 0.0])
        self._seen = 0           # how many frames have had a person in them
        self._previous: np.ndarray | None = None

    def set_plate(self, raw: np.ndarray | None) -> None:
        self._plate_raw = raw
        self._previous = None
        self._seen = 0
        if raw is None:
            self.plate = None
            return
        self._low = float(np.percentile(raw, 5))
        self._span = max(float(np.percentile(raw, 99)) - self._low, 1e-3) * 1.6
        self._fit = np.array([1.0, 0.0])
        self.plate = self._scale(raw)

    def _scale(self, raw: np.ndarray) -> np.ndarray:
        return np.clip((raw - self._low) / self._span * 0.62, 0.0, 1.4).astype(np.float32)

    def update(self, raw: np.ndarray, body: np.ndarray, empty: np.ndarray) -> np.ndarray:
        """raw: the network output; body: the silhouette; empty: where the unchanged room is visible."""
        if self._plate_raw is not None:
            now, then = raw[::4, ::4][empty[::4, ::4]], self._plate_raw[::4, ::4][empty[::4, ::4]]
            if len(now) > 150 and now.std() > 1e-3:
                slope = float(np.clip(then.std() / now.std(), 0.4, 2.5))
                fit = np.array([slope, float(np.median(then) - slope * np.median(now))])
                self._fit = fit if self._seen < 2 else self._fit * 0.8 + fit * 0.2
        aligned = raw * self._fit[0] + self._fit[1]
        if self._plate_raw is None:
            self._low = self._low * 0.95 + float(np.percentile(aligned, 5)) * 0.05 if self._span else \
                float(np.percentile(aligned, 5))
        person = aligned[body > 0.6][::7]
        if len(person) > 40:                         # keeps the person at a height of about 0.62
            span = max(float(np.median(person)) - self._low, 1e-3)
            speed = max(0.03, 1.0 / (1 + self._seen))    # finds the scale quickly in the first frames, then holds it
            self._span = span if self._span == 0.0 else self._span * (1 - speed) + span * speed
            self._seen += 1
        elif self._span == 0.0:
            self._span = max(float(np.percentile(aligned, 99)) - self._low, 1e-3)
        if self._plate_raw is not None:
            self.plate = self._scale(self._plate_raw)
        height = self._scale(aligned)
        steady = opt["light.steady"]
        if self._previous is not None and steady > 0:
            keep = steady * np.exp(-np.abs(height - self._previous) * 12.0)     # lets movement through at once
            height = height * (1.0 - keep) + self._previous * keep
        self._previous = height
        return height

    def guess(self, body: np.ndarray) -> np.ndarray:
        """Relief without the network: the silhouette "inflated" from the edges to the middle."""
        inside = (body > 0.5).astype(np.uint8)
        distance = cv2.distanceTransform(inside, cv2.DIST_L2, 5)
        bulge = np.sqrt(np.clip(distance / (0.20 * MASK_H), 0.0, 1.0))
        height = np.where(inside > 0, 0.46 + 0.26 * bulge, 0.0).astype(np.float32)
        return cv2.GaussianBlur(height, (0, 0), 2.0)
