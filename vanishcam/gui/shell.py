"""The shell: state for QML, the main window, the floating indicator and the tray icon."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import shiboken6
from PySide6.QtCore import QEvent, QObject, QRect, QSize, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QAction, QActionGroup, QFontDatabase, QGuiApplication, QImage
from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent, QQmlPropertyMap, qmlRegisterType
from PySide6.QtQuick import QQuickImageProvider, QQuickWindow
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QMenu, QStyleFactory, QSystemTrayIcon

from ..base import APP_NAME, UserError, log
from ..i18n import LANGUAGES, Text, t
from ..library import RANDOM
from ..options import OPTIONS, away_caption, opt, preset_label
from . import system, video
from .icons import app_icon, app_pixmap, lens_image, line_image, tray_icon

if TYPE_CHECKING:
    from ..app import App

# Draw in the main thread. With a separate thread Qt would wait for Python exactly when Python waits for Qt
# (for example, when the theme changes), and the window would freeze. The call loses no frames because of this.
os.environ.setdefault("QSG_RENDER_LOOP", "basic")

HERE = Path(__file__).parent
QML_DIR = HERE / "qml"
FONTS = HERE / "fonts"
FULL, COMPACT, LOW = QSize(1184, 644), QSize(460, 660), QSize(898, 342)


def check_files() -> int:
    """For the self-check: whether all files are in place and Qt has everything they ask for."""
    files = [*QML_DIR.glob("*.qml")]
    if not (QML_DIR / "Main.qml").is_file() or len(list(FONTS.glob("*.ttf"))) < 3:
        raise UserError(Text("check.files_missing", folder=HERE))
    needed = QGuiApplication.instance() or QGuiApplication([])
    qmlRegisterType(video.VideoView, "VanishCam", 1, 0, "VideoView")
    engine = QQmlApplicationEngine()
    for file in files:
        component = QQmlComponent(engine, QUrl.fromLocalFile(str(file)))
        if component.isError():
            raise UserError(Text("check.file_broken", reason=component.errorString().strip()))
    del engine, needed
    return len(files)


class State(QQmlPropertyMap):
    """Everything QML shows. put() does nothing when the value is the same, so it can be called every frame."""

    def __init__(self) -> None:
        super().__init__()
        self._last: dict[str, Any] = {}
        for key in OPTIONS:
            self.put_option(key)

    def put(self, **values: Any) -> None:
        for key, value in values.items():
            if key not in self._last or self._last[key] != value:
                self._last[key] = value
                self.insert(key, value)

    def get(self, key: str, default: Any = None) -> Any:
        return self._last.get(key, default)

    def put_option(self, key: str) -> None:
        """The option guard.on is guard_on in QML."""
        if key in OPTIONS:
            self.put(**{key.replace(".", "_"): away_caption() if key == "guard.away_text" else opt[key]})
        elif key == "zones":
            self.put(zones=opt.extra("zones", []))


class Pictures(QQuickImageProvider):
    """Effect pictures and the app icon: image://pictures/name."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.images: dict[str, np.ndarray] = {}

    def requestImage(self, name: str, size: QSize, _requested: QSize) -> QImage:
        name = name.split("?")[0]
        kind, _, rest = name.partition("/")
        if kind == "app":
            return app_pixmap(int(rest)).toImage()
        if kind == "line":                       # line/name/colour/stroke/size
            shape, color, stroke, pixels = rest.split("/")
            return line_image(shape, f"#{color}", stroke, int(pixels))
        if kind == "lens":                       # lens/rim colour/line colour or 0/size
            rim, cross, pixels = rest.split("/")
            return lens_image(f"#{rim}", "" if cross == "0" else f"#{cross}", int(pixels))
        pixels = self.images.get(name)
        if pixels is None:
            image = QImage(2, 2, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(Qt.GlobalColor.transparent)
            return image
        height, width = pixels.shape[:2]
        return QImage(pixels.data, width, height, width * 3, QImage.Format.Format_BGR888).copy()


class Shell(QObject):
    def __init__(self, app: App) -> None:
        super().__init__()
        self._app = app
        self.ready = False
        self.pictures = Pictures()
        self._window: QQuickWindow | None = None
        self._indicator: QQuickWindow | None = None
        self._qml: QQmlApplicationEngine | None = None
        self._tray: QSystemTrayIcon | None = None
        self._tray_shown: tuple = ()
        self._told_about_tray = False
        self._topmost = False
        qt = app.qt
        qt.setApplicationName(APP_NAME)
        qt.setApplicationDisplayName(APP_NAME)
        qt.setWindowIcon(app_icon())
        qt.setQuitOnLastWindowClosed(False)
        if "windows11" in (name.lower() for name in QStyleFactory.keys()):
            qt.setStyle("windows11")             # the tray menu looks like the system ones
        for font in FONTS.glob("*.ttf"):
            QFontDatabase.addApplicationFont(str(font))
        QQuickStyle.setStyle("Basic")            # the colour dialog cannot restyle the native controls
        # Native letters are the sharpest, but at 125% or 150% those between two pixels lose a part of their strokes.
        whole = qt.primaryScreen().devicePixelRatio().is_integer()
        kinds = QQuickWindow.TextRenderType
        QQuickWindow.setTextRenderType(kinds.NativeTextRendering if whole else kinds.QtTextRendering)
        qt.styleHints().colorSchemeChanged.connect(lambda _scheme: self.restyle())
        self._system_dark = qt.styleHints().colorScheme() == Qt.ColorScheme.Dark

    # ── Start and end ──

    def start(self, show: bool) -> None:
        self.restyle()
        app = self._app
        video.sources = {name: (lambda name=name: app.frame_of(name)) for name in ("call", "camera", "preview", "doubt")}
        video.hands = lambda: app.gesture.hands if app.engine is not None else []
        qmlRegisterType(video.VideoView, "VanishCam", 1, 0, "VideoView")
        self._qml = engine = QQmlApplicationEngine()
        engine.warnings.connect(lambda warnings: [log.warning("QML: %s", w.toString()) for w in warnings])
        engine.addImageProvider("pictures", self.pictures)
        context = engine.rootContext()
        editors = app.editors
        for name, value in (("S", app.state), ("app", app), ("fx", editors.effects), ("look", editors.light),
                            ("gest", editors.gestures), ("home", editors.guard), ("band", editors.loops),
                            ("cfg", editors.settings),
                            ("TEXTS", t.texts), ("SHELL", self)):
            context.setContextProperty(name, value)
        for name in ("Main.qml", "Indicator.qml"):
            engine.load(QUrl.fromLocalFile(str(QML_DIR / name)))
        if len(engine.rootObjects()) != 2:
            raise RuntimeError("the window did not open, see the log")
        self._window, self._indicator = engine.rootObjects()
        self._window.installEventFilter(self)
        self._place_window()
        self._window.visibilityChanged.connect(lambda _how: self._manners())
        self._build_tray()
        self.ready = True
        if show:
            self.show()
        if not system.hide_from_capture(int(self._indicator.winId())):
            log.info("This Windows version cannot hide the indicator from screen sharing")

    def stop(self) -> None:
        self.ready = False
        if self._tray is not None:
            self._tray.hide()
        for window in (self._window, self._indicator):
            if window is not None:
                window.removeEventFilter(self)
                window.close()

    def destroy(self) -> None:
        """Deletes the QML objects while their data is alive, otherwise each of them complains in the log.

        Not a part of stop(): that one may be called by a button of the window, which must outlive its own click.
        """
        if self._qml is not None:
            shiboken6.delete(self._qml)
            self._qml = self._window = self._indicator = None

    # ── Look ──

    @property
    def dark(self) -> bool:
        theme = self._app.prefs["theme"]
        return self._system_dark if theme == "system" else theme == "dark"

    def restyle(self) -> None:
        """The theme for QML, the window buttons and the menu. The theme of the app may differ from the system one."""
        hints, theme = self._app.qt.styleHints(), self._app.prefs["theme"]
        if theme == "system":
            hints.unsetColorScheme()
            self._system_dark = hints.colorScheme() == Qt.ColorScheme.Dark
        else:
            wanted = Qt.ColorScheme.Dark if theme == "dark" else Qt.ColorScheme.Light
            if hints.colorScheme() != wanted:
                hints.setColorScheme(wanted)
        self._app.state.put(dark=self.dark)
        self._tray_shown = ()
        if self._tray is not None:
            self._build_menu()

    # ── Window ──

    @property
    def window_visible(self) -> bool:
        window = self._window
        return window is not None and window.isVisible() and window.visibility() != QQuickWindow.Visibility.Minimized

    @property
    def window_active(self) -> bool:
        return self.window_visible and self._window.isActive()

    def _manners(self) -> None:
        def keep() -> None:
            if self.ready and self._window.isVisible():
                system.keep_window_manners(int(self._window.winId()))

        QTimer.singleShot(50, keep)              # Qt has just set its own style, ours must be the last

    def _free(self) -> QRect:
        screen = self._window.screen() or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def _place_window(self) -> None:
        self.resize(self._app.prefs["compact"])

    @Slot(bool)
    def resize(self, compact: bool) -> None:
        """The full window goes to the middle of the screen, the compact one above the tray.

        If there is little space, takes the size that fits.
        """
        free, window = self._free(), self._window
        if window.visibility() in (QQuickWindow.Visibility.Maximized, QQuickWindow.Visibility.FullScreen):
            window.showNormal()
        size = COMPACT if compact else FULL
        if size.width() > free.width() - 8 or size.height() > free.height() - 40:
            size = LOW if free.height() < COMPACT.height() + 40 else COMPACT
        window.resize(size)
        if compact:
            window.setPosition(free.right() - size.width() - 16, free.bottom() - size.height() - 16)
        else:
            window.setPosition(free.center().x() - size.width() // 2,
                               max(free.top() + 34, free.center().y() - size.height() // 2))
        self._app.prefs["compact"] = compact

    def show(self, topmost: bool = False) -> None:
        window = self._window
        if window is None:
            return
        if topmost and not self._topmost:
            self._topmost = True
            window.setFlag(Qt.WindowType.WindowStaysOnTopHint, True)
            self._manners()
        if window.visibility() == QQuickWindow.Visibility.Minimized:
            window.showNormal()
        window.show()
        window.raise_()
        window.requestActivate()

    def lower(self) -> None:
        """After capturing the room the window no longer has to stay on top of the call."""
        if self._topmost:
            self._topmost = False
            visible = self._window.isVisible()
            self._window.setFlag(Qt.WindowType.WindowStaysOnTopHint, False)
            if visible:                          # it may have been closed during the countdown
                self._manners()
                self._window.show()

    def hide(self) -> None:
        if self._window is not None:
            self._window.hide()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._window and event.type() == QEvent.Type.Close and self.ready:
            if self._app.prefs["close"] == "quit":
                self._app.cancelCapture()
                self._app.post(self._app.quit)
            else:
                self._app.window_closed()
                self.hide()
                if self._app.first_times("tray") or not self._told_about_tray:
                    self._told_about_tray = True
                    self.message(t("notice.still_running"))
            event.ignore()
            return True
        return super().eventFilter(watched, event)

    def refresh_video(self) -> None:
        video.VideoView.refresh_all()

    # ── Indicator ──

    def _show_indicator(self) -> None:
        app, state = self._app, self._app.state
        rule = app.prefs["indicator"]
        away = state.get("hidden") or state.get("moving") or state.get("cameraLost")
        wanted = app.engine is not None and not state.get("locked") and (rule == "always" or rule == "hidden" and bool(away))
        window = self._indicator
        if wanted and not window.isVisible():
            place, free = app.prefs["indicator_at"], self._free()
            at = (free.center().x() - window.width() // 2, free.top() + 24)
            if place and any(screen.geometry().contains(place[0] + 20, place[1] + 20) for screen in QGuiApplication.screens()):
                at = place
            window.setPosition(int(at[0]), int(at[1]))
            window.show()
        elif not wanted and window.isVisible():
            window.hide()

    @Slot()
    def remember_indicator(self) -> None:
        self._app.prefs["indicator_at"] = [self._indicator.x(), self._indicator.y()]

    # ── Tray ──

    def _build_tray(self) -> None:
        self._menu = QMenu()
        self._tray = QSystemTrayIcon(tray_icon("open", system.taskbar_is_dark()), self)
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._tray_clicked)
        self._build_menu()
        self._menu.aboutToShow.connect(self._build_menu)
        self._tray.show()

    def _tray_clicked(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        """One click: the window as it was left. Double click: the full window."""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.resize(False)
            self.show()
        elif reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self.window_active:
                self.hide()
            else:
                self.show()

    def _build_menu(self) -> None:
        app, menu = self._app, self._menu
        menu.clear()
        live = app.engine is not None

        def key(name: str) -> str:
            letter = opt[f"system.key_{name}"]
            return f"\tCtrl+Alt+{letter}" if letter else ""

        def add(where: QMenu, text: str, action: Any, keys: str = "", on: bool | None = None, enabled: bool = True) -> QAction:
            item = where.addAction(text.replace("&", "&&") + keys)
            item.triggered.connect(lambda _checked=False: action())
            item.setEnabled(enabled)
            if on is not None:
                item.setCheckable(True)
                item.setChecked(bool(on))
            return item

        def options(title: str, items: list[tuple[str, str]], current: str, choose: Any) -> None:
            sub = menu.addMenu(title)
            group = QActionGroup(sub)
            for value, name in items:
                group.addAction(add(sub, name, lambda value=value: choose(value), on=value == current))

        def languages() -> None:
            options(t("tray.language"), list(LANGUAGES.items()), app.prefs["language"],
                    lambda code: app.setPref("language", code))

        if not live:
            add(menu, t("tray.open", app=APP_NAME), self.show)
            languages()
            add(menu, t("tray.quit"), app.quit)
            return
        ready = app.engine.has_background
        first = "common.reappear" if app.engine.hidden else "common.vanish" if ready else "tray.vanish_after_capture"
        add(menu, t(first), app.toggle, key("toggle") if ready else "", enabled=ready)
        options(t("tray.main_effect"),
                [*((e.id, app.library.label(e)) for e in app.library.all()), (RANDOM, t("effects.different_each_time"))],
                app.profile.default_effect, app.editors.effects.make_main)
        menu.addSeparator()
        add(menu, t("section.guard"), lambda: app.act("do/guard"), key("guard"), opt["guard.on"])
        add(menu, t("section.light"), lambda: app.act("do/light"), key("light"), opt["light.on"])
        options(t("tray.which_light"), [(look.id, app.lights.label(look)) for look in app.lights.all()], app.rig.look.id,
                lambda value: opt.set_extra("light.look", value))
        add(menu, t("section.echo"), lambda: app.act("do/echo"), key("echo"), opt["echo.on"])
        band = menu.addMenu(t("section.loop"))
        add(band, t("tray.record"), lambda: app.act("do/record"), key("record"))
        add(band, t("option.system.key_undo"), lambda: app.act("do/undo"), key("undo"))
        add(band, t("band.pause"), lambda: app.act("do/pause"), on=app.loops.paused)
        add(band, t("option.system.key_clear"), lambda: app.act("do/clear"), key("clear"))
        add(band, t("tray.console"), lambda: self._open("settings:loop"))
        menu.addSeparator()
        options(t("common.presets"), [(name, preset_label(name)) for name in opt.presets()],
                app.editors.settings.active_preset(), app.usePreset)
        add(menu, t("section.gesture"), app.toggle_gestures, key("gesture"), app.gesture.enabled)
        add(menu, t("section.sound"), app.toggle_sound, on=app.sound.enabled)
        add(menu, t("look_page.floating_indicator"), lambda: app.setPref(
            "indicator", "never" if app.prefs["indicator"] != "never" else "hidden"), on=app.prefs["indicator"] != "never")
        add(menu, t("common.capture_again" if ready else "common.capture_the_room"), app.capture, key("background"))
        menu.addSeparator()
        add(menu, t("tray.open", app=APP_NAME), lambda: self._open("main"))
        add(menu, t("common.settings"), lambda: self._open("settings"))
        languages()
        add(menu, t("tray.quit"), app.quit)

    def _open(self, route: str) -> None:
        if route != "main" or not self.window_visible:
            self.resize(False)
        self._app.go(route)

    def message(self, text: str) -> None:
        if self._tray is not None:
            self._tray.showMessage(APP_NAME, text[:250], app_icon(), 5000)

    def tick(self) -> None:
        state = self._app.state
        kind = "problem" if state.get("problem") or state.get("cameraLost") else (
            "moving" if state.get("moving") else "closed" if state.get("gone") else "open")
        moving = "tray.still_visible" if state.get("hidden") else "tray.already_visible"       # leaving or coming back
        text = t({"problem": "tray.needs_attention", "moving": moving, "closed": "tray.hidden",
                  "open": "tray.visible"}[kind])
        shown = kind, text, system.taskbar_is_dark()
        if shown != self._tray_shown and self._tray is not None:
            self._tray_shown = shown
            self._tray.setIcon(tray_icon(kind, shown[2]))
            self._tray.setToolTip(f"{APP_NAME}: {shown[1]}")
        self._show_indicator()
