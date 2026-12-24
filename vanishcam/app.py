"""The whole app: startup, window, tray, hotkeys, capturing the room, the self-check."""

from __future__ import annotations

import ctypes
import logging
import logging.handlers
import math
import os
import queue
import signal
import subprocess
import sys
import threading
import time
import webbrowser
import winsound
from collections.abc import Callable
from typing import Any

import cv2
import mediapipe as mp
import moderngl
import numpy as np
import sounddevice
from PySide6 import __version__ as QT_VERSION
from PySide6.QtCore import QObject, Qt, QTimer, Slot
from PySide6.QtWidgets import QApplication

from . import simulation
from .audio import AudioHub
from .base import (
    APP_NAME,
    DATA_DIR,
    EFFECTS_DIR,
    LIGHTS_DIR,
    LOG_FILE,
    MODELS_DIR,
    PROFILE_FILE,
    UserError,
    command,
    log,
    system_message,
)
from .common import BLANK, MASK_H, MASK_W, Frame, Latest
from .depth import DepthService
from .effects import Effect, EffectLibrary
from .engine import Engine, open_virtual_camera
from .faces import FaceThread, KnownFaces
from .gestures import ACTIONS, MAIN, Combo, GestureThread, Hand, Profile
from .gui import system
from .gui.editors import Editors
from .gui.prefs import CHOICES, Prefs, autostart, renew_autostart, set_autostart
from .gui.shell import Shell, State, check_files
from .i18n import Text, english, t, why
from .library import RANDOM
from .light import LightLibrary, LightRig
from .looper import LoopStation
from .models import DEPTH_MODEL, FACE_DETECTOR, FACE_RECOGNIZER, ModelFile, download_models, failure_reason, required_models
from .notices import NoticeQueue
from .options import OPTIONS, SECTIONS, opt, preset_label
from .preview import PreviewThread
from .scene import SceneJob, SceneRenderer
from .sound import EffectSound, find_call_device
from .video import Background, CameraInfo, CameraThread, Matte, Matting, MattingThread, list_physical_cameras

CAMERA_PATIENCE = 10.0           # s; how long to wait for the first frame before reporting a problem
PERSON = 0.015                   # share of the frame: more than this means somebody is in it
WAIT_TO_LEAVE = 12.0             # s; how long to wait after the countdown for the person to step out

# Hotkey actions. The letter of each one is in the option system.key_<action>.
HOTKEYS = ("toggle", "background", "gesture", "guard", "light", "pin", "next", "record", "undo", "clear", "echo")
_KEY_ACTIONS = {"guard": "do/guard", "light": "do/light", "pin": "do/pin", "next": "do/next_light", "record": "do/record",
                "undo": "do/undo", "clear": "do/clear", "echo": "do/echo", "background": "do/background"}


