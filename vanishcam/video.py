"""Video: the physical camera, the captured room and the mask of the person."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from cv2_enumerate_cameras import enumerate_cameras
from mediapipe.tasks.python import BaseOptions, vision

from . import simulation
from .base import log
from .common import MASK_H, MASK_W, Frame, Latest, smoothstep
from .depth import DepthService, HeightMap
from .faces import FaceThread
from .guard import Guard, LookAhead, PlateLearner, follow_edges, grow
from .i18n import Text
from .models import SEGMENTATION_MODELS
from .options import opt
from .settings import CAMERA_API, FPS, HEIGHT, SEGMENTATION_MODEL, VIRTUAL_CAMERA_WORDS, WIDTH

# ── Physical camera ───────────────────────────────────────────────────────────


@dataclass(frozen=True)
class CameraInfo:
    index: int
    name: str
    path: str


def camera_backend() -> int:
    return cv2.CAP_MSMF if CAMERA_API.lower() == "msmf" else cv2.CAP_DSHOW


def list_physical_cameras() -> list[CameraInfo]:
    if simulation.active.video is not None:
        return [CameraInfo(0, simulation.active.video.name, f"{simulation.FILE}{simulation.active.video}")]
    cameras = [CameraInfo(c.index, c.name, c.path or "") for c in enumerate_cameras(camera_backend())]
    return [c for c in cameras if not any(word in c.name.lower() for word in VIRTUAL_CAMERA_WORDS)]


def fit_frame(image: np.ndarray) -> np.ndarray:
    """Brings a frame to WIDTH x HEIGHT: crops the extra around the centre, keeps the proportions."""
    height, width = image.shape[:2]
    if (width, height) == (WIDTH, HEIGHT):
        return image
    if width * HEIGHT > height * WIDTH:
        crop = height * WIDTH // HEIGHT
        left = (width - crop) // 2
        image = image[:, left:left + crop]
    else:
        crop = width * HEIGHT // WIDTH
        top = (height - crop) // 2
        image = image[top:top + crop]
    shrink = image.shape[1] > WIDTH
    return cv2.resize(image, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA if shrink else cv2.INTER_LINEAR)


class CameraThread(threading.Thread):
    """Reads the camera in its own thread and reconnects it after an interruption."""

    def __init__(self, info: CameraInfo, notify: Callable[[Text], None]) -> None:
        super().__init__(name="camera", daemon=True)
        self.info = info
        self.frames = Latest()
        self.stop_event = threading.Event()
        self.opened_at = time.perf_counter()     # the interface waits for the first frame from this moment
        self._reopen = threading.Event()
        self._notify = notify
        self._was_live = False

    def use(self, info: CameraInfo) -> None:
        """Switches to another camera or tries to open the same one again."""
        self.info = info
        self.frames.put(None)                    # so that a frame of the previous camera is not shown
        self.opened_at = time.perf_counter()
        self._reopen.set()

    def run(self) -> None:
        while not self.stop_event.is_set():
            self._reopen.clear()
            capture = None
            try:
                capture = self._open()
                if capture is not None:
                    self._read_until_lost(capture)
            except Exception:
                log.exception("Camera failed")
            finally:
                if capture is not None:
                    capture.release()
            if self._reopen.is_set():
                self._was_live = False
                continue
            if self._was_live and not self.stop_event.is_set():
                self._was_live = False
                self._notify(Text("notice.camera_lost", name=self.info.name))
            pause = time.perf_counter() + 2.0
            while time.perf_counter() < pause and not (self.stop_event.is_set() or self._reopen.is_set()):
                time.sleep(0.05)

    def _open(self) -> cv2.VideoCapture | simulation.FileCapture | None:
        if self.info.path.startswith(simulation.FILE):
            return simulation.FileCapture(Path(self.info.path.removeprefix(simulation.FILE)))
        # The number of a camera can change after reconnecting, so look for it by the device path.
        index = next((c.index for c in list_physical_cameras() if c.path and c.path == self.info.path),
                     self.info.index)
        capture = cv2.VideoCapture(index, camera_backend())
        if not capture.isOpened():
            capture.release()
            return None
        # MJPG: without compression most USB cameras cannot give 720p at 30 fps.
        capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
        capture.set(cv2.CAP_PROP_FPS, FPS)
        log.info("Camera \"%s\": %dx%d, %.0f fps", self.info.name, capture.get(cv2.CAP_PROP_FRAME_WIDTH),
                 capture.get(cv2.CAP_PROP_FRAME_HEIGHT), capture.get(cv2.CAP_PROP_FPS))
        return capture

    def _read_until_lost(self, capture: cv2.VideoCapture | simulation.FileCapture) -> None:
        last_good = time.perf_counter()
        while not self.stop_event.is_set() and not self._reopen.is_set():
            ok, image = capture.read()
            now = time.perf_counter()
            if ok and image is not None:
                last_good = now
                self._was_live = True
                self.frames.put(Frame(fit_frame(image), now))
            elif now - last_good > 2.0:
                return
            else:
                time.sleep(0.02)


# ── The room and the mask of the person ───────────────────────────────────────


def touching(changed: np.ndarray, person: np.ndarray) -> np.ndarray:
    """Connected areas of changed that touch the person: a sleeve, hair, an object in the hand, a chair."""
    count, labels = cv2.connectedComponents((changed | person).astype(np.uint8), connectivity=8)
    overlap = np.bincount(labels[person], minlength=count)
    keep = overlap >= 25
    keep[0] = False
    return keep[labels]


def shrink_for_mask(image: np.ndarray) -> np.ndarray:
    return cv2.resize(image, (MASK_W, MASK_H), interpolation=cv2.INTER_AREA)


class Background:
    """The room without the person. Lives in memory only, never gets to the disk."""

    def __init__(self, image: np.ndarray) -> None:
        self.image = image
        self.small = cv2.GaussianBlur(shrink_for_mask(image), (0, 0), 1.2).astype(np.float32)

    @classmethod
    def from_frames(cls, images: list[np.ndarray]) -> Background:
        """The median of the frames removes noise and accidental movement. Computed in strips so the video does not stall."""
        stack = np.stack(images)
        middle = len(images) // 2
        result = np.empty_like(images[0])
        for top in range(0, result.shape[0], 40):
            strip = stack[:, top:top + 40]
            result[top:top + 40] = np.partition(strip, middle, axis=0)[middle]
        return cls(result)

    def with_gain(self, gain: np.ndarray) -> np.ndarray:
        scaled = cv2.multiply(self.image, (float(gain[0]), float(gain[1]), float(gain[2]), 0.0))
        return np.ascontiguousarray(scaled)


@dataclass(frozen=True)
class Matte:
    """A mask with the frame it was computed for: the two never drift apart."""

    frame: Frame
    body: np.ndarray             # float32 0..1: the silhouette with a soft edge
    erase: np.ndarray            # float32 0..1: the silhouette with a margin, the room replaces this area
    gain: np.ndarray             # BGR multipliers that match the brightness of the room to the current frame
    hide: np.ndarray | None = None       # what to cover with the room: "Invisible household"
    intruder: np.ndarray | None = None   # the stranger's silhouette itself
    height: np.ndarray | None = None     # relief for the light
    present: bool = True                 # whether the owner is in the frame
    visitors: float = 0.0                # share of the frame taken by strangers


class Matting:
    """Segmentation by a neural network, refined by comparing with the captured room."""

    def __init__(self) -> None:
        model = SEGMENTATION_MODELS[SEGMENTATION_MODEL].path.read_bytes()
        # The model is passed as bytes: MediaPipe may fail to open a path with non-Latin letters.
        self._segmenter = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
            base_options=BaseOptions(model_asset_buffer=model),
            running_mode=vision.RunningMode.IMAGE,
            output_confidence_masks=True,
        ))
        self._lock = threading.Lock()
        self._previous: np.ndarray | None = None
        self._previous_t = 0.0
        self._gain = np.ones(3, np.float32)
        self.guard = Guard()
        self.relief = HeightMap()

    def close(self) -> None:
        with self._lock:
            self._segmenter.close()

    def person(self, small: np.ndarray) -> np.ndarray:
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        with self._lock:
            result = self._segmenter.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
            masks = [np.squeeze(mask.numpy_view()) for mask in result.confidence_masks]
            # The fast model returns one mask of a person, the accurate one six classes, where class zero is the room.
            person = masks[0].copy() if len(masks) == 1 else 1.0 - masks[0]
        return smoothstep(0.25, 0.75, person)

    def person_share(self, image: np.ndarray) -> float:
        return float((self.person(shrink_for_mask(image)) > 0.6).mean())

    def compute(self, frame: Frame, background: Background | None, raw_depth: np.ndarray | Future | None = None,
                faces: FaceThread | None = None, hands: list[tuple[float, float]] | None = None,
                want_height: bool = False, late_depth: bool = False, learner: PlateLearner | None = None,
                ) -> tuple[Matte, np.ndarray | None]:
        """Returns the mask of the frame and, if the room should be updated, its new picture."""
        small = shrink_for_mask(frame.image)
        person = self.person(small)

        # Smoothing between frames: damp the jitter, let big changes (movement) through at once.
        fresh = self._previous is None or frame.t - self._previous_t > 0.25
        if not fresh:
            keep = opt["mask.smoothing"] * (1.0 - np.abs(person - self._previous))
            person = person * (1.0 - keep) + self._previous * keep
        self._previous, self._previous_t = person, frame.t

        body = erase = person
        difference = None
        split = height = new_plate = None
        if background is not None:
            wanted = self._match_brightness(small, background.small, person)
            self._gain = wanted if fresh else self._gain * 0.8 + wanted * 0.2
            blurred = cv2.GaussianBlur(small, (0, 0), 1.2).astype(np.float32)
            difference = np.abs(blurred - background.small * self._gain).max(axis=2)
        if isinstance(raw_depth, Future):            # the network computed the depth in parallel with the mask
            raw_depth = raw_depth.result()
        if raw_depth is not None:
            empty = (person < 0.1) & (difference < 14 if difference is not None else True)
            height = self.relief.update(raw_depth, person, empty)

        if difference is not None and opt["guard.on"]:
            split = self.guard.split(small, person, difference, height, faces.faces if faces else [], hands or [],
                                     frame.t, late_depth)
            person = person * np.clip(split.own * 1.5, 0.0, 1.0)     # from here on only the owner counts as the person
        if difference is not None and learner is not None:
            new_plate = learner.update(frame.image, small, self._previous, split.own if split else person,
                                       background.image, difference, self._gain, frame.t)

        if difference is not None:
            # Where the frame does not differ from the room there is no person: removes false spots of the mask.
            body = person * grow(difference > 20, 0.05 * MASK_H, 6.0)
            # What the mask has missed is found by its difference from the room, if connected to the body and close to it.
            certain = body > 0.5
            region = touching(difference > 20, certain) & (grow(certain, opt["mask.reach"] * MASK_H, 1.0) > 0)
            if split is not None:
                region &= split.own > 0.4
            body = np.maximum(body, smoothstep(30, 60, difference) * region)
            erase = np.maximum(body, region)     # the shadow gets here too

        guide = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        body = follow_edges(guide, body.astype(np.float32), 5, 1e-3)
        if opt["mask.edge"] > 0.05:
            body = cv2.GaussianBlur(body, (0, 0), opt["mask.edge"])
        body = np.clip(body, 0.0, 1.0)
        erase = grow(erase > 0.35, opt["mask.grow"] * MASK_H, 4.0)
        if want_height and height is None:
            height = self.relief.guess(body)
        matte = Matte(frame, body, erase, self._gain.copy(), height=height)
        if split is not None:
            matte = replace(matte, hide=split.hide, intruder=split.intruder, present=split.present,
                            visitors=split.visitors)
        return matte, new_plate

    def _match_brightness(self, small: np.ndarray, plate: np.ndarray, person: np.ndarray) -> np.ndarray:
        """The camera changes its exposure when a person is in the frame. Compare the areas without the person."""
        outside = (grow(person > 0.3, 0.08 * MASK_H, 1.0) <= 0)[::3, ::3]
        now = small[::3, ::3][outside].astype(np.float32)
        then = plate[::3, ::3][outside]
        usable = ((now > 15) & (now < 240) & (then > 15) & (then < 240)).all(axis=1)
        if usable.sum() < 200:
            return self._gain
        return np.clip(np.median(now[usable] / then[usable], axis=0), 0.6, 1.6).astype(np.float32)


class MattingThread(threading.Thread):
    """Computes the mask, the relief and the split into owner and strangers. Works only while somebody needs it."""

    def __init__(self, matting: Matting, frames: Latest, depth: DepthService | None = None,
                 faces: FaceThread | None = None) -> None:
        super().__init__(name="matting", daemon=True)
        self.mattes = Latest()
        self.stop_event = threading.Event()
        self.hands: Callable[[], list[tuple[float, float]]] = lambda: []     # where the owner's hands are
        self.may_learn: Callable[[], bool] = lambda: False                   # whether the room may be updated
        self.on_learned: Callable[[Background], None] = lambda background: None
        self._height_until = 0.0             # until when the light needs the relief
        self._background: Background | None = None
        self._matting = matting
        self._frames = frames
        self._depth = depth
        self._faces = faces
        self._wake = threading.Event()
        self._awake_until = 0.0
        self._ahead = LookAhead()
        self._learner = PlateLearner()
        self._plate_depth_for: Background | None = None
        self._aside = ThreadPoolExecutor(1, "depth")

    @property
    def background(self) -> Background | None:
        return self._background

    @background.setter
    def background(self, value: Background | None) -> None:
        self._background = value
        self._learner.reset()

    @property
    def relief(self) -> HeightMap:
        return self._matting.relief

    def need_height(self, seconds: float = 0.6) -> None:
        self._height_until = max(self._height_until, time.perf_counter() + seconds)

    def keep_awake(self, seconds: float = 0.6) -> None:
        self._awake_until = max(self._awake_until, time.perf_counter() + seconds)
        self._wake.set()

    def run(self) -> None:
        version = 0
        while not self.stop_event.is_set():
            if time.perf_counter() > self._awake_until:
                self._wake.clear()
                self._ahead.clear()
                self._wake.wait(0.5)
                version = max(version, self._frames.version - 1)  # take the freshest frame at once
                continue
            version, frame = self._frames.wait_newer(version, 0.2)
            if frame is None:
                continue
            try:
                self._work(frame)
            except Exception:
                log.exception("Segmentation failed")
                self.stop_event.wait(0.3)

    def _work(self, frame: Frame) -> None:
        background, guard_on, light_on = self._background, opt["guard.on"], time.perf_counter() < self._height_until
        raw = None
        if self._depth is not None and self._depth.ready and (light_on or (guard_on and opt["guard.depth"])):
            if background is not None and self._plate_depth_for is not background:
                self._matting.relief.set_plate(self._depth.infer(background.image))
                self._plate_depth_for = background
            raw = self._aside.submit(self._depth.live, frame.image)
        learn = guard_on and opt["guard.learn"] and background is not None and self.may_learn()
        matte, new_plate = self._matting.compute(
            frame, background, raw, self._faces, self.hands(), light_on,
            self._depth is not None and self._depth.late, self._learner if learn else None)
        if new_plate is not None and self._background is background:
            learned = Background(new_plate)
            if raw is not None:                      # this did not change the depth of the room
                self._plate_depth_for = learned
            self._background = learned
            self.on_learned(learned)
        if matte.hide is not None and opt["guard.lookahead"] > 0:
            ready = self._ahead.push(matte, matte.hide, opt["guard.lookahead"])
            if ready is None:
                return
            matte = replace(ready[0], hide=ready[1])
        else:
            self._ahead.clear()
        self.mattes.put(matte)
