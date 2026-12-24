"""The models: downloaded when first needed, verified by checksum."""

from __future__ import annotations

import hashlib
import os
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .base import MODELS_DIR, UserError, log
from .i18n import Text
from .settings import SEGMENTATION_MODEL

_verified: set[str] = set()


@dataclass(frozen=True)
class ModelFile:
    name: str
    url: str
    sha256: str
    megabytes: float = 0.0       # to tell the person how long to wait

    @property
    def path(self) -> Path:
        return MODELS_DIR / self.name

    def is_ready(self) -> bool:
        """The full check runs once per start: hashing 50 MB every time is too expensive."""
        if self.name not in _verified and self.path.is_file() \
                and hashlib.sha256(self.path.read_bytes()).hexdigest() == self.sha256:
            _verified.add(self.name)
        return self.name in _verified


_MODEL_HOST = "https://storage.googleapis.com/mediapipe-models"
GESTURE_MODEL = ModelFile(
    "gesture_recognizer.task",
    f"{_MODEL_HOST}/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task",
    "97952348cf6a6a4915c2ea1496b4b37ebabc50cbbf80571435643c455f2b0482",
)
SEGMENTATION_MODELS = {
    "fast": ModelFile(
        "selfie_segmenter_landscape.tflite",
        f"{_MODEL_HOST}/image_segmenter/selfie_segmenter_landscape/float16/1/selfie_segmenter_landscape.tflite",
        "490e9ea734313e0de10fa0cd9e3c6133e36ea4db2b7a49bde9ef019f72796b8e",
    ),
    "accurate": ModelFile(
        "selfie_multiclass_256x256.tflite",
        f"{_MODEL_HOST}/image_segmenter/selfie_multiclass_256x256/float32/1/selfie_multiclass_256x256.tflite",
        "c6748b1253a99067ef71f7e26ca71096cd449baefa8f101900ea23016507e0e0",
    ),
}

# Only some modes need these models; they are downloaded when such a mode is first turned on.
_OPENCV_HOST = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models"
DEPTH_MODEL = ModelFile(
    "depth_anything_v2_small_fp16.onnx",
    "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model_fp16.onnx",
    "2df6223f206b5164e21f664ace61dabeb9bb6a49b8b5a3e00510b4807d0f5b04",
    49.6,
)
FACE_DETECTOR = ModelFile(
    "face_detection_yunet_2023mar.onnx",
    f"{_OPENCV_HOST}/face_detection_yunet/face_detection_yunet_2023mar.onnx",
    "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    0.2,
)
FACE_RECOGNIZER = ModelFile(
    "face_recognition_sface_2021dec.onnx",
    f"{_OPENCV_HOST}/face_recognition_sface/face_recognition_sface_2021dec.onnx",
    "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    38.7,
)


class DamagedFile(OSError):
    """The checksum does not match: the download was cut off or replaced on the way."""


def failure_reason(error: BaseException) -> Text:
    """Says in plain words why a model is missing. The technical reason stays in the log."""
    if isinstance(error, DamagedFile):
        return Text("reason.damaged")
    for sign, key in (("timed out", "timeout"), ("getaddrinfo", "offline"), ("unreachable", "offline"),
                      ("certificate", "certificate"), ("http error", "refused"), ("no space", "disk_full"),
                      ("winerror 100", "unreachable")):          # the network errors of Windows: refused, reset, aborted
        if sign in str(error).lower():
            return Text(f"reason.{key}")
    return Text("reason.other", reason=getattr(error, "reason", None) or error)


def required_models() -> list[ModelFile]:
    return [GESTURE_MODEL, SEGMENTATION_MODELS[SEGMENTATION_MODEL]]


def download_models(report: Callable[[Text, float], None], models: list[ModelFile] | None = None) -> None:
    """Downloads the missing models. A file appears only after its checksum is verified."""
    for model in models if models is not None else required_models():
        if model.is_ready():
            continue
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        partial = model.path.with_suffix(".part")
        log.info("Downloading %s", model.url)
        try:
            with urllib.request.urlopen(model.url, timeout=30) as response, partial.open("wb") as out:
                total = int(response.headers.get("Content-Length") or 0)
                done = 0
                while chunk := response.read(256 * 1024):
                    out.write(chunk)
                    done += len(chunk)
                    report(Text("start.downloading", name=model.name), done / total if total else 0.0)
            if hashlib.sha256(partial.read_bytes()).hexdigest() != model.sha256:
                raise DamagedFile(f"{model.name}: the checksum does not match")
            os.replace(partial, model.path)
        except OSError as error:
            partial.unlink(missing_ok=True)
            log.warning("%s: %s", model.name, error)
            raise UserError(Text("error.model_download", name=model.name, reason=failure_reason(error)), "model") from error
