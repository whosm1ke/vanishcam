"""The real window with real clicks, drawn without a screen. The camera, the models and the engine are not started."""

import ctypes
import logging
from ctypes import wintypes

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QSize, Qt
from PySide6.QtGui import QAccessible, QKeyEvent
from PySide6.QtTest import QTest

from vanishcam import app as app_module
from vanishcam.base import UserError
from vanishcam.gestures import Hand, make_pose
from vanishcam.gui import shell as shell_module
from vanishcam.gui import video
from vanishcam.gui.shell import QML_DIR, check_files
from vanishcam.i18n import t
from vanishcam.options import away_caption, opt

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
    for name in ("Outline", "Presets", "System", "Hotkeys", "Effect sounds", "Language and look"):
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
    assert window.app.state.get("route") == "settings:look"


# ── What a person who opened the app for the first time stumbled over ──


class Engine:
    """Just enough of the engine for the buttons of the window."""

    def __init__(self):
        self.hidden = self.in_transition = False
        self.has_background, self.toggled = True, []

    def toggle(self, _origin, effect):
        self.toggled.append(effect.id)
        self.hidden = not self.hidden


@pytest.fixture
def engine(window):
    window.app.engine = Engine()
    yield window.app.engine
    window.app.engine = None


def click_at(window, name, share, times=1):
    """Clicks at a share of the width of a control."""
    left, top, right, bottom = window.box(window.find(name, "QQuickItem"))
    point = QPoint(int(left + (right - left) * share), int((top + bottom) / 2))
    for _ in range(times):
        QTest.mouseClick(window.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    window.settle()


def test_locked_button_does_not_throw_out_of_the_setup(window, engine):
    for step in ("camera", "output", "room"):
        window.app.state.put(page=step, cameraLive=True, output="ok")
        window.settle()
        click_at(window, "Vanish", 0.75)
        assert window.app.state.get("page") == step
    assert not engine.toggled and not window.app.prefs["setup_done"]


def test_only_the_button_half_of_the_shutter_reacts_and_only_once(window, engine):
    window.app.state.put(locked=False, share=0.0, gone=False)
    window.settle()
    name = "You're visible. Vanish"
    click_at(window, name, 0.2)
    assert engine.toggled == [], "a click on the status made the person vanish"
    click_at(window, name, 0.75, times=2)
    assert engine.toggled == ["ash"], "a double click undid itself"


def test_shutter_tells_the_truth_about_the_modes(window):
    def says(**state):
        window.app.state.put(**({"locked": False, "gone": False, "copies": False, "light_on": False, "echo_on": False} | state))
        window.settle()
        return {str(item.property("text")) for item in window.items() if item.inherits("QQuickText")}
    assert "the call sees normal video" in says()
    assert "the call sees you with the light" in says(light_on=True)
    assert "the call sees you and a trail" in says(echo_on=True)
    assert "the call sees an empty room" in says(gone=True, share=1.0)
    assert "the call sees your copy playing" in says(gone=True, share=1.0, copies=True)


def test_closing_the_window_does_not_stop_the_countdown(window, engine):
    app = window.app
    app.camera = object()
    app.gesture = type("Gesture", (), {"paused": False})()
    app.state.put(page="room")
    app.capture()
    assert app.state.get("page") == "count"
    window.window.close()
    window.settle()
    assert not window.window.isVisible()
    assert app._count_end is not None and app.state.get("page") == "count"
    app.camera = None


def test_hotkey_is_changed_by_a_key_in_any_layout(window, monkeypatch):
    monkeypatch.setattr(opt, "on_change", window.app.state.put_option)
    window.open("settings:hotkeys")
    name = "Vanish or reappear: Ctrl Alt "
    window.click(name + "V")
    QTest.keyClick(window.window, Qt.Key.Key_1)
    window.settle()
    assert opt["system.key_toggle"] == "V"
    assert any(item.property("text") == "It must be a letter from A to Z" for item in window.items())
    scan = ctypes.windll.user32.MapVirtualKeyW(ord("K"), 0)
    press = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_unknown, Qt.KeyboardModifier.NoModifier, scan, 0, 0, "\u043b")
    window.app.qt.sendEvent(window.window, press)      # the K key of the Ukrainian layout
    window.settle()
    assert opt["system.key_toggle"] == "K"
    window.click(name + "K")
    QTest.keyClick(window.window, Qt.Key.Key_H)       # taken by the household mode: the two swap
    window.settle()
    assert (opt["system.key_toggle"], opt["system.key_guard"]) == ("H", "K")


def test_gesture_shown_to_the_camera_gets_into_the_sheet(window):
    window.app.editors.gestures.refresh = lambda: None
    window.app.state.put(poseChoices=[{"value": "Victory", "label": "Two fingers (V)"}], outcomeChoices=[])
    window.open("settings:gesture")
    window.click("New gesture for an action")
    assert len([item for item in window.items() if window.name(item).startswith("Step ")]) == 2, "one line for two hands"
    window.click("Show it to the camera")
    window.app.state.put(recordedText="Two fingers (V)", recordedSteps=[["Victory"]])
    window.settle()
    shown = window.find("Step 1, One hand")
    assert shown.property("current") == "Victory"
    window.click("Done")
    assert not window.app.state.get("recording")


def test_after_a_nameless_gesture_the_name_can_be_typed_at_once(window):
    window.open("settings:gesture")
    window.click("Teach a gesture of my own")
    window.click("Record")                       # takes the focus from the field
    assert any(item.property("text") == "Name the gesture first." for item in window.items())
    for letter in "wave":
        QTest.keyClick(window.window, letter)
    window.settle()
    assert window.find("Gesture name", "QQuickTextField").property("text") == "wave"


