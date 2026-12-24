"""Tests run without a camera, a microphone, a window or the network. The app folders are moved to a temporary one."""

import os
import tempfile

os.environ["VANISHCAM_HOME"] = tempfile.mkdtemp(prefix="vanishcam-tests-")   # before the app is imported
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from vanishcam.i18n import DEFAULT, t  # noqa: E402
from vanishcam.options import OPTIONS, opt  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_state():
    """Every test starts in English with the default settings."""
    t.language = DEFAULT
    for key, option in OPTIONS.items():
        opt.set(key, option.default)
    yield
    t.language = DEFAULT


@pytest.fixture(scope="session")
def qt():
    """One application for all tests: Qt allows only one in a process."""
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])
