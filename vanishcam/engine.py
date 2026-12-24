"""The engine: decides for every frame what the call sees and sends it to the virtual camera."""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable
from typing import Any

import cv2
import numpy as np

from . import obs, simulation
from .base import UserError, log
from .common import BLANK, MASK_H, MASK_W, Frame, Latest
from .effects import ASH, Effect
from .gestures import Hand
from .i18n import Text, why
from .light import LightRig
from .looper import EchoTrail, LoopStation
from .options import away_caption, opt
from .scene import SceneJob, SceneRenderer, picture_changed
from .settings import FPS, HEIGHT, WIDTH
from .video import Background, CameraThread, Matte, MattingThread

MATTE_TIMEOUT = 1.0              # s; longer than this without a fresh mask counts as a failure


def open_virtual_camera() -> obs.ObsCamera | simulation.FakeOutput:
    if simulation.active.no_obs:
        return simulation.FakeOutput((WIDTH, HEIGHT), FPS, simulation.active.save)
    try:
        return obs.ObsCamera(WIDTH, HEIGHT, FPS)
    except obs.CameraMissing as error:
        raise UserError(Text("error.obs_missing"), "none") from error
    except obs.CameraBusy as error:
        raise UserError(Text("error.obs_busy"), "busy") from error
    except (OSError, ValueError) as error:       # Windows gave no memory for the frames
        log.warning("Virtual camera: %r", error)
        raise UserError(Text("error.obs_failed", reason=why(error)), "busy") from error


