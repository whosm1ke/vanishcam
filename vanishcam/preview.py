"""The test on the effect and light pages: an effect in a loop, or light. Nothing from here goes to the virtual camera."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

import numpy as np

from .base import log
from .common import Latest
from .effects import ASH, Effect
from .gestures import Hand
from .i18n import Text, why
from .light import LightRig
from .scene import SceneJob, SceneRenderer
from .settings import FPS
from .video import Matte, MattingThread


class PreviewThread(threading.Thread):
    PAUSE = 0.7                  # s between vanishing and reappearing

    def __init__(self, matting: MattingThread, rig: LightRig, hands: Callable[[], list[Hand]]) -> None:
        super().__init__(name="preview", daemon=True)
        self.mode = "effect"     # effect or light
        self.effect: Effect = ASH
        self.rig = rig           # a separate light: changes are visible here even while it is off in the call
        self.origin: tuple[float, float] | None = None   # the hand in the frame, if visible
        self.active = threading.Event()
        self.stop_event = threading.Event()
        self.output = Latest()
        self.problem = ""
        self.progress = 0.0      # where the effect is now: 0 visible, 1 empty
        self.held: float | None = None       # stop at this share of the effect; None: play in a loop
        self._drawn: tuple[float, Effect] | None = None
        self._restart = True
        self._matting = matting
        self._hands = hands
        self._clock = 0.0
        self._phase = -1

    def restart(self) -> None:
        self._restart = True

    def run(self) -> None:
        renderer: SceneRenderer | None = None
        shown_background = None
        last = time.perf_counter()
        while not self.stop_event.is_set():
            if not self.active.is_set():
                self.active.wait(0.3)
                last = time.perf_counter()
                continue
            started = time.perf_counter()
            elapsed, last = min(started - last, 0.1), started
            try:
                self._matting.keep_awake()
                if self.mode == "light":
                    self._matting.need_height()
                matte: Matte | None = self._matting.mattes.get()
                background = self._matting.background
                if background is None or matte is None:
                    self.problem = "" if background is not None else Text("preview.room_first")
                    self.stop_event.wait(0.05)
                    continue
                if renderer is None:
                    renderer = SceneRenderer()
                if shown_background is not background:
                    renderer.set_background(background)
                    shown_background = background
                self.problem = "" if matte.body.max() > 0.5 else Text("preview.get_in_frame")
                draw = self._draw_light if self.mode == "light" else self._draw_effect
                self.output.put(draw(renderer, matte, elapsed, started))
            except Exception as error:
                log.exception("Preview failed")
                self.problem = Text("preview.failed", reason=why(error))
                if renderer is not None:
                    renderer.release()
                renderer = shown_background = None
                self.stop_event.wait(1.0)
            self.stop_event.wait(max(0.0, 1.0 / FPS - (time.perf_counter() - started)))
        if renderer is not None:
            renderer.release()

    def _draw_light(self, renderer: SceneRenderer, matte: Matte, _elapsed: float, now: float) -> np.ndarray:
        light = self.rig.frame(now, self._hands(), matte.height, 0.5, force=True)
        return renderer.render(SceneJob(matte, matte.frame.image, light=light, height=matte.height))

    def _draw_effect(self, renderer: SceneRenderer, matte: Matte, elapsed: float, _now: float) -> np.ndarray:
        effect = self.effect
        if renderer.effects.effect is not effect:
            renderer.effects.use_effect(effect)
        if self.held is not None:
            return self._draw_held(renderer, matte, effect, self.held)
        if self._restart or self._drawn is not None:
            self._restart, self._clock, self._phase, self._drawn = False, 0.0, -1, None
        # The loop: visible, vanishing, empty, reappearing.
        self._clock = (self._clock + elapsed) % (2 * (effect.seconds + self.PAUSE))
        step = self._clock - self.PAUSE
        if step < 0:
            phase, seconds = 0, 0.0
        elif step < effect.seconds:
            phase, seconds = 1, step
        elif step < effect.seconds + self.PAUSE:
            phase, seconds = 2, effect.seconds
        else:
            phase, seconds = 3, 2 * effect.seconds + self.PAUSE - step
        self.progress = min(seconds / effect.seconds, 1.0)
        if phase != self._phase:
            self._phase = phase
            if phase in (1, 3):
                renderer.effects.begin(matte, self.origin, effect)
        return renderer.effects.render(matte, seconds, vanishing=phase == 1)

    def _draw_held(self, renderer: SceneRenderer, matte: Matte, effect: Effect, part: float) -> np.ndarray:
        """A stopped effect. Particles remember their path, so we get to the wanted moment step by step."""
        self.progress = part
        seconds = part * effect.seconds
        if self._drawn != (part, effect):
            self._drawn = part, effect
            renderer.effects.begin(matte, self.origin, effect)
            steps = max(int(seconds * 24), 1)
            for step in range(1, steps):
                renderer.effects.render(matte, seconds * step / steps, vanishing=True)
        return renderer.effects.render(matte, seconds, vanishing=True)
