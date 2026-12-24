"""Faces: where they are in the frame and whether they are known. Everything is computed on this computer."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .base import FACES_FILE, UserError, keep_aside, log, write_json
from .common import Latest
from .i18n import Text, english, why
from .models import FACE_DETECTOR, FACE_RECOGNIZER
from .options import opt

DETECT_SIZE = (448, 252)
SAME_PERSON = 0.363              # the similarity threshold recommended by the authors of SFace


@dataclass(frozen=True)
class Face:
    box: tuple[float, float, float, float]   # left, top, width, height: shares of the frame
    name: str | None             # a name from the known ones or None
    checked: bool                # whether it was compared with the known ones

    @property
    def center(self) -> tuple[float, float]:
        return self.box[0] + self.box[2] / 2, self.box[1] + self.box[3] / 2


class KnownFaces:
    """Known faces. Stored as 128 numbers per sample, without photos."""

    def __init__(self, path: Path = FACES_FILE) -> None:
        self._path = path
        self.people: dict[str, np.ndarray] = {}

    def load(self) -> Text | None:
        if not self._path.is_file():
            return None
        try:
            data = json.loads(self._path.read_text(encoding="utf-8-sig"))
            people = {str(name): np.array(samples, np.float32) for name, samples in data.items()}
            if any(samples.ndim != 2 or samples.shape[1] != 128 for samples in people.values()):
                raise ValueError(Text("value.faces"))
        except (OSError, ValueError, TypeError, AttributeError) as error:
            log.warning("Faces not read: %s", english(error))
            try:
                return Text("notice.faces_broken", file=keep_aside(self._path).name)
            except OSError:
                return Text("notice.faces_unreadable", reason=why(error))
        self.people = people
        return None

    def save(self) -> None:
        write_json(self._path, {name: np.round(samples, 5).tolist() for name, samples in self.people.items()})

    def who(self, feature: np.ndarray) -> str | None:
        best, best_score = None, SAME_PERSON
        for name, samples in list(self.people.items()):
            norms = np.linalg.norm(samples, axis=1) * max(float(np.linalg.norm(feature)), 1e-6)
            score = float((samples @ feature / np.maximum(norms, 1e-6)).max())
            if score > best_score:
                best, best_score = name, score
        return best


class FaceReader:
    """Detection and comparison. Call from one thread."""

    def __init__(self) -> None:
        self._detector = cv2.FaceDetectorYN.create("onnx", FACE_DETECTOR.path.read_bytes(), b"", DETECT_SIZE, 0.62)
        self._recognizer = None

    def detect(self, image: np.ndarray) -> np.ndarray:
        faces = self._detector.detect(cv2.resize(image, DETECT_SIZE, interpolation=cv2.INTER_AREA))[1]
        return np.empty((0, 15), np.float32) if faces is None else faces

    def feature(self, image: np.ndarray, face: np.ndarray) -> np.ndarray:
        if self._recognizer is None:
            self._recognizer = cv2.FaceRecognizerSF.create("onnx", FACE_RECOGNIZER.path.read_bytes(), b"")
        scaled = face.copy()
        scaled[:14:2] *= image.shape[1] / DETECT_SIZE[0]
        scaled[1:14:2] *= image.shape[0] / DETECT_SIZE[1]
        return self._recognizer.feature(self._recognizer.alignCrop(image, scaled)).flatten()


class FaceThread(threading.Thread):
    """Looks for faces about 12 times a second while the household mode is on."""

    def __init__(self, frames: Latest, known: KnownFaces) -> None:
        super().__init__(name="faces", daemon=True)
        self.faces: list[Face] = []
        self.stop_event = threading.Event()
        self.known = known
        self._frames = frames
        self._enroll: list[np.ndarray] | None = None
        self._enroll_lock = threading.Lock()

    def begin_enroll(self) -> None:
        with self._enroll_lock:
            self._enroll = []

    @property
    def enrolled(self) -> int:
        return len(self._enroll or [])

    def finish_enroll(self, name: str) -> None:
        with self._enroll_lock:
            samples, self._enroll = self._enroll or [], None
        if len(samples) < 5:
            raise UserError(Text("error.face_unclear"))
        self.known.people = {**self.known.people, name: np.array(samples, np.float32)}
        self.known.save()

    def run(self) -> None:
        reader: FaceReader | None = None
        version = 0
        while not self.stop_event.is_set():
            if not (opt["guard.on"] or self._enroll is not None) or not FACE_DETECTOR.is_ready():
                self.faces = []
                self.stop_event.wait(0.15)
                continue
            version, frame = self._frames.wait_newer(version, 0.3)
            if frame is None:
                continue
            try:
                reader = reader or FaceReader()
                self.faces = self._read(reader, frame.image)
            except Exception:
                log.exception("Face recognition failed")
                self.stop_event.wait(1.0)
            self.stop_event.wait(0.05)

    def _read(self, reader: FaceReader, image: np.ndarray) -> list[Face]:
        found = reader.detect(image)
        compare = FACE_RECOGNIZER.is_ready() and (
            (opt["guard.keep"] == "face" and self.known.people) or self._enroll is not None)
        result = []
        for face in found:
            name = None
            if compare:
                feature = reader.feature(image, face)
                name = self.known.who(feature)
                with self._enroll_lock:
                    if self._enroll is not None and len(found) == 1 and len(self._enroll) < 24:
                        self._enroll.append(feature)
            x, y, w, h = (float(v) for v in face[:4])
            result.append(Face((x / DETECT_SIZE[0], y / DETECT_SIZE[1], w / DETECT_SIZE[0], h / DETECT_SIZE[1]),
                               name, bool(compare)))
        return result
