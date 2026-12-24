import logging
import shutil
import sys

from vanishcam import __main__, app, base


def test_first_start_creates_the_log(monkeypatch):
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", [])                    # pytest has handlers of its own
    monkeypatch.setattr(root, "level", root.level)
    shutil.rmtree(base.CACHE_DIR, ignore_errors=True)
    app.setup_logging()
    logging.getLogger("VanishCam").info("hello")
    for handler in root.handlers:
        handler.close()
    assert "hello" in base.LOG_FILE.read_text(encoding="utf-8")


def test_missing_library_is_explained_instead_of_a_traceback(monkeypatch):
    shown = []
    monkeypatch.setattr(base, "system_message", shown.append)
    monkeypatch.setitem(sys.modules, "vanishcam.app", None)      # the import now fails
    monkeypatch.setattr(sys, "argv", ["vanishcam"])
    assert __main__.run() == 1
    assert "Could not load a library" in shown[0]
    assert "pip install" in shown[0]