def test_search_finds_what_is_not_a_video_option(window):
    window.open("settings:guard")
    window.find("Search settings", "QQuickTextField").setProperty("text", "autostart")
    window.settle()
    assert window.find("Start with Windows")
    window.click("Clear the search")
    assert window.find("Search settings", "QQuickTextField").property("text") == ""


def test_settings_open_where_they_were_left(window):
    window.open("settings", WIDE)
    window.click("Hotkeys")
    window.open("main")
    window.open("settings", WIDE)
    assert window.app.state.get("route") == "settings:hotkeys"


def test_random_effect_does_not_touch_the_chosen_one(window):
    effects = window.app.editors.effects
    effects.refresh()
    effects.choose("fire")
    effects.surprise()
    shown = window.app.state.get("fx")
    assert (shown["name"], shown["id"], shown["main"], shown["unsaved"]) == ("New effect", "", False, True)
    effects.surprise()
    effects.revert()
    assert (window.app.state.get("fx")["id"], window.app.state.get("fx")["unsaved"]) == ("fire", False)


def test_a_taught_gesture_asks_what_it_should_do(window):
    """After the recording nothing happened, and the gesture did nothing."""
    gestures = window.app.editors.gestures
    hand = Hand("", 0.9, None, 0.0, np.zeros((21, 2), np.float32), np.zeros((21, 3), np.float32), 0.0)
    window.app.state.put(poseChoices=[{"value": "pose/wave", "label": "Wave"}], outcomeChoices=[])
    window.app.editors.gestures.refresh = lambda: None
    window.app._use_profile = lambda: None
    window.open("settings:gesture")
    window.click("Teach a gesture of my own")
    gestures._pose_ready = make_pose("Wave", [hand] * 6, "pose/wave")
    gestures.keepPose()
    window.settle()
    assert window.find("Step 1, One hand").property("current") == "pose/wave"
    window.app.profile.poses = []
    window.app.profile.path.unlink(missing_ok=True)


def test_untouched_random_effect_is_left_without_a_question(window):
    effects = window.app.editors.effects
    effects.refresh()
    window.open("effects")
    effects.surprise()
    window.click("Back")
    assert window.app.state.get("route") == "main"
    window.open("effects")
    effects.set("seconds", 3.0)
    window.click("Back")
    assert window.app.state.get("route") == "effects", "changes of the person were lost silently"
    window.click("Discard changes")
    assert window.app.state.get("route") == "main"


def test_effect_page_opens_with_the_effect_in_use(window):
    window.app.profile.default_effect = "fire"   # chosen with the knob in the main window
    window.open("effects")
    assert window.app.state.get("fx")["id"] == "fire" and window.app.state.get("fx")["main"]


def test_another_camera_is_chosen_from_the_main_window(window, engine):
    app = window.app
    app.state.put(cameraName="HD Webcam", cameraLive=True, setupDone=True, locked=False,
                  cameras=[{"name": "HD Webcam", "on": True}, {"name": "USB", "on": False}])
    app.findCameras = lambda: None
    window.settle()
    window.click("Camera: HD Webcam")
    assert app.state.get("page") == "camera"
    texts = {str(item.property("text")) for item in window.items() if item.inherits("QQuickText")}
    assert not any(text.startswith("Step ") for text in texts), "this is not the first run"
    app.state.put(locked=True)                   # the other camera has no room picture yet
    window.settle()
    assert window.find("Capture the empty room")
    window.click("Back")
    assert app.state.get("page") == "main"


def test_pages_with_sliders_show_what_they_change(window):
    def shown():
        return [item.property("source") for item in window.items() if item.inherits("QQuickPaintedItem")
                or item.metaObject().className().startswith("VideoView")]
    for page, source in (("picture", "call"), ("echo", "call"), ("mask", "preview")):
        for size in (WIDE, COMPACT):
            window.open(f"settings:{page}", size)
            assert shown() == [source], page
    window.open("settings:sound")
    assert shown() == []


def test_active_preset_is_marked(window):
    settings = window.app.editors.settings
    assert settings.active_preset() == "clean"
    opt.load_preset("noir")
    assert settings.active_preset() == "noir"
    opt.set("picture.grain", 0.1)
    assert settings.active_preset() == ""


def test_many_copies_are_removed_only_after_a_second_press(window, engine, monkeypatch):
    app, said = window.app, []
    monkeypatch.setattr(app, "notify", lambda text: said.append(text.key))
    app.loops.layers = [object(), object()]
    app.act("do/clear")
    assert len(app.loops.layers) == 2 and said == ["notice.clear_again"]
    app.act("do/clear")
    assert app.loops.layers == []


def test_recording_can_be_finished_while_hidden(window, engine, monkeypatch):
    app, done = window.app, []
    monkeypatch.setattr(type(app.loops), "recording", property(lambda self: True))
    monkeypatch.setattr(app.loops, "record", lambda: done.append(True))
    engine.hidden = True
    app.act("do/record")
    assert done == [True]


def test_hints_stop_when_the_person_is_used_to_them(window):
    assert [window.app.first_times("light") for _ in range(5)] == [True, True, True, False, False]


@pytest.mark.parametrize("before", [False, True])
def test_first_start_of_this_version_keeps_the_habits_of_old_users(window, before):
    app = window.app
    app.profile.path.unlink(missing_ok=True)
    app.prefs["setup_done"] = before
    opt.stored = set()
    app._load_gestures()
    assert away_caption() == ("Be right back" if before else "")
    assert sum(combo.enabled for combo in app.profile.combos) == (7 if before else 1)
    assert opt["gesture.confirm"] is not before
    assert app.profile.path.is_file() and app.prefs["edition"] == 1
    app.profile.path.unlink()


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
