import hashlib
import io
import re
import ssl
import urllib.error

import pytest

from vanishcam import models
from vanishcam.base import UserError
from vanishcam.models import ModelFile, download_models, failure_reason


class Response(io.BytesIO):
    headers = {"Content-Length": "5"}


@pytest.fixture
def server(monkeypatch, tmp_path):
    """Instead of the network: every download gives these bytes."""
    monkeypatch.setattr(models, "MODELS_DIR", tmp_path)
    monkeypatch.setattr(models.urllib.request, "urlopen", lambda url, timeout: Response(b"model"))
    return tmp_path


def test_download_is_verified_and_reported(server):
    model, progress = ModelFile("a.onnx", "https://example.com/a", hashlib.sha256(b"model").hexdigest()), []
    download_models(lambda text, part: progress.append((str(text), part)), [model])
    assert model.is_ready()
    assert progress == [("Downloading the model a.onnx", 1.0)]


def test_wrong_checksum_leaves_no_file(server):
    model = ModelFile("b.onnx", "https://example.com/b", "0" * 64)
    with pytest.raises(UserError, match="arrived damaged") as caught:
        download_models(lambda text, part: None, [model])
    assert caught.value.code == "model"
    assert list(server.iterdir()) == []
    assert not model.is_ready()


def test_damaged_file_on_the_disk_is_not_used(server):
    (server / "c.onnx").write_bytes(b"cut off")
    assert not ModelFile("c.onnx", "https://example.com/c", hashlib.sha256(b"model").hexdigest()).is_ready()


@pytest.mark.parametrize(("error", "text"), [
    (urllib.error.URLError("[Errno 11001] getaddrinfo failed"), "no internet"),
    (TimeoutError("timed out"), "did not answer"),
    (ssl.SSLCertVerificationError("certificate verify failed"), "proxy or antivirus"),
    (urllib.error.HTTPError("https://example.com", 404, "Not Found", None, None), "refused"),
    (OSError(28, "No space left on device"), "disk is full"),
    (urllib.error.URLError(ConnectionRefusedError(10061, "[WinError 10061] refused")), "cannot reach the server"),
    (urllib.error.URLError("odd"), "Reason: odd"),
    (OSError("something else"), "Reason: something else")])
def test_reasons_are_in_plain_words(error, text):
    assert text in str(failure_reason(error))


def test_all_models_come_over_https_with_a_checksum():
    known = [models.GESTURE_MODEL, *models.SEGMENTATION_MODELS.values(), models.DEPTH_MODEL, models.FACE_DETECTOR,
             models.FACE_RECOGNIZER]
    assert all(model.url.startswith("https://") and re.fullmatch(r"[0-9a-f]{64}", model.sha256) for model in known)