class App(QObject):
    """The app state for the window and the actions from it. QML calls the methods marked @Slot."""

    def __init__(self, qt: QApplication, in_tray: bool = False) -> None:
        super().__init__()
        self.qt = qt
        self.restart_wanted = False
        self._in_tray = in_tray                  # started together with Windows: do not show the window
        self._posted: queue.SimpleQueue[Callable[[], None]] = queue.SimpleQueue()
        self._notices: list[Text] = []           # what has to wait for the tray icon
        self._queue = NoticeQueue()
        self._threads: list[threading.Thread] = []
        self._matting_model: Matting | None = None
        self.sound = EffectSound()
        self.library = EffectLibrary(EFFECTS_DIR)
        self.lights = LightLibrary(LIGHTS_DIR)
        self._known = KnownFaces()
        self.depth = DepthService()
        self.hub = AudioHub()
        self.rig = LightRig(self.lights.get("orb"))
        self.loops = LoopStation(self.hub, self.notify)
        self.profile = Profile(PROFILE_FILE)
        self.prefs = Prefs()
        self._save_at: float | None = None       # when to write the changed settings
        self._providing = False                  # whether a model is being downloaded now
        self._alerted_at = -1e9
        self._cameras: list[CameraInfo] = []
        self._booting = False
        self._problem = ""                       # startup failure: model or model_broken
        self._failure: BaseException | None = None
        self._output_bad_since: float | None = None
        self._count_end: float | None = None
        self._capturing = False
        self._capture_when_live = False
        self._doubted: Background | None = None
        self._was_visible = True                 # whether the window was visible before capturing the room
        self._back_to = "main"                   # the page from which the room is being captured
        self._told_to_clear = -1e9               # when the person was asked to confirm removing all copies
        self._had_copies = False
        self._keys_held = False                  # the hotkeys rest while the person is choosing a new letter
        self._background_at = ""
        self._room_camera = ""                   # the camera that took the room picture
        self._hotkeys: system.HotkeyThread | None = None
        self._busy_keys: list[str] = []
        self._closing = False
        self.camera: CameraThread | None = None
        self.engine: Engine | None = None
        self.state = State()
        self.editors = Editors(self)
        t.language = self.prefs["language"]
        self.state.put(page="start", route="main", problem="", detail="", progressText="", progress=0.0, notice="",
                       cameras=[], cameraName="", cameraLive=False, cameraLost=False, output="wait", locked=True,
                       hidden=False, moving=False, gone=False, share=0.0, countLeft=0, person=False, busyKeys=[],
                       backgroundAt="", restart=False, handText="", version=QT_VERSION, countShare=0.0, effectName="",
                       effectSeconds=0.0, random=False, gestures=True, sound=True, paused=False, fxMain=0,
                       copies=False, byFingers=False, everyStart=False, keptAnyway=False, retouched=False, onlyYou=False,
                       setupDone=False)
        self._put_prefs()
        self.shell = Shell(self)
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)

    # Safe to call from any thread.
    def post(self, action: Callable[[], None]) -> None:
        self._posted.put(action)

    def notify(self, text: Text) -> None:
        self.post(lambda: self.show_notice(text))

    def show_notice(self, text: Text) -> None:
        if not self.shell.ready:
            self._notices.append(text)           # shown as soon as the tray icon appears
            return
        log.info("Notice: %s", text.english)
        if self.shell.window_active:
            self._queue.add(text, time.perf_counter())       # the window is in front of the person: a line is enough
        else:
            self.shell.message(str(text))

    # ── Startup ──

    def run(self) -> int:
        signal.signal(signal.SIGINT, lambda *_: self.post(self.quit))
        try:
            self.shell.start(show=not self._in_tray)
            self._boot()
            self._timer.start(16)
            code = self.qt.exec()
            self.quit()
            self.shell.destroy()
            return code
        except Exception as error:
            log.exception("Fatal error")
            system_message(t("error.crash", error=error, file=LOG_FILE))
            self.quit()
            return 1

    def _boot(self) -> None:
        """The heavy work runs in the background: the window shows the progress and stays responsive."""
        if self._booting:
            return
        self._booting, self._problem = True, ""

        def report(text: Text, part: float) -> None:
            self.post(lambda: self.state.put(progressText=str(text), progress=part))

        def job() -> None:
            try:
                report(Text("start.getting_ready"), 0.0)
                download_models(report)
                self._load_models(report)
                cameras = list_physical_cameras()
                self.post(lambda: self._launch(cameras))
            except UserError as error:
                kind, failure = error.code, error.__cause__ or error
                self.post(lambda: self._boot_failed(kind, failure))
            except Exception as error:
                log.exception("Startup failed")
                failure = error
                self.post(lambda: self._boot_failed("model_broken", failure))
            finally:
                self._booting = False

        threading.Thread(target=job, name="startup", daemon=True).start()

    def _boot_failed(self, kind: str, failure: BaseException) -> None:
        """The technical reason stays in the log, the person gets a plain explanation."""
        self._problem, self._failure = kind, failure
        self.state.put(detail=str(failure_reason(failure)))
        self.shell.show()

    def _load_models(self, report: Callable[[Text, float], None]) -> None:
        report(Text("start.loading_models"), 0.5)
        if self._matting_model is None:
            model = Matting()
            model.person_share(BLANK)
            self._matting_model = model
        if DEPTH_MODEL.is_ready():               # compiling takes 2-3 s: better now than in the middle of a call
            report(Text("start.preparing_relief"), 0.6)
            self.depth.start(BLANK)
        report(Text("start.preparing_effects"), 0.8)
        problems = [self._load_gestures(), *self.library.load(), *self.lights.load(), self._known.load()]
        self.rig.look = self.lights.get(opt.extra("light.look", "orb"))
        self.sound.connect()
        problems += [self.sound.prepare(effect) for effect in self.library.all()]
        for problem in filter(None, problems):
            self.notify(problem)

    def _load_gestures(self) -> Text | None:
        """The first start of this version writes the profile: a newcomer gets calm defaults, others keep their habits."""
        problem = self.profile.load()
        if self.prefs["edition"] < 1:
            if self.prefs["setup_done"]:
                self.profile.keep_old_habits()
                opt.set("gesture.confirm", False)
                if "guard.away_text" not in opt.stored:
                    opt.set("guard.away_text", "Be right back")
                self._save_at = time.perf_counter()
            try:
                self.profile.save()
                self.prefs["edition"] = 1
            except OSError as error:
                log.warning("Gestures not saved: %s", error)
        return problem

    def first_times(self, name: str, times: int = 3) -> bool:
        """For hints that a person needs only until they get used to a thing."""
        told = self.prefs["told"]
        if told.get(name, 0) >= times:
            return False
        self.prefs["told"] = told | {name: told.get(name, 0) + 1}
        return True

    def _launch(self, cameras: list[CameraInfo]) -> None:
        """The models are ready. Starts the threads with the last used camera, or with the first one."""
        self._cameras = cameras
        if not cameras:
            self._problem = "camera_none"
            self.shell.show()
            return
        self._problem = ""
        info = next((c for c in cameras if self.prefs["camera"] and self.prefs["camera"] in (c.path, c.name)), None)
        known = info is not None
        if self.camera is not None:
            self.camera.use(info or cameras[0])
            return
        self.camera = CameraThread(info or cameras[0], self.notify)
        self.faces = FaceThread(self.camera.frames, self._known)
        self.matting = MattingThread(self._matting_model, self.camera.frames, self.depth, self.faces)
        self.gesture = GestureThread(self.camera.frames, self.matting.keep_awake, self._on_gesture)
        self.engine = Engine(self.camera, self.matting, self.notify, self._on_animation, self.rig, self.loops,
                             lambda: self.gesture.hands, self._sound_level)
        self.preview = PreviewThread(self.matting, LightRig(self.rig.look), lambda: self.gesture.hands)
        self.gesture.tracking = self._needs_hand
        self.gesture.accept = self._is_my_hand
        self.matting.hands = lambda: [hand.center for hand in self.gesture.hands]
        self.matting.may_learn = lambda: not (self.engine.hidden or self.engine.in_transition or self.gesture.paused)
        self.matting.on_learned = self.engine.learn_background
        self._threads = [self.camera, self.faces, self.matting, self.engine, self.gesture, self.preview]
        self._use_profile()
        self.gesture.paused = True
        for thread in self._threads:
            thread.start()
        opt.on_change = lambda key: self.post(lambda: self._option_changed(key))
        self.restart_hotkeys()
        self._provide_for_modes()
        self.editors.start()
        for text in self._notices:
            self.show_notice(text)
        self._notices.clear()
        if not self.prefs["setup_done"] or not known:
            self.state.put(page="camera")
            self.shell.show()
        else:
            self.state.put(page="main")
            if not self._in_tray:                # as soon as everything is ready, ask to step out of frame
                self._capture_when_live = True
        self.state.put(cameras=self._camera_list())

    def _camera_list(self) -> list[dict[str, Any]]:
        now = self.camera.info if self.camera else None
        return [{"name": c.name, "on": c == now} for c in self._cameras]

    # ── Models that not everybody needs ──
    @staticmethod
    def _models_for_modes() -> list[ModelFile]:
        """What the enabled modes need to work at full strength."""
        wanted = []
        if opt["guard.on"]:
            wanted.append(FACE_DETECTOR)
            if opt["guard.keep"] == "face":
                wanted.append(FACE_RECOGNIZER)
        if (opt["light.on"] and opt["light.depth"] != "simple") or (opt["guard.on"] and opt["guard.depth"]):
            wanted.append(DEPTH_MODEL)
        return wanted

    def _provide_for_modes(self) -> None:
        if wanted := self._models_for_modes():
            self.provide(wanted)

    def provide(self, models: list[ModelFile], then: Callable[[], None] | None = None) -> None:
        """Downloads models in the background. Until then the modes run simplified. then: what is waiting for them."""
        missing = [model for model in models if not model.is_ready()]
        start_depth = DEPTH_MODEL in models and not self.depth.ready
        if not missing and not start_depth:
            if then is not None:
                then()
            return
        if self._providing:
            if missing:
                self.notify(Text("notice.models_busy"))
            return
        self._providing = True
        guarding = opt["guard.on"] and self.engine.has_background and then is None

        def job() -> None:
            try:
                if missing:
                    size = math.ceil(sum(model.megabytes for model in missing))
                    self.notify(Text("notice.guard_loading", size=size) if guarding else Text("notice.models_loading", size=size))
                    download_models(lambda _text, _part: None, missing)
                if start_depth:
                    frame = self.camera.frames.get()
                    self.depth.start(frame.image if frame else BLANK)
                if missing:
                    self.notify(Text("notice.guard_ready") if guarding else Text("notice.models_ready"))
                if then is not None:
                    self.post(then)
            except UserError as error:           # the reason first: a long file name used to push it out of the line
                log.warning("Model not downloaded: %s", english(error))
                reason = failure_reason(error.__cause__ or error)
                if then is not None:
                    self.notify(Text("notice.download_failed", reason=reason))
                elif reason.key == "reason.offline":
                    self.notify(Text("notice.no_internet"))
                else:
                    self.notify(Text("notice.model_failed", reason=reason))
            except Exception:
                log.exception("Model not prepared")
            finally:
                self._providing = False
                self.post(self._provide_again)

        threading.Thread(target=job, name="models", daemon=True).start()

    def _provide_again(self) -> None:
        """While one model was downloading, a mode that needs another one could have been turned on."""
        if opt["guard.on"] and not FACE_DETECTOR.is_ready() and DEPTH_MODEL.is_ready():
            self.provide([FACE_DETECTOR])

    # ── Settings ──

    def _option_changed(self, key: str) -> None:
        self._save_at = time.perf_counter() + 0.8
        self.state.put_option(key)
        if key in ("guard.on", "guard.keep", "guard.depth", "light.on", "light.depth"):
            self._provide_for_modes()
        if key == "guard.on" and opt[key] and not self.engine.has_background:
            self.show_notice(Text("notice.guard_needs_room"))
        if key == "light.on" and opt[key] and self.rig.in_hand and self.state.get("route") != "settings:light" \
                and self.first_times("light"):
            self.show_notice(Text("notice.raise_a_hand"))
        if key == "light.react" and opt[key] == "mic" or key == "light.on" and opt["light.react"] == "mic" and opt[key]:
            try:
                self.hub.open_mic()
            except Exception as error:
                self.show_notice(Text("notice.no_microphone", reason=why(error)))
        if key == "light.look":
            self.rig.look = self.lights.get(opt.extra("light.look", "orb"))
        if key == "sound.on":
            self.sound.enabled = opt[key]
        if key.startswith("system.key_"):
            self.restart_hotkeys()
        elif key in OPTIONS and OPTIONS[key].setting and key.startswith(("system.size", "system.fps", "system.camera",
                                                                         "system.seg", "system.part")):
            self.state.put(restart=True)
        self.editors.option_changed(key)

    def _save_options(self) -> None:
        self._save_at = None
        try:
            opt.save()
        except OSError as error:
            log.exception("Settings not saved")
            self.show_notice(Text("notice.settings_not_saved", reason=why(error)))

    @Slot(str)
    def usePreset(self, name: str) -> None:
        if problem := opt.load_preset(name):
            self.show_notice(problem)
        self._option_changed("light.look")
        self.state.put_option("zones")
        self.show_notice(Text("notice.preset_on", name=preset_label(name)))

    def _put_prefs(self) -> None:
        language = self.prefs["language"]
        self.state.put(theme=self.prefs["theme"], language=language, indicator=self.prefs["indicator"], close=self.prefs["close"],
                       motion=self.prefs["motion"], autostart=autostart(), indicatorSmall=self.prefs["indicator_small"],
                       lastSection=self.prefs["section"],
                       reduced=self.prefs["motion"] == "less" or not system.animations_enabled())

    @Slot(str, str)
    def setPref(self, key: str, value: str) -> None:
        if key not in CHOICES or value not in CHOICES[key]:
            return
        self.prefs[key] = value
        t.language = self.prefs["language"]
        self._put_prefs()
        if key == "language":
            self.state.put_option("guard.away_text")
            if self._failure is not None:
                self.state.put(detail=str(failure_reason(self._failure)))
            self.editors.refresh()
        self.shell.restyle()

    @Slot(bool)
    def setIndicatorSmall(self, small: bool) -> None:
        self.prefs["indicator_small"] = small
        self._put_prefs()

    @Slot(bool)
    def setAutostart(self, on: bool) -> None:
        try:
            set_autostart(on)
        except OSError as error:
            log.warning("Autostart: %s", error)
            self.show_notice(Text("notice.autostart_failed", reason=why(error)))
        self._put_prefs()

    # ── Hotkeys ──

    def restart_hotkeys(self) -> None:
        if self._hotkeys is not None:
            self._hotkeys.stop()
            self._hotkeys = None
        if self._keys_held:
            return
        actions: dict[str, tuple[str, Callable[[], None]]] = {}
        for name in HOTKEYS:
            run = self.toggle if name == "toggle" else (lambda: self.post(self.toggle_gestures)) if name == "gesture" else (
                lambda name=name: self.act(_KEY_ACTIONS[name]))
            actions[name] = opt[f"system.key_{name}"], run
        self._hotkeys = system.HotkeyThread(actions, lambda busy: self.post(lambda: self._keys_ready(busy)))
        self._hotkeys.start()

    def _keys_ready(self, busy: list[str]) -> None:
        fresh = [name for name in busy if name not in self._busy_keys]
        self._busy_keys = busy
        self.state.put(busyKeys=busy)
        if fresh:
            self.show_notice(Text("notice.keys_taken", keys=", ".join(
                f"Ctrl+Alt+{opt[f'system.key_{name}']}" for name in fresh)))

    @Slot(bool)
    def holdHotkeys(self, hold: bool) -> None:
        """While a new letter is being chosen, the shortcuts must reach the window and do nothing."""
        if hold != self._keys_held and self.engine is not None and not self._closing:
            self._keys_held = hold
            self.restart_hotkeys()

    @Slot(str, int, int, result=bool)
    def pressHotkey(self, name: str, scan_code: int, key: int) -> bool:
        """The key by its place on the keyboard: in the Ukrainian layout the same key types another letter."""
        letter = system.letter_of(scan_code) or (chr(key) if 65 <= key <= 90 else "")
        if letter:
            self.setHotkey(name, letter)
        return bool(letter)

    @Slot(str, str)
    def setHotkey(self, name: str, letter: str) -> None:
        """If another action of the app already has the letter, the two swap."""
        letter = letter.upper()
        key = f"system.key_{name}"
        if name not in HOTKEYS or letter not in OPTIONS[key].choices:
            return
        for other in HOTKEYS:
            if other != name and letter and opt[f"system.key_{other}"] == letter:
                mine = opt[key]
                opt.set(f"system.key_{other}", mine)
                action, loser = Text(f"option.system.key_{name}"), Text(f"option.system.key_{other}")
                self.show_notice(Text("notice.keys_swapped", action=action, letter=letter, other=loser, old=mine) if mine else
                                 Text("notice.key_moved", action=action, letter=letter, other=loser))
        opt.set(key, letter)

    @Slot()
    def resetHotkeys(self) -> None:
        for name in HOTKEYS:
            opt.set(f"system.key_{name}", OPTIONS[f"system.key_{name}"].default)

    # ── Hands, sound and actions ──

    def _needs_hand(self) -> bool:
        return (opt["light.on"] and self.rig.in_hand) or (self.preview.active.is_set() and self.preview.mode == "light")

    def _is_my_hand(self, hand: Hand) -> bool:
        """Gestures of the people the app hides do nothing."""
        if not self.engine.guarding:
            return True
        matte = self.matting.mattes.get()
        if matte is None or matte.hide is None or time.perf_counter() - matte.frame.t > 1.0:
            return True
        rows = np.clip((hand.points[:, 1] * MASK_H).astype(int), 0, MASK_H - 1)
        columns = np.clip((hand.points[:, 0] * MASK_W).astype(int), 0, MASK_W - 1)
        return float((matte.hide[rows, columns] > 0.5).mean()) < 0.5

    def _sound_level(self) -> float:
        if opt["light.react"] == "mic":
            return self.hub.level
        return self.loops.loudness(time.perf_counter())

    def _on_gesture(self, combo: Combo, origin: tuple[float, float] | None) -> None:
        """Called by the recognition thread."""
        if opt["gesture.confirm"]:
            self.post(lambda: self._tell_gesture(combo))
        if combo.effect in ACTIONS:
            self.act(combo.effect)
        else:
            chosen = self.profile.default_effect if combo.effect == MAIN else combo.effect
            self.engine.toggle(origin, self.library.get(chosen))

    def _tell_gesture(self, combo: Combo) -> None:
        """Without this it is not clear why the person has just vanished. Windows notifications come only the first times."""
        first = self.first_times("gesture")
        shown = self.editors.gestures.describe(combo)
        text = Text("notice.gesture_first", name=shown) if first else Text("notice.gesture", name=shown)
        if self.shell.window_visible:
            log.info("Notice: %s", text.english)
            self._queue.add(text, time.perf_counter())
        elif first:
            self.show_notice(text)

    def act(self, name: str) -> None:
        """Runs an action from ACTIONS. Safe to call from any thread."""
        if name == "do/light":
            opt.set("light.on", not opt["light.on"])
        elif name == "do/pin":
            if opt["light.on"]:
                self.rig.pin()
        elif name == "do/next_light":
            looks = self.lights.all()
            current = next((n for n, look in enumerate(looks) if look.id == self.rig.look.id), -1)
            look = looks[(current + 1) % len(looks)]
            opt.set_extra("light.look", look.id)
            self.notify(Text("notice.light", name=self.lights.label(look)))
        elif name == "do/guard":
            opt.set("guard.on", not opt["guard.on"])
            if not opt["guard.on"]:
                self.notify(Text("notice.guard_off"))
            elif self.engine.has_background and all(model.is_ready() for model in self._models_for_modes()):
                self.notify(Text("notice.guard_on"))         # otherwise another notice tells what is missing
        elif name == "do/echo":
            opt.set("echo.on", not opt["echo.on"])
        elif name == "do/record":
            if self.engine.hidden and not (self.loops.recording or self.loops.counting_in):      # finishing is always possible
                self.notify(Text("notice.record_needs_you"))
            else:
                self.loops.record()
        elif name == "do/undo":
            self.loops.undo()
        elif name == "do/clear":
            now, count = time.perf_counter(), len(self.loops.layers)
            if count > 1 and now - self._told_to_clear > 5.0:        # there is nowhere to get the copies back from
                self._told_to_clear = now
                self.notify(Text("notice.clear_again", n=count))
            else:
                self._told_to_clear = -1e9
                self.loops.clear()
        elif name == "do/pause":
            self.loops.pause()
        elif name == "do/background":
            self.post(self.capture)

    def _watch_visitors(self) -> None:
        """Tells the owner that somebody is behind them, although the call does not see it."""
        if not self.engine.guarding or not (opt["guard.alert"] or opt["guard.alert_sound"]):
            return
        if self._providing:                      # until the models are here, the call may still see the visitor
            return
        matte, now = self.matting.mattes.get(), time.perf_counter()
        if matte is None or matte.visitors < 0.006 or now - matte.frame.t > 0.5:
            return
        if now - self._alerted_at < opt["guard.alert_pause"]:
            return
        self._alerted_at = now
        if opt["guard.alert"]:
            self.show_notice(Text("notice.visitor"))
        if opt["guard.alert_sound"]:
            threading.Thread(target=lambda: winsound.Beep(660, 90), daemon=True).start()

    def _on_animation(self, vanishing: bool | None, effect: Effect) -> None:
        """Called by the engine when an animation starts or is interrupted."""
        self.post(self.sound.stop if vanishing is None else lambda: self.sound.play(vanishing, effect))

    def _use_profile(self) -> None:
        self.gesture.configure(self.profile.combos, self.profile.poses)
        if self.profile.default_effect != RANDOM:
            self.engine.default_effect = self.library.get(self.profile.default_effect)

    def apply_profile(self) -> None:
        """Saves the gestures and the main effect and puts them to work at once."""
        try:
            self.profile.save()
        except OSError as error:
            log.exception("Gestures not saved")
            self.show_notice(Text("notice.changes_not_saved", reason=why(error)))
        self._use_profile()
        effects = self.library.all()
        threading.Thread(target=lambda: [self.sound.prepare(effect) for effect in effects],
                         name="sounds", daemon=True).start()

    # ── Actions from the window ──

    @Slot()
    def toggle(self) -> None:
        """The shutter, the hotkey, the menu. Safe to call from any thread."""
        if self.engine is not None:
            self.engine.toggle(None, self.library.get(self.profile.default_effect))

    @Slot(str)
    def do(self, name: str) -> None:
        if self.engine is not None and name in ACTIONS:
            self.act(name)

    @Slot(str)
    def go(self, route: str) -> None:
        self.state.put(route=route)
        if route.startswith("settings:"):
            self.prefs["section"] = route.partition(":")[2]
            self.state.put(lastSection=self.prefs["section"])
        self.shell.show()

    def toggle_gestures(self) -> None:
        self.gesture.enabled = not self.gesture.enabled
        self.show_notice(Text("notice.gestures_on" if self.gesture.enabled else "notice.gestures_off"))

    def toggle_sound(self) -> None:
        self.sound.enabled = not self.sound.enabled
        if not self.sound.enabled:
            self.sound.stop()

    @Slot(int)
    def useCamera(self, number: int) -> None:
        if self.camera is not None and 0 <= number < len(self._cameras):
            before = self._camera_id()
            self.camera.use(self._cameras[number])
            self._remember_camera()
            if opt["guard.on"] and self.engine.has_background and self._camera_id() != before:
                self.show_notice(Text("notice.guard_needs_room"))
            self.state.put(cameras=self._camera_list())

    def _camera_id(self) -> str:
        return self.camera.info.path or self.camera.info.name

    def _remember_camera(self) -> None:
        self.prefs["camera"] = self._camera_id()

    @Slot()
    def findCameras(self) -> None:
        """Reads the camera list again: a new one was plugged in or a busy one was released."""
        def job() -> None:
            cameras = list_physical_cameras()
            self.post(lambda: self._found(cameras))

        threading.Thread(target=job, name="cameras", daemon=True).start()

    def _found(self, cameras: list[CameraInfo]) -> None:
        self._cameras = cameras
        self.state.put(cameras=self._camera_list())

    @Slot()
    def retry(self) -> None:
        """"Try again" on the error screen."""
        if self.camera is None:
            self._boot()
        else:
            self.camera.use(self.camera.info)
            self._output_bad_since = None
        self.findCameras()

    @Slot(str)
    def page(self, name: str) -> None:
        """The steps of the first run."""
        if name == "camera":
            self.findCameras()
        if name == "output" and self.camera is not None:
            self._remember_camera()
        if name == "main":
            self.prefs["setup_done"] = True
        self.state.put(page=name, route="main")

    @Slot(str)
    def open(self, what: str) -> None:
        """A site, a folder or a Windows page. Only addresses from this list."""
        if what == "obs":
            webbrowser.open("https://obsproject.com/download")
        elif what == "privacy":
            os.startfile("ms-settings:privacy-webcam")
        elif what == "log":
            os.startfile(LOG_FILE)
        elif what == "models":
            MODELS_DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(MODELS_DIR)
        elif what == "folder":
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(DATA_DIR)

    @Slot(str)
    def copy(self, what: str) -> None:
        text = "winget install OBSProject.OBSStudio" if what == "winget" else "\n".join(
            model.url for model in required_models() if not model.is_ready())
        self.qt.clipboard().setText(text)
        self.show_notice(Text("notice.copied"))

    # ── Capturing the room ──

    @Slot()
    def capture(self) -> None:
        if self.camera is None or self._count_end is not None or self._capturing or self._doubted is not None:
            return
        self.gesture.paused = True
        self._was_visible = self.shell.window_visible
        page = self.state.get("page")
        if page != "doubt":                      # after a doubtful picture the place to return to stays the same
            self._back_to = "main" if page == "camera" and self.prefs["setup_done"] else page
        self._count_end = time.perf_counter() + opt["system.countdown"]
        self.state.put(page="count", countLeft=int(opt["system.countdown"]), person=False,
                       everyStart=self._back_to == "main" and not self._background_at)
        self.shell.show(topmost=True)

    @Slot()
    def cancelCapture(self) -> None:
        if self._capturing:                      # the frames are being taken, it is a fraction of a second
            return
        self._count_end = self._doubted = None
        self._leave_capture()

    def window_closed(self) -> None:
        """The countdown goes on without the window: the person was told that they need not watch it."""
        self._was_visible = False
        if self._doubted is not None:            # nobody will answer the question now
            self.cancelCapture()
            self.show_notice(Text("notice.somebody_was_in_frame"))

    def _person_in_frame(self) -> bool:
        self.matting.keep_awake()
        matte = self.matting.mattes.get()
        return matte is not None and time.perf_counter() - matte.frame.t < 0.7 and float((matte.body > 0.5).mean()) > PERSON

    def _count(self, now: float) -> None:
        if self._count_end is None:
            return
        someone = self._person_in_frame()
        left = self._count_end - now
        self.state.put(countLeft=max(math.ceil(left), 0), person=someone,
                       countShare=min(max(1.0 - left / max(opt["system.countdown"], 1), 0.0), 1.0))
        if left <= 0 and not (someone and left > -WAIT_TO_LEAVE):
            self._count_end, self._capturing = None, True
            threading.Thread(target=self._collect_background, name="background", daemon=True).start()

    def _collect_background(self) -> None:
        """Runs in a background thread. What the call sees does not change meanwhile."""
        try:
            images: list[np.ndarray] = []
            version = self.camera.frames.version
            while len(images) < opt["system.background_frames"]:
                version, frame = self.camera.frames.wait_newer(version, 2.0)
                if frame is None:
                    raise UserError(Text("notice.camera_stopped"))
                images.append(frame.image)
            background = Background.from_frames(images)
            share = self._matting_model.person_share(background.image)
            if opt["system.beep"]:               # the high one means "come back", the low one means "look here"
                winsound.Beep(880, 160) if share <= PERSON else winsound.Beep(330, 400)
            self.post(lambda: self._background_ready(background, share))
        except Exception as error:
            text = error.args[0] if isinstance(error, UserError) else Text("notice.capture_failed", reason=why(error))
            log.exception("Room not captured")
            self.post(lambda: self._background_failed(text))

    def _background_ready(self, background: Background, person_share: float) -> None:
        self._capturing = False
        log.info("Room captured, person share %.1f%%", person_share * 100)
        if person_share > PERSON:                # somebody seems to be in the picture: let the person decide
            self._doubted = background
            self.state.put(page="doubt")
            self.shell.show(topmost=True)
            return
        self._keep_background(background)

    @Slot(bool)
    def answerDoubt(self, keep: bool) -> None:
        background, self._doubted = self._doubted, None
        if keep and background is not None:
            self._keep_background(background)
            self.state.put(keptAnyway=True)
        else:
            self._doubted = None
            self.capture()

    def _keep_background(self, background: Background) -> None:
        first = not self.engine.has_background
        self.engine.set_background(background)
        self.state.put(keptAnyway=False)
        self._background_at = time.strftime("%H:%M")
        self._room_camera = self._camera_id()
        self._leave_capture()
        if self._back_to != "main":              # the last step of the first run
            self._remember_camera()
            self.prefs["setup_done"] = True      # nothing more is needed, even if the window is closed right here
            self.state.put(page="done")
            self.shell.show()
            return
        self.show_notice(Text("notice.room_updated" if not first else "notice.room_heard_by_all" if self.sound.heard_in_call
                              else "notice.room_heard_by_you"))

    def _background_failed(self, text: Text) -> None:
        self._capturing = False
        self._leave_capture()
        self.show_notice(text)

    def _leave_capture(self) -> None:
        self.gesture.paused = False
        self.state.put(page=self._back_to)
        self.shell.lower()
        if not self._was_visible:
            self.shell.hide()

    # ── State for the window ──

    def frame_of(self, source: str) -> tuple[int, np.ndarray | None]:
        """Frames for the live pictures in the window."""
        if self.camera is None:
            return 0, None
        if source == "call":
            latest = self.engine.output
            return latest.version, latest.get()
        if source == "camera":
            frame: Frame | None = self.camera.frames.get()
            return self.camera.frames.version, frame.image if frame is not None else None
        if source == "preview":
            return self.preview.output.version, self.preview.output.get()
        if source == "doubt" and self._doubted is not None:
            return id(self._doubted), self._doubted.image
        return 0, None

    def _tick(self) -> None:
        if self._closing:
            return
        try:
            self._step()
        except Exception:                        # one failure in the window must not stop the rest
            log.exception("Interface failed")

    def _step(self) -> None:
        while not self._posted.empty():
            self._posted.get()()
            if self._closing:
                return
        self.shell.refresh_video()
        now = time.perf_counter()
        if self._save_at is not None and now > self._save_at:
            self._save_options()
        self._queue.tick(now)
        self.state.put(notice=str(self._queue.current or ""))
        if self.engine is None:
            self.state.put(problem=self._problem)
            self.shell.tick()
            return
        self._watch_devices(now)
        self._count(now)
        self._show_shutter()
        self._watch_visitors()
        self._watch_copies()
        self.editors.tick()
        self.shell.tick()

    def _watch_devices(self, now: float) -> None:
        frame: Frame | None = self.camera.frames.get()
        live = frame is not None and now - frame.t < 2.5
        error = self.engine.output_error
        if error is None:
            self._output_bad_since = None
        elif self._output_bad_since is None:
            self._output_bad_since = now
        output = "ok" if error is None and self.engine.output_ready.is_set() else (
            "wait" if error is None else error.code)
        problem = self._problem
        if not problem and frame is None and now - self.camera.opened_at > CAMERA_PATIENCE:
            problem = "camera_busy"
        if not problem and output in ("none", "busy") and (self.state.get("page") != "camera"):
            problem = f"output_{output}"
        if not problem and output == "wait" and now - self.camera.opened_at > 2 * CAMERA_PATIENCE:
            problem = "output_busy"
        self.state.put(problem=problem, output=output, cameraLive=live, cameraName=self.camera.info.name,
                       cameraLost=frame is not None and not live)
        if live and self._capture_when_live and output == "ok":
            self._capture_when_live = False
            self.capture()

    def _watch_copies(self) -> None:
        """The first copy plays exactly where the person sits, so it is easy to miss."""
        have = bool(self.loops.layers)
        if have and not self._had_copies and opt["loop.layout"] == "recorded" and self.first_times("copy"):
            self.show_notice(Text("notice.move_aside"))
        self._had_copies = have

    def _show_shutter(self) -> None:
        engine = self.engine
        if engine.has_background and not engine.hidden and not engine.in_transition and self._camera_id() != self._room_camera:
            engine.forget_background()
        locked = not engine.has_background
        effect = engine.default_effect if self.profile.default_effect == RANDOM else self.library.get(self.profile.default_effect)
        self.state.put(
            hidden=engine.hidden, moving=engine.in_transition, gone=engine.hidden and not engine.in_transition,
            share=round(engine.progress, 4), locked=locked, backgroundAt=self._background_at,
            effectName=t("effects.different_each_time") if self.profile.default_effect == RANDOM else self.library.label(effect),
            effectSeconds=effect.seconds, random=self.profile.default_effect == RANDOM,
            gestures=self.gesture.enabled, sound=self.sound.enabled, paused=self.loops.paused,
            copies=(not engine.hidden or opt["loop.when_hidden"]) and any(
                layer.shots and not layer.muted for layer in self.loops.layers),
            onlyYou=engine.guarding and not self._providing and all(model.is_ready() for model in self._models_for_modes()),
            retouched=any(opt[option.key] != option.default for options in SECTIONS["picture"].values() for option in options),
            setupDone=self.prefs["setup_done"], byFingers=self.gesture.enabled and any(
                combo.enabled and combo.steps == (("Victory",),) and combo.effect not in ACTIONS
                for combo in self.profile.combos))

    # ── The end ──

    @Slot()
    def restart(self) -> None:
        self.restart_wanted = True
        self.quit()

    @Slot()
    def quit(self) -> None:
        if self._closing:
            return
        self._closing = True
        log.info("Closing")
        self._timer.stop()
        self.shell.stop()
        if self._hotkeys is not None:
            self._hotkeys.stop()
        for thread in self._threads:
            thread.stop_event.set()
        for thread in self._threads:             # the threads release both cameras themselves
            thread.join(timeout=4.0)
            if thread.is_alive():
                log.warning("The thread %s did not stop in time", thread.name)
        self.loops.close()
        if self._save_at is not None:
            self._save_options()
        if self._matting_model is not None:
            self._matting_model.close()
        self.qt.quit()


