"""The real window with real clicks, drawn without a screen. The camera, the models and the engine are not started."""

import ctypes
import logging
from ctypes import wintypes

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QSize, Qt
from PySide6.QtGui import QAccessible
from PySide6.QtTest import QTest

from vanishcam import app as app_module
from vanishcam.base import UserError
from vanishcam.gui import shell as shell_module
from vanishcam.gui import video
from vanishcam.gui.shell import QML_DIR, check_files
from vanishcam.i18n import t

PAGES = ["main", "effects", "settings", *(f"settings:{name}" for name in (
    "guard", "light", "loop", "echo", "picture", "mask", "sound", "gesture", "hotkeys", "look", "system", "sets"))]
WIDE, COMPACT, SMALLEST = QSize(1184, 644), QSize(460, 660), QSize(440, 336)


class Window:
    def __init__(self, app):
        self.app, self.window = app, app.shell._window

    def settle(self):
        for _ in range(3):
            self.app.qt.processEvents()
            self.app.qt.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def items(self):
        found, queue = [], [self.window.contentItem()]
        while queue:
            for child in queue.pop().childItems():
                if child.isVisible():
                    found.append(child)
                    queue.append(child)
        return found

    def name(self, item):
        face = QAccessible.queryAccessibleInterface(item)
        return face.text(QAccessible.Text.Name) if face else ""

    def find(self, name, kind="QQuickControl"):
        return next(item for item in self.items() if item.inherits(kind) and self.name(item) == name)

    def box(self, item):
        corner = item.mapToScene(QPointF(0, 0))
        return corner.x(), corner.y(), corner.x() + item.width(), corner.y() + item.height()

    def click(self, name):
        left, top, right, bottom = self.box(self.find(name))
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         QPoint(int((left + right) / 2), int((top + bottom) / 2)))
        self.settle()

    def open(self, route, size=WIDE):
        self.window.resize(size)
        self.settle()
        self.app.state.put(page="main", route=route)
        self.settle()


@pytest.fixture
def window(qt, monkeypatch, caplog, tmp_path):
    monkeypatch.setattr(app_module, "set_autostart", lambda on: None)
    monkeypatch.setattr(app_module.Prefs.__init__, "__defaults__", (tmp_path / "ui.json",))
    app = app_module.App(qt)
    app.shell.start(show=True)
    result = Window(app)
    result.open("main")
    yield result
    app.shell.stop()
    app.shell.destroy()
    assert [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING] == [], "QML complained"


def test_language_is_changed_by_a_click_in_the_settings(window):
    window.open("settings:look")
    window.click("Українська")
    assert window.app.prefs["language"] == t.language == "uk"
    assert window.find("Темна")
    window.click("English")
    assert window.app.prefs["language"] == t.language == "en"


def test_every_look_setting_reacts_to_a_click(window):
    window.open("settings:look")
    for name, key, value in (("Dark", "theme", "dark"), ("Always", "indicator", "always"), ("Quits the app", "close", "quit"),
                             ("Reduced", "motion", "less")):
        window.click(name)
        assert window.app.prefs[key] == value


def test_all_pages_open_in_all_sizes_and_languages(window):
    """Errors of QML end up in the log, and the fixture checks it."""
    for language in ("uk", "en"):
        window.app.setPref("language", language)
        for size in (WIDE, COMPACT, SMALLEST):
            for page in PAGES:
                window.open(page, size)


def test_shutter_tells_leaving_from_coming_back(window):
    """While the person was coming back, the plate said that they were still visible."""
    def texts():
        return {str(item.property("text")) for item in window.items() if item.inherits("QQuickText")}
    window.app.state.put(cameraName="Test", locked=False, moving=True, share=0.5, hidden=True)
    window.settle()
    assert {"Vanishing", "still visible on the call"} <= texts()
    window.app.state.put(hidden=False)
    window.settle()
    assert {"Reappearing", "already visible on the call"} <= texts()


def test_going_through_the_sections_leaves_no_errors(window):
    window.open("settings:picture")
    for name in ("Mask", "Presets", "System", "Hotkeys", "Effect sounds", "Language and look"):
        window.click(name)
    assert window.app.state.get("route") == "settings:look"


@pytest.mark.parametrize("size", [COMPACT, SMALLEST])
@pytest.mark.parametrize("language", ["en", "uk"])
def test_narrow_settings_show_whole_labels(window, size, language):
    """Once a list covered the word "Language", and titles were split into single letters."""
    window.app.setPref("language", language)
    for page in ("settings:look", "settings:system", "settings:hotkeys", "settings:sets"):
        window.open(page, size)
        controls = [window.box(item) for item in window.items() if item.inherits("QQuickComboBox")]
        for text in (item for item in window.items() if item.inherits("QQuickText") and str(item.property("text")).strip()):
            left, top, right, bottom = window.box(text)
            words = str(text.property("text"))
            assert right - left > 12 or len(words) < 3, words
            inside = [c for c in controls if c[0] <= left and right <= c[2] and c[1] <= top and bottom <= c[3]]
            covered = [c for c in controls if left < c[2] - 1 and c[0] + 1 < right and top < c[3] - 1 and c[1] + 1 < bottom]
            assert not covered or inside, f"{words} is under a control"


def test_narrow_settings_go_back_to_the_list_first(window):
    window.open("settings", COMPACT)
    window.click("Hotkeys")
    assert window.app.state.get("route") == "settings:hotkeys"
    window.click("Back")
    assert window.app.state.get("route") == "settings"
    window.click("Back")
    assert window.app.state.get("route") == "main"


def test_default_settings_page_is_named_in_the_route(window):
    """The editors work only for the page in the route: without its name the page stayed empty."""
    window.open("settings", WIDE)
    assert window.app.state.get("route") == "settings:guard"


def private_memory() -> int:
    class Counters(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD),
                    *((name, ctypes.c_size_t) for name in "peak set a b c d page peak_page private".split())]
    counters = Counters(ctypes.sizeof(Counters))
    ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(-1), ctypes.byref(counters), counters.size)
    return counters.private


def test_live_video_does_not_leak(window, monkeypatch):
    """Every shown frame used to stay in memory: 40 MB a second, tens of gigabytes in a quarter of an hour."""
    frames, picture = [0], np.zeros((720, 1280, 3), np.uint8)

    def camera():
        frames[0] += 1
        return frames[0], picture

    monkeypatch.setitem(video.sources, "call", camera)
    window.app.state.put(cameraName="Test", cameraLive=True, locked=False)

    def show(count):
        for _ in range(count):
            video.VideoView.refresh_all()
            window.window.grabWindow()

    show(10)
    before = private_memory()
    show(120)
    assert frames[0] >= 130, "the picture is not on the page"
    assert private_memory() - before < 60e6


def test_self_check_opens_every_file_of_the_window(monkeypatch, tmp_path):
    assert check_files() >= 50
    for file in QML_DIR.iterdir():
        (tmp_path / file.name).write_bytes(file.read_bytes())
    (tmp_path / "Head.qml").write_text("import QtQuick\nimport NoSuchModule\nItem {}", encoding="utf-8")
    monkeypatch.setattr(shell_module, "QML_DIR", tmp_path)
    with pytest.raises(UserError, match="NoSuchModule"):
        check_files()