class Engine(threading.Thread):
    """The main rule: `hidden` is what the person wants.

    As soon as they want to be invisible or hide the household, any failure leads to the captured room
    and never to live video.
    """

    def __init__(self, camera: CameraThread, matting: MattingThread, notify: Callable[[Text], None],
                 on_animation: Callable[[bool | None, Effect], None] = lambda vanishing, effect: None,
                 rig: LightRig | None = None, loops: LoopStation | None = None,
                 hands: Callable[[], list[Hand]] = lambda: [], sound_level: Callable[[], float] = lambda: 0.0) -> None:
        super().__init__(name="engine", daemon=True)
        self.hidden = False
        self.in_transition = False
        self.output = Latest()
        self.output_ready = threading.Event()
        self.output_error: UserError | None = None
        self.has_background = False
        self.default_effect: Effect = ASH    # for the hotkey and the menu
        self.stop_event = threading.Event()
        self._camera = camera
        self._matting = matting
        self._notify = notify
        self._on_animation = on_animation    # True vanishing, False reappearing, None the animation was interrupted
        self._rig = rig
        self._loops = loops
        self._echo = EchoTrail()
        self._hands = hands
        self._sound_level = sound_level
        self._commands: queue.SimpleQueue[tuple[str, Any]] = queue.SimpleQueue()
        self._renderer: SceneRenderer | None = None
        self._effect: Effect = ASH           # the one playing now
        self._background: Background | None = None
        self._hidden_image: np.ndarray | None = None  # the room matched to the current brightness
        self._origin: tuple[float, float] | None = None
        self._requested_at = 0.0
        self._begun = False
        self._seconds = 0.0                  # position in the animation: 0 the person is whole, the end means they are gone
        self._last_tick = time.perf_counter()
        self._matte: Matte | None = None     # the last one processed
        self._modes_since: float | None = None
        self._center: np.ndarray | None = None        # where "Follow me" looks
        self._away_since: float | None = None
        self._failures: list[float] = []
        self._retry_at = 0.0                 # gives the graphics card a rest after a failure

    # Other threads call these methods.
    def toggle(self, origin: tuple[float, float] | None = None, effect: Effect | None = None) -> None:
        self._commands.put(("toggle", (origin, effect)))

    def set_background(self, background: Background) -> None:
        self._commands.put(("background", background))

    def forget_background(self) -> None:
        """Another camera sees another room. While the person is hidden, the call keeps the old picture."""
        self._commands.put(("forget", None))

    def learn_background(self, background: Background) -> None:
        """A background the app has updated by itself."""
        self._commands.put(("learned", background))

    @property
    def progress(self) -> float:
        """How far the person is gone: 0 visible, 1 the call sees an empty room. The shutter plate follows this number."""
        if not self.in_transition or not self._begun:
            return 1.0 if self.hidden != self.in_transition else 0.0
        return min(max(self._seconds / self._effect.seconds, 0.0), 1.0)

    @property
    def guarding(self) -> bool:
        return opt["guard.on"] and self._background is not None

    def run(self) -> None:
        self._warm_up()  # warms up the shaders so that the first vanishing does not stutter
        while not self.stop_event.is_set():
            try:
                output = open_virtual_camera()
            except UserError as error:
                self.output_error = error
                self.stop_event.wait(2.0)
                continue
            self.output_error = None
            self.output_ready.set()
            log.info("Virtual camera: %s", output.device)
            try:
                while not self.stop_event.is_set():
                    image = self._next_image()
                    output.send(image)
                    self.output.put(image)
                    output.sleep_until_next_frame()
            except Exception:
                log.exception("Output to the virtual camera failed")
                self._notify(Text("notice.output_lost"))
                self.stop_event.wait(1.0)
            finally:
                output.close()
        self._drop_renderer()

    # ── One frame ──

    def _next_image(self) -> np.ndarray:
        now = time.perf_counter()
        elapsed = min(now - self._last_tick, 0.1)
        self._last_tick = now
        self._run_commands(now)
        try:
            if self._loops is not None:
                self._loops.tick()
            if now < self._retry_at:
                return self._safe_view()
            return self._compose(now, elapsed)
        except Exception:
            self._recover(now)
            return self._safe_view()

    def _compose(self, now: float, elapsed: float) -> np.ndarray:
        light_on = self._rig is not None and self._rig.lit
        loops_on = self._loops is not None and self._loops.active
        echo_on = opt["echo.on"]
        zones = bool(opt.extra("zones")) and self._background is not None
        follow = opt["picture.follow"] and opt["picture.zoom"] > 1.0
        special = self.guarding or light_on or loops_on or echo_on or zones or follow
        if not echo_on:
            self._echo.clear()
        if not (special or self.in_transition or picture_changed()):
            self._modes_since = None
            return self._plain_view()

        needs_matte = special or self.in_transition
        matte = None
        if needs_matte:
            self._modes_since = self._modes_since or now
            if light_on:
                self._matting.need_height()
            self._matting.keep_awake()
            matte = self._matting.mattes.get()
            if matte is None or now - matte.frame.t > MATTE_TIMEOUT:
                # A hotkey may have woken the mask just now: _advance waits for it, and that is not a failure yet.
                waking = self.in_transition and not self._begun
                if not waking and (self.in_transition or (
                        not self.hidden and now - self._modes_since > MATTE_TIMEOUT)):
                    raise RuntimeError("the mask is not updating")
                if not self.hidden and not waking:   # the mode was turned on just now: wait a moment for the first mask
                    return self.output.get() if self.output.get() is not None else self._safe_view()
                matte = None
            elif matte is not self._matte:
                self._matte = matte
                self._notice(matte, now, loops_on, echo_on)
        effect, hidden = self._advance(matte, now, elapsed)

        # In a transition everything is computed from the frame of the mask: the two never drift apart.
        if hidden >= 1.0:
            image, matte = self._hidden_view(), None
        elif matte is not None:
            image = matte.frame.image
        else:
            image = self._live_view()
        job = SceneJob(matte, image, hidden, effect)
        if loops_on and (hidden < 1.0 or opt["loop.when_hidden"]):
            job.sprites += self._loops.sprites(now)
        if echo_on and hidden < 0.5:
            job.sprites += self._echo.sprites(now)
        if light_on and (hidden < 1.0 or opt["light.when_hidden"]):
            job.height = self._height(matte, hidden)
            job.light = self._rig.frame(now, self._hands(), job.height, self._sound_level())
        job.caption = self._caption(matte, now)
        return self._get_renderer().render(job, center=tuple(self._center) if follow and self._center is not None else None)

    def _notice(self, matte: Matte, now: float, loops_on: bool, echo_on: bool) -> None:
        """A new frame with a mask: remember it for the copies, the tracking and the caption."""
        visible = not self.hidden and not self.in_transition
        if loops_on and visible:
            self._loops.collect(matte)
        if echo_on and visible:
            self._echo.collect(matte)
        weight = matte.body.sum()
        if weight > 200:
            rows = float((matte.body.sum(axis=1) * np.arange(MASK_H)).sum() / weight) / MASK_H
            columns = float((matte.body.sum(axis=0) * np.arange(MASK_W)).sum() / weight) / MASK_W
            top = float(np.argmax(matte.body.max(axis=1) > 0.5)) / MASK_H
            wanted = np.array([columns, min(rows, top + 0.42 / opt["picture.zoom"])])
            speed = opt["picture.follow_speed"] * 0.12
            self._center = wanted if self._center is None else self._center + (wanted - self._center) * speed
        if matte.present:
            self._away_since = None
        elif self._away_since is None:
            self._away_since = now

    def _caption(self, matte: Matte | None, now: float) -> str:
        if not self.guarding or self.hidden or matte is None or self._away_since is None or opt["guard.away"] != "room":
            return ""
        return away_caption() if now - self._away_since > opt["guard.away_after"] else ""

    def _height(self, matte: Matte | None, hidden: float) -> np.ndarray:
        plate = self._matting.relief.plate
        if plate is None:
            plate = np.zeros((MASK_H, MASK_W), np.float32)
        if matte is None or matte.height is None:
            return plate
        return matte.height if hidden <= 0.0 else matte.height * (1.0 - hidden) + plate * hidden

    def _advance(self, matte: Matte | None, now: float, elapsed: float) -> tuple[tuple[float, bool] | None, float]:
        """Moves the animation. Returns (time and direction, how far the person is gone)."""
        steady = 1.0 if self.hidden else 0.0
        if not self.in_transition:
            return None, steady
        if not self._begun:
            if matte is None or matte.frame.t < self._requested_at - 0.15:
                if now - self._requested_at > MATTE_TIMEOUT:
                    raise RuntimeError("the mask did not arrive in time")
                return None, 1.0 - steady            # still the previous state
            self._get_renderer().effects.begin(matte, self._origin, self._effect)
            self._begun = True
            self._on_animation(self.hidden, self._effect)
        self._seconds += elapsed if self.hidden else -elapsed
        if self.hidden and self._seconds >= self._effect.seconds:
            self._hidden_image = self._background.with_gain(matte.gain)
            self.in_transition = False
            return None, 1.0
        if not self.hidden and self._seconds <= 0.0:
            self.in_transition = False
            return None, 0.0
        part = min(self._seconds / (self._effect.seconds * self._effect.wave), 1.0)
        return (self._seconds, self.hidden), min(part * part * (3 - 2 * part), 0.999)

    # ── Commands ──

    def _run_commands(self, now: float) -> None:
        while True:
            try:
                command, value = self._commands.get_nowait()
            except queue.Empty:
                return
            if command == "forget":
                if not self.hidden and not self.in_transition:
                    self._background = self._matting.background = None
                    self.has_background = False
            elif command in ("background", "learned"):
                if command == "learned" and (self.hidden or self.in_transition):
                    continue                         # the background stays as it is while the person is invisible
                self._background = value
                if command == "background":
                    self._matting.background = value
                self._hidden_image = value.image
                self.has_background = True
                if self._renderer is not None:
                    try:
                        self._renderer.set_background(value)
                    except Exception:
                        log.exception("The background did not reach the graphics card")
                        self._drop_renderer()
            elif self._background is None:
                self._notify(Text("notice.room_first"))
            elif self.in_transition:
                self.hidden = not self.hidden      # turn the animation around from where it is
                self._on_animation(None, self._effect)  # the sound from its start would no longer match the picture
                if not self._begun:
                    self.in_transition = False
            else:
                self.hidden = not self.hidden
                self.in_transition = True
                self._begun = False
                self._origin, effect = value
                self._effect = effect or self.default_effect
                self._requested_at = now
                self._seconds = 0.0 if self.hidden else self._effect.seconds
                self._matting.keep_awake()

    # ── Simple pictures ──

    def _live_view(self) -> np.ndarray:
        frame: Frame | None = self._camera.frames.get()
        return np.ascontiguousarray(frame.image) if frame is not None else BLANK

    def _hidden_view(self) -> np.ndarray:
        return self._hidden_image if self._hidden_image is not None else BLANK

    def _plain_view(self) -> np.ndarray:
        return self._hidden_view() if self.hidden else self._live_view()

    def _safe_view(self) -> np.ndarray:
        """What to show after a failure: an empty room is better than something the person wanted to hide."""
        view = self._hidden_view() if self.hidden or self.guarding else self._live_view()
        if opt.extra("zones") and view is not self._hidden_image:
            view = view.copy()                       # private zones are covered even without the graphics card
            for x0, y0, x1, y1 in opt.extra("zones"):
                area = view[int(y0 * HEIGHT):int(y1 * HEIGHT), int(x0 * WIDTH):int(x1 * WIDTH)]
                if area.size:
                    area[:] = cv2.blur(area, (61, 61))
        return view

    # ── Graphics card ──

    def _recover(self, now: float) -> None:
        log.exception("Effect failed")
        was_animating, self.in_transition = self.in_transition, False
        if was_animating:
            self._on_animation(None, self._effect)
        self._drop_renderer()
        self._modes_since = None
        self._failures = [at for at in self._failures if now - at < 10.0] + [now]
        self._retry_at = now + 0.4
        if was_animating or len(self._failures) == 2:    # a single hiccup is over before anybody could read about it
            self._notify(Text("notice.failed_room" if self.hidden or self.guarding else "notice.failed_video"))
        if len(self._failures) >= 5:                 # stop trying: turn the decorations off, keep the protection
            self._failures = []
            opt.set("light.on", False)
            opt.set("echo.on", False)
            if self._loops is not None:
                self._loops.clear()
            self._notify(Text("notice.modes_off"))

    def _get_renderer(self) -> SceneRenderer:
        if self._renderer is None:
            self._renderer = SceneRenderer()
            log.info("OpenGL: %s", self._renderer.gpu_name)
            if self._background is not None:
                self._renderer.set_background(self._background)
        return self._renderer

    def _warm_up(self) -> None:
        try:
            empty = np.zeros((MASK_H, MASK_W), np.float32)
            matte = Matte(Frame(BLANK, 0.0), empty, empty, np.ones(3, np.float32))
            self._get_renderer().render(SceneJob(matte, BLANK, 0.0, (1.0, True)))
        except Exception:
            log.exception("OpenGL is not available")
            self._drop_renderer()
            self._notify(Text("notice.no_opengl"))

    def _drop_renderer(self) -> None:
        renderer, self._renderer = self._renderer, None
        if renderer is not None:
            try:
                renderer.release()
            except Exception:
                log.exception("OpenGL was not released")