def self_check() -> int:
    """Checks everything that can be checked without turning the physical camera on."""
    failures = 0

    def step(name: str, action: Callable[[], str]) -> None:
        nonlocal failures
        try:
            print(t("check.passed", name=t(f"check.{name}"), result=action()))
        except Exception as error:
            failures += 1
            print(t("check.failed", name=t(f"check.{name}"), result=error))

    def cameras() -> str:
        found = list_physical_cameras()
        if not found:
            raise UserError(Text("error.no_physical_camera"))
        return t("check.cameras_found", n=len(found), names=", ".join(camera.name for camera in found))

    def output() -> str:
        with open_virtual_camera() as camera:
            camera.send(BLANK)
            return camera.device

    def models() -> str:
        download_models(lambda _text, _part: None)
        Matting().close()
        GestureThread(Latest(), lambda: None, lambda combo, origin: None)
        return ", ".join(model.name for model in required_models())

    def effects() -> str:
        library = EffectLibrary(EFFECTS_DIR)
        if problems := library.load():
            raise UserError(problems[0])
        renderer = SceneRenderer()
        body = np.zeros((MASK_H, MASK_W), np.float32)
        cv2.ellipse(body, (MASK_W // 2, MASK_H * 2 // 3), (60, 80), 0, 0, 360, 1.0, -1)
        matte = Matte(Frame(BLANK, 0.0), body, body, np.ones(3, np.float32))
        renderer.set_background(Background(BLANK))
        slowest = 0.0
        for effect in library.all():
            renderer.effects.begin(matte, None, effect)
            renderer.render(SceneJob(matte, BLANK, 0.5, (0.1, True)))
            started = time.perf_counter()
            for number in range(15):
                renderer.render(SceneJob(matte, BLANK, 0.5, (effect.seconds * number / 15, True)))
            slowest = max(slowest, (time.perf_counter() - started) / 15 * 1000)
        renderer.release()
        verdict = "" if slowest < 25 else "; " + t("check.slow")
        return t("check.effects_done", n=len(library.all()), gpu=renderer.gpu_name, ms=f"{slowest:.1f}") + verdict

    def lights() -> str:
        library = LightLibrary(LIGHTS_DIR)
        if problems := library.load():
            raise UserError(problems[0])
        renderer, body = SceneRenderer(), np.zeros((MASK_H, MASK_W), np.float32)
        height = np.zeros((MASK_H, MASK_W), np.float32)
        height[60:, 120:260] = 0.6
        matte = Matte(Frame(BLANK, 0.0), body, body, np.ones(3, np.float32))
        started = time.perf_counter()
        for look in library.all():
            renderer.render(SceneJob(matte, BLANK, height=height, light=LightRig(look).frame(1.0, [], height, 0.0, True)))
        milliseconds = (time.perf_counter() - started) / len(library.all()) * 1000
        renderer.release()
        return t("check.lights_done", n=len(library.all()), ms=f"{milliseconds:.1f}")

    def depth() -> str:
        if not DEPTH_MODEL.is_ready():
            return t("check.depth_later")
        service = DepthService()
        service.start(BLANK)
        return service.status

    def settings_file() -> str:
        return t("check.settings_done", n=len(OPTIONS), changed=len(opt.changed()))

    def gestures() -> str:
        profile = Profile(PROFILE_FILE)
        if problem := profile.load():
            raise UserError(problem)
        return t("check.combos", n=len(profile.combos)) + ", " + t("check.own_gestures", n=len(profile.poses))

    def interface() -> str:
        return t("check.window_done", qt=QT_VERSION, n=check_files())

    def call_sound() -> str:
        number = find_call_device()
        if number is None:
            return t("check.no_cable")
        return t("check.cable", name=sounddevice.query_devices(number)["name"])

    print(f"Python {sys.version.split()[0]}, OpenCV {cv2.__version__}, MediaPipe {mp.__version__}, "
          f"NumPy {np.__version__}, ModernGL {moderngl.__version__}")
    for name, action in (("cameras", cameras), ("output", output), ("models", models), ("call_sound", call_sound),
                         ("gestures", gestures), ("effects", effects), ("lights", lights), ("depth", depth),
                         ("settings", settings_file), ("window", interface)):
        step(name, action)
    print(t("check.problems", n=failures) if failures else t("check.all_ready"))
    return 1 if failures else 0


def setup_logging() -> None:
    handlers: list[logging.Handler] = []
    if sys.stderr is not None:                   # pythonw.exe has no console
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):   # not when the answer is collected for a message box
                stream.reconfigure(encoding="utf-8", errors="replace")
        handlers.append(logging.StreamHandler())
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.handlers.RotatingFileHandler(
            LOG_FILE, maxBytes=500_000, backupCount=1, encoding="utf-8"))
    except OSError:
        pass                                     # the folder is read-only: work without a log
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(threadName)s: %(message)s")


def main(problem: Text | None = None, tray: bool = False, check: bool = False, simulated: bool = False) -> int:
    setup_logging()
    if problem is not None:
        log.warning("%s", problem.english)
    if check:
        return self_check()
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    # A test may run next to the real app and next to other tests with their own folders.
    single = f"{APP_NAME} {str(DATA_DIR).replace(os.sep, '/')}" if simulated else APP_NAME
    mutex = kernel32.CreateMutexW(None, False, f"Local\\{single}")
    if ctypes.get_last_error() == 183:           # ERROR_ALREADY_EXISTS
        system_message(t("error.already_running", app=APP_NAME), error=False)
        return 0
    restart = False
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_NAME)   # our own icon on the taskbar
        if not simulated:
            renew_autostart()
        qt = QApplication(sys.argv[:1])
        app = App(qt, tray)
        if simulation.active.seconds:
            QTimer.singleShot(int(simulation.active.seconds * 1000), app.quit)
        if problem is not None:
            app.notify(problem)
        code = app.run()
        restart = app.restart_wanted
        return code
    finally:
        kernel32.CloseHandle(mutex)
        if restart:
            again = sys.argv[1:] if simulated else []        # a test on a video must not turn the webcam on
            # Without the variable the new copy of a packed app would think that it is a part of this one.
            subprocess.Popen([sys.executable, *command(*again)[1:]], env=os.environ | {"PYINSTALLER_RESET_ENVIRONMENT": "1"})
