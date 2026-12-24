"""What the person makes: effects, light, gestures, faces, layers, presets. Data and checks are here, the look is in QML."""

from __future__ import annotations

import os
import random
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

import cv2
import numpy as np
from PySide6.QtCore import QObject, QUrl, Slot

from ..audio import microphones
from ..base import UserError, log
from ..common import MASK_H, MASK_W, Frame
from ..effects import FRONTS, SHAPES, SLIDERS, SOUNDS, Effect, Slider, random_effect
from ..gestures import (
    ACTIONS,
    BUILTIN_POSES,
    MAIN,
    MAX_STEPS,
    Combo,
    Hand,
    OwnPose,
    StepRecorder,
    familiar_pose,
    make_pose,
    new_combo_id,
    own_name,
)
from ..i18n import Text, english, t
from ..library import RANDOM
from ..light import KINDS, LAMP_SLIDERS, LAMPS, LOOK_SLIDERS, PLACES, Lamp, LightLook, move_lamp
from ..models import FACE_DETECTOR, FACE_RECOGNIZER
from ..options import BUILTIN_PRESETS, OPTIONS, SECTIONS, Option, opt, preset_label
from ..sound import read_wav
from .prefs import CHOICES

if TYPE_CHECKING:
    from ..app import App

SCENE = Path(__file__).with_name("scene")        # a drawn person for the effect pictures


def to_hex(color: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % color


def from_hex(text: str) -> tuple[int, int, int]:
    text = text.lstrip("#")[-6:]
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def slider_dict(slider: Slider | Option, label: str) -> dict[str, Any]:
    """label and all captions below are keys: QML translates them, so the language changes at once."""
    return {"key": slider.key, "label": label, "low": slider.low, "high": slider.high, "step": slider.step}


def choices_of(kind: str, values: tuple[str, ...]) -> list[dict[str, str]]:
    return [{"value": value, "label": f"{kind}.{value}"} for value in values]


def pairs(choices: dict[str, str]) -> list[dict[str, str]]:
    return [{"value": value, "label": label} for value, label in choices.items()]


def option_dict(option: Option) -> dict[str, Any]:
    return slider_dict(option, option.label) | {
        "id": option.key.replace(".", "_"), "kind": option.kind, "hint": option.hint,
        "choices": [{"value": value, "label": option.choice_label(value)} for value in option.choices]}


class Editor(QObject):
    def __init__(self, app: App) -> None:
        super().__init__()
        self._app = app
        self._put = app.state.put

    def _say(self, text: Text) -> None:
        self._put(editorNote=str(text), editorNoteAt=time.perf_counter())


# ── Effects ───────────────────────────────────────────────────────────────────


class EffectEditor(Editor):
    def __init__(self, app: App) -> None:
        super().__init__(app)
        self._saved = self._draft = app.library.get("ash")
        self._fresh = False                      # the draft is a random effect that is not based on the saved one
        self._mix: Effect | None = None          # what chance has made, before the person changed it
        self._pictures_wanted: dict[str, Effect] = {}
        self._pictures_made: dict[str, Effect] = {}
        self._drawing = False
        groups = [{"id": group, "title": f"effect_group.{group}",
                   "sliders": [slider_dict(s, f"effect_param.{s.key}") for s in sliders]} for group, sliders in SLIDERS.items()]
        self._put(fxGroups=groups, fxFronts=choices_of("front", FRONTS), fxShapes=choices_of("shape", SHAPES),
                  fxSounds=choices_of("sound", SOUNDS), fxList=[], fxPictures=0, fx={})

    @property
    def unsaved(self) -> bool:
        return self._draft != self._saved

    def _take(self, effect: Effect) -> None:
        self._saved = self._draft = effect
        self._fresh = False

    def start(self) -> None:
        self._take(self._app.library.get(
            "ash" if self._app.profile.default_effect == RANDOM else self._app.profile.default_effect))
        self.refresh()

    def refresh(self) -> None:
        main = self._app.profile.default_effect
        library = self._app.library
        effects = library.all()
        self._put(fxList=[{"id": e.id, "name": library.label(e), "own": e.is_own, "main": e.id == main} for e in effects],
                  fxMain=next((n for n, e in enumerate(effects) if e.id == main), len(effects)))
        self._show()

    def _show(self) -> None:
        effect = self._draft
        values = {s.key: getattr(effect, s.key) for sliders in SLIDERS.values() for s in sliders}
        sounds = {key: getattr(effect, key) for key in ("sound_vanish", "sound_appear")}
        self._put(fx=values | {
            "id": "" if self._fresh else self._saved.id, "fresh": self._fresh, "unsaved": self.unsaved,
            "loose": self.unsaved and not (self._fresh and self._draft == self._mix),
            "name": t("effects.new_effect") if self._fresh else self._app.library.label(effect),
            "own": self._saved.is_own and not self._fresh,
            "main": self._saved.id == self._app.profile.default_effect and not self._fresh,
            "front": effect.front, "shape": effect.shape,
            "glow1": to_hex(effect.glow1), "glow2": to_hex(effect.glow2), **sounds,
            **{f"{key}_file": "" if value in SOUNDS else Path(value).name for key, value in sounds.items()}})
        if self._app.engine is not None:
            self._app.preview.effect = effect

    @Slot()
    def showChosen(self) -> None:
        """The test starts with the effect that is in use now."""
        main = self._app.profile.default_effect
        if not self.unsaved and main not in (RANDOM, self._saved.id):
            self._take(self._app.library.get(main))
        self.play()
        self._show()

    @Slot()
    def opened(self) -> None:
        self.showChosen()
        self._draw_pictures()

    @Slot(str)
    def choose(self, effect_id: str) -> None:
        self._take(self._app.library.get(effect_id))
        self._show()
        self.play()

    @Slot(str, "QVariant")
    def set(self, key: str, value: Any) -> None:
        if key in ("glow1", "glow2"):
            value = from_hex(value)
        elif key not in ("front", "shape", "sound_vanish", "sound_appear"):
            value = float(value)
        self._draft = replace(self._draft, **{key: value})
        self._show()

    @Slot(str, QUrl)
    def setSoundFile(self, key: str, url: QUrl) -> None:
        path = url.toLocalFile()
        try:
            read_wav(Path(path))
        except Exception as error:
            log.warning("Sound %s: %s", path, error)
            self._say(Text("notice.bad_wav"))
            return
        self.set(key, path)

    @Slot(str)
    def listen(self, key: str) -> None:
        if not self._app.sound.enabled:
            self._say(Text("notice.sounds_off"))
            return
        effect = self._draft

        def job() -> None:
            self._app.sound.prepare(effect)
            self._app.sound.play(key == "sound_vanish", effect, in_call=False)

        threading.Thread(target=job, name="listen", daemon=True).start()

    @Slot()
    def surprise(self) -> None:
        """A random mix is a new effect: the chosen one stays as it was."""
        self._draft = self._mix = replace(random_effect(), id="", name="")
        self._fresh = True
        self._show()
        self.play()

    @Slot()
    def revert(self) -> None:
        self._take(self._saved)
        self._show()

    @Slot(result=str)
    def newName(self) -> str:
        if self._fresh:
            return t("effects.random_effect")
        return t("effects.own_name", name=self._app.library.label(self._saved))

    @Slot(str, result=str)
    def save(self, name: str) -> str:
        """An empty name updates the own effect. Returns an explanation if it did not work."""
        update = not name and self._saved.is_own and not self._fresh
        try:
            self._take(self._app.library.save(self._draft if update else replace(self._draft, id="", name=name)))
        except UserError as error:
            return str(error)
        self._app.apply_profile()
        self._app.editors.refresh()
        self._draw_pictures()
        return ""

    @Slot(str)
    def make_main(self, effect_id: str) -> None:
        self._app.profile.default_effect = effect_id
        self._app.apply_profile()
        self.refresh()

    @Slot(int)
    def makeMainAt(self, number: int) -> None:
        """The knob in the main window: the last mark is "A different one each time"."""
        effects = self._app.library.all()
        self.make_main(effects[number].id if 0 <= number < len(effects) else RANDOM)

    @Slot(result=str)
    def removalNote(self) -> str:
        used = self._app.profile.uses_effect(self._saved.id)
        note = t("effects.removal_note", names=", ".join(c.label for c in used)) + " " if used else ""
        return note + t("common.it_cannot_be_undone")

    @Slot()
    def remove(self) -> None:
        try:
            self._app.library.delete(self._saved)
        except UserError as error:
            self._say(error.args[0])
            return
        self._app.profile.forget_effect(self._saved.id, self._app.library)
        self._take(self._app.library.get(self._app.profile.default_effect))
        self._app.apply_profile()
        self._app.editors.refresh()

    @Slot()
    def folder(self) -> None:
        self._app.library.folder.mkdir(parents=True, exist_ok=True)
        os.startfile(self._app.library.folder)

    # ── The test ──

    @Slot()
    def play(self) -> None:
        if self._app.engine is not None:
            self._app.preview.held = None
            self._app.preview.restart()

    @Slot(float)
    def hold(self, part: float) -> None:
        self._app.preview.held = min(max(part, 0.0), 1.0)

    def tick(self) -> None:
        preview, hands = self._app.preview, self._app.gesture.hands
        preview.mode = "effect"
        preview.origin = hands[0].center if hands else None
        self._put(fxShare=round(preview.progress, 3), fxHeld=preview.held is not None, previewProblem=str(preview.problem))

    # ── Pictures ──

    def _draw_pictures(self) -> None:
        """Every picture is a real effect drawn by the same renderer on a ready scene."""
        self._pictures_wanted = {e.id: e for e in self._app.library.all()}
        if self._drawing or all(self._pictures_made.get(key) == e for key, e in self._pictures_wanted.items()):
            return
        self._drawing = True

        def job() -> None:
            try:
                self._draw_all()
            except Exception:
                log.exception("Effect pictures not drawn")
            finally:
                self._drawing = False

        threading.Thread(target=job, name="pictures", daemon=True).start()

    def _draw_all(self) -> None:
        from ..common import HEIGHT, WIDTH
        from ..renderer import EffectRenderer
        from ..video import Background, Matte

        def read(name: str) -> np.ndarray:
            data = np.fromfile(SCENE / name, np.uint8)       # imread cannot open paths with non-Latin letters
            return np.ascontiguousarray(cv2.resize(cv2.imdecode(data, cv2.IMREAD_COLOR), (WIDTH, HEIGHT)))

        body = cv2.resize(read("mask.png")[..., 0], (MASK_W, MASK_H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        near = cv2.GaussianBlur(cv2.dilate(body, np.ones((9, 9), np.uint8)), (0, 0), 2)
        matte = Matte(Frame(read("person.jpg"), 0.0), body, near, np.ones(3, np.float32))
        renderer = EffectRenderer()
        renderer.set_background(Background(read("room.jpg")))
        try:
            while fresh := next(((key, e) for key, e in list(self._pictures_wanted.items())
                                 if self._pictures_made.get(key) != e), None):
                key, effect = fresh
                renderer.begin(matte, (0.33, 0.70), effect)
                for step in range(1, 15):
                    image = renderer.render(matte, effect.seconds * 0.36 * step / 14, vanishing=True)
                self._app.shell.pictures.images[f"fx/{key}"] = cv2.resize(image, (400, 225), interpolation=cv2.INTER_AREA)
                self._pictures_made[key] = effect
                self._app.post(lambda: self._put(fxPictures=self._app.state.get("fxPictures", 0) + 1))
        finally:
            renderer.release()


# ── Light ─────────────────────────────────────────────────────────────────────


class LightEditor(Editor):
    def __init__(self, app: App) -> None:
        super().__init__(app)
        self._saved = self._draft = app.rig.look
        self._fresh = False                      # the draft is a random light that is not based on the saved one
        self._mix: LightLook | None = None
        self._put(lookList=[], look={}, lookRoom=[slider_dict(s, f"light_param.{s.key}") for s in LOOK_SLIDERS],
                  lookLamp=[slider_dict(s, f"lamp_param.{s.key}") for s in LAMP_SLIDERS],
                  lookPlaces=choices_of("lamp_place", PLACES), lookKinds=choices_of("lamp_kind", KINDS))

    @property
    def unsaved(self) -> bool:
        return self._draft != self._saved

    def start(self) -> None:
        self._saved, self._draft, self._fresh = self._app.rig.look, self._app.rig.look, False
        self.refresh()

    def refresh(self) -> None:
        lights = self._app.lights
        self._put(lookList=[{"id": look.id, "name": lights.label(look), "own": look.is_own} for look in lights.all()])
        self._show()

    def _show(self) -> None:
        look = self._draft
        self._put(look={s.key: getattr(look, s.key) for s in LOOK_SLIDERS} | {
            "id": "" if self._fresh else self._saved.id, "fresh": self._fresh, "unsaved": self.unsaved,
            "loose": self.unsaved and not (self._fresh and look == self._mix),
            "name": t("light_page.new_light") if self._fresh else self._app.lights.label(look),
            "own": self._saved.is_own and not self._fresh,
            "ambient_color": to_hex(look.ambient_color),
            "lamps": [{s.key: getattr(lamp, s.key) for s in LAMP_SLIDERS} | {
                "on": lamp.on, "place": lamp.place, "kind": lamp.kind, "color": to_hex(lamp.color)} for lamp in look.lamps]})

    def _use(self, look: LightLook) -> None:
        self._draft = look
        self._app.rig.look = self._app.preview.rig.look = look
        self._show()

    @Slot(str)
    def choose(self, look_id: str) -> None:
        self._saved, self._fresh = self._app.lights.get(look_id), False
        opt.set_extra("light.look", self._saved.id)
        self._use(self._saved)

    @Slot(str, "QVariant")
    def set(self, key: str, value: Any) -> None:
        self._use(replace(self._draft, **{key: from_hex(value) if key == "ambient_color" else float(value)}))

    @Slot(int, str, "QVariant")
    def setLamp(self, number: int, key: str, value: Any) -> None:
        if key == "color":
            value = from_hex(value)
        elif key not in ("on", "place", "kind"):
            value = float(value)
        self._use(replace(self._draft, lamps=tuple(
            replace(lamp, **{key: value}) if n == number else lamp for n, lamp in enumerate(self._draft.lamps))))

    @Slot(int, float, float)
    def drag(self, number: int, x: float, y: float) -> None:
        """The lamp is dragged with the mouse over the mirrored picture."""
        look = move_lamp(self._draft, number, 1.0 - x, y)
        self._use(replace(look, lamps=tuple(
            replace(lamp, place="fixed", on=True) if n == number else lamp for n, lamp in enumerate(look.lamps))))

    @Slot()
    def pin(self) -> None:
        self._app.rig.pin()
        self._app.preview.rig.pinned = self._app.rig.pinned

    @Slot()
    def surprise(self) -> None:
        def amount(slider: Slider, low: float, high: float) -> float:
            return round(slider.low + (slider.high - slider.low) * random.uniform(low, high), 3)

        lamps = []
        for number in range(LAMPS):
            values = {s.key: amount(s, 0.15, 0.7) for s in LAMP_SLIDERS}
            values |= {"flicker": random.choice([0.0, 0.0, 0.4]), "rainbow": random.choice([0.0, 0.0, 0.0, 20.0]),
                       "orbit": random.choice([0.0, 0.0, 0.15]), "strobe": 0.0, "size": random.uniform(0.02, 0.09),
                       "x": random.uniform(0.0, 1.0), "y": random.uniform(0.0, 0.8), "z": random.uniform(0.3, 1.3)}
            lamps.append(Lamp(on=number == 0 or random.random() < 0.6, place="hand" if number == 0 else "fixed",
                              kind=random.choice(KINDS),
                              color=tuple(random.choice([40, 120, 200, 255]) for _ in range(3)), **values))
        look = {s.key: amount(s, 0.1, 0.7) for s in LOOK_SLIDERS}
        self._fresh, self._mix = True, LightLook("", "", **look, lamps=tuple(lamps))
        self._use(self._mix)

    @Slot()
    def revert(self) -> None:
        self._fresh = False
        self._use(self._saved)

    @Slot(result=str)
    def newName(self) -> str:
        if self._fresh:
            return t("light_page.random_light")
        return t("light_page.own_name", name=self._app.lights.label(self._saved))

    @Slot(str, result=str)
    def save(self, name: str) -> str:
        update = not name and self._saved.is_own and not self._fresh
        try:
            self._saved = self._app.lights.save(self._draft if update else replace(self._draft, id="", name=name))
            self._fresh = False
        except UserError as error:
            return str(error)
        opt.set_extra("light.look", self._saved.id)
        self._use(self._saved)
        self.refresh()
        return ""

    @Slot()
    def remove(self) -> None:
        try:
            self._app.lights.delete(self._saved)
        except UserError as error:
            self._say(error.args[0])
            return
        self.choose(self._app.lights.all()[0].id)
        self.refresh()

    @Slot()
    def folder(self) -> None:
        self._app.lights.folder.mkdir(parents=True, exist_ok=True)
        os.startfile(self._app.lights.folder)

    def tick(self) -> None:
        app = self._app
        if app.rig.look.id != self._saved.id and not self.unsaved:       # changed by a gesture or from the tray
            self._saved = app.lights.get(app.rig.look.id)
            self._use(self._saved)
        app.preview.mode = "light"
        self._put(previewProblem=str(app.preview.problem), lookInHand=app.preview.rig.in_hand, depth=app.depth.status)


# ── Gestures ──────────────────────────────────────────────────────────────────


class GestureEditor(Editor):
    """Combinations and own gestures. Only the coordinates of the joints are recorded, no pictures."""

    COUNTDOWN, RECORD, ENOUGH = 3.0, 3.5, 12

    def __init__(self, app: App) -> None:
        super().__init__(app)
        self._recorder: StepRecorder | None = None
        self._seen = 0
        self._fired: tuple[str, float] = ("", 0.0)
        self._pose_name = ""
        self._pose_starts: float | None = None
        self._pose_hands: list[Hand] = []
        self._crowded = 0
        self._pose_ready: OwnPose | None = None
        self._put(combos=[], poses=[], poseChoices=[], outcomeChoices=[], fired="", recording=False, recordedSteps=[],
                  recordedText="",
                  pose={"phase": "idle", "count": 0, "left": 0, "note": ""}, maxSteps=MAX_STEPS)

    def refresh(self) -> None:
        profile = self._app.profile
        names = self._names()
        outcomes = self._outcomes()
        self._put(
            combos=[{"id": c.id, "name": c.label, "steps": self._describe(c, names), "enabled": c.enabled,
                     "outcome": outcomes.get(c.effect, outcomes[MAIN]), "effect": c.effect} for c in profile.combos],
            poses=[{"id": p.id, "name": p.name, "used": [c.label for c in profile.uses_pose(p.id)]} for p in profile.poses],
            poseChoices=pairs(names), outcomeChoices=pairs(outcomes))

    def _names(self) -> dict[str, str]:
        return {key: t(f"pose.{key}") for key in BUILTIN_POSES} | {p.id: p.name for p in self._app.profile.poses}

    def _outcomes(self) -> dict[str, str]:
        library = self._app.library
        ways = {MAIN: t("gestures.the_chosen_effect"), **{e.id: library.label(e) for e in library.all()},
                RANDOM: t("gestures.a_random_effect")}
        return {key: t("gestures.vanish_with", name=name) for key, name in ways.items()} | {
            action: t(f"action.{action.removeprefix('do/')}") for action in ACTIONS}

    @staticmethod
    def _describe(combo: Combo, names: dict[str, str]) -> str:
        return "  →  ".join(" + ".join(names.get(pose, t("gestures.deleted")) for pose in step) for step in combo.steps)

    def describe(self, combo: Combo) -> str:
        return self._describe(combo, self._names())

    def see(self) -> str:
        """What the app sees right now."""
        names, parts = self._names(), []
        for hand in self._app.gesture.hands:
            if hand.pose:
                parts.append(f"{names.get(hand.pose, '?')} ({hand.score:.2f})")
            elif hand.guess in BUILTIN_POSES and hand.guess_score > 0.2:
                parts.append(t("gestures.looks_like", name=names[hand.guess]) + f" ({hand.guess_score:.2f})")
            else:
                parts.append(t("gestures.unknown"))
        return " + ".join(parts) if parts else t("gestures.no_hands")

    def fired(self, combo: Combo) -> None:
        """Called by the recognition thread: a gesture is recognised, but only for the test."""
        self._fired = f"{combo.label}: {self._outcomes().get(combo.effect, '')}", time.perf_counter()

    # ── Combinations ──

    def _find(self, combo_id: str) -> Combo | None:
        return next((c for c in self._app.profile.combos if c.id == combo_id), None)

    def _keep(self, combos: list[Combo]) -> None:
        self._app.profile.combos = combos
        self._app.apply_profile()
        self.refresh()

    @Slot(str, bool)
    def enable(self, combo_id: str, on: bool) -> None:
        self._keep([replace(c, enabled=on) if c.id == combo_id else c for c in self._app.profile.combos])

    @Slot(str)
    def removeCombo(self, combo_id: str) -> None:
        self._keep([c for c in self._app.profile.combos if c.id != combo_id])

    @Slot(str, result="QVariantMap")
    def combo(self, combo_id: str) -> dict[str, Any]:
        """Data for the combination sheet; an empty id means a new one."""
        found = self._find(combo_id) or Combo("", "", (), MAIN)
        return {"id": found.id, "name": found.label if combo_id else "",
                "steps": [list(step) for step in found.steps], "effect": found.effect, "hold": found.hold}

    @Slot(str, str, "QVariantList", str, float, result=str)
    def saveCombo(self, combo_id: str, name: str, steps: list, effect: str, hold: float) -> str:
        self.record(False)
        rows = tuple(row for row in (tuple(sorted(str(pose) for pose in step if pose)) for step in steps) if row)
        old = self._find(combo_id)
        twin = next((c for c in self._app.profile.combos if c.steps == rows and c.id != combo_id), None)
        if not rows:
            return t("gestures.pick_one")
        if twin:
            return t("gestures.same_gestures", name=twin.label)
        fresh = Combo(combo_id or new_combo_id(), name.strip(), rows, effect, round(hold, 2), old.enabled if old else True)
        fresh = replace(fresh, name=own_name(fresh.id, fresh.name or self._describe(fresh, self._names())[:60]))
        combos = self._app.profile.combos
        self._keep([fresh if c.id == combo_id else c for c in combos] if old else [fresh, *combos])      # in sight at once
        return ""

    @Slot(bool)
    def record(self, on: bool) -> None:
        self._recorder = StepRecorder() if on else None
        self._put(recording=on)
        if on:
            self._put(recordedSteps=[], recordedText="")

    # ── Own gestures ──

    @Slot(str, result=str)
    def startPose(self, name: str) -> str:
        name = name.strip()
        if not name:
            return t("gestures.name_first")
        if any(name.lower() == pose.name.lower() for pose in self._app.profile.poses):
            return t("gestures.exists", name=name)
        self._pose_name, self._pose_hands, self._crowded, self._pose_ready = name, [], 0, None
        self._pose_starts = time.perf_counter() + self.COUNTDOWN
        return ""

    @Slot()
    def cancelPose(self) -> None:
        self._pose_starts = self._pose_ready = None
        self._put(pose={"phase": "idle", "count": 0, "left": 0, "note": ""})

    @Slot()
    def keepPose(self) -> None:
        ready = self._pose_ready
        self.cancelPose()
        if ready is not None:
            self._app.profile.poses = [*self._app.profile.poses, ready]
            self._app.apply_profile()
            self.refresh()
            self._put(pose={"phase": "saved", "count": 0, "left": 0, "note": "", "id": ready.id})

    @Slot(str)
    def removePose(self, pose_id: str) -> None:
        used = self._app.profile.uses_pose(pose_id)
        self._app.profile.poses = [p for p in self._app.profile.poses if p.id != pose_id]
        self._keep([c for c in self._app.profile.combos if c not in used])

    def _record_pose(self, now: float) -> None:
        gesture = self._app.gesture
        note = t("gestures.leave_one_hand") if len(gesture.hands) > 1 else ""        # while it can still be fixed
        if now < self._pose_starts:
            self._put(pose={"phase": "count", "count": 0, "left": int(self._pose_starts - now) + 1, "note": note})
        elif now < self._pose_starts + self.RECORD:
            if gesture.seen != self._seen and gesture.hands:
                if len(gesture.hands) == 1:
                    self._pose_hands.append(gesture.hands[0])
                else:
                    self._crowded += 1
            self._put(pose={"phase": "record", "count": len(self._pose_hands), "left": 0, "note": note})
        else:
            self._pose_starts = None
            self._finish_pose()

    def _finish_pose(self) -> None:
        note, phase = "", "failed"
        if self._crowded > len(self._pose_hands):
            note = t("gestures.two_hands")
        elif len(self._pose_hands) < self.ENOUGH:
            note = t("gestures.hand_unclear")
        else:
            known = familiar_pose(self._pose_hands, self._app.profile.poses)
            self._pose_ready = make_pose(self._pose_name, self._pose_hands)
            log.info("Gesture recorded: %d samples, tolerance %.2f", len(self._pose_ready.samples), self._pose_ready.tolerance)
            if known is None:
                self.keepPose()
                return
            phase = "known"
            note = t("gestures.already_known", name=self._names()[known])
        self._put(pose={"phase": phase, "count": 0, "left": 0, "note": note})

    def tick(self) -> None:
        gesture, now = self._app.gesture, time.perf_counter()
        if self._recorder is not None and gesture.seen != self._seen:
            if self._recorder.update([h.pose for h in gesture.hands if h.pose], now):
                names = self._names()
                self._put(recordedText=" + ".join(names.get(pose, "?") for pose in self._recorder.steps[-1]),
                          recordedSteps=[list(step) for step in self._recorder.steps])
                if len(self._recorder.steps) == MAX_STEPS:
                    self.record(False)
        if self._pose_starts is not None:
            self._record_pose(now)
        self._seen = gesture.seen
        text, at = self._fired
        self._put(handText=self.see(), fired=text if now - at < 1.8 else "")


# ── Household ─────────────────────────────────────────────────────────────────


class GuardEditor(Editor):
    ENROLL = 5.0

    def __init__(self, app: App) -> None:
        super().__init__(app)
        self._enrolling: tuple[str, float] | None = None
        self._put(people=[], zones=opt.extra("zones", []), guardText="", enrolling="", enrolled=0)

    def refresh(self) -> None:
        self._put(people=list(self._app.faces.known.people) if self._app.engine is not None else [])

    @Slot(float, float, float, float)
    def addZone(self, x0: float, y0: float, x1: float, y1: float) -> None:
        """A zone is drawn over the mirrored picture and stored in the coordinates of the camera."""
        x0, x1 = 1.0 - x0, 1.0 - x1
        zone = [round(min(max(v, 0.0), 1.0), 4) for v in (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))]
        if zone[2] - zone[0] > 0.02 and zone[3] - zone[1] > 0.02:
            opt.set_extra("zones", [*opt.extra("zones", []), zone])

    @Slot(int)
    def removeZone(self, number: int) -> None:
        opt.set_extra("zones", [zone for n, zone in enumerate(opt.extra("zones", [])) if n != number])

    @Slot(str)
    def enroll(self, name: str) -> None:
        name = name.strip()[:40]
        if not name:
            return

        def begin() -> None:
            self._app.faces.begin_enroll()
            self._enrolling = name, time.perf_counter() + self.ENROLL

        self._app.provide([FACE_DETECTOR, FACE_RECOGNIZER], begin)

    @Slot(str)
    def forget(self, name: str) -> None:
        known = self._app.faces.known
        known.people = {n: samples for n, samples in known.people.items() if n != name}
        known.save()
        self.refresh()

    def tick(self) -> None:
        app = self._app
        if self._enrolling:
            name, until = self._enrolling
            self._put(enrolling=name, enrolled=app.faces.enrolled)
            if time.perf_counter() > until:
                self._enrolling = None
                self._put(enrolling="")
                try:
                    app.faces.finish_enroll(name)
                    self.refresh()
                except UserError as error:
                    self._say(error.args[0])
        matte = app.matting.mattes.get()
        if not opt["guard.on"]:
            text = t("guard.mode_off")
        elif not app.engine.has_background:
            text = t("guard.room_needed")
        else:
            here = matte is None or matte.present
            other = matte is not None and matte.visitors > 0.004
            text = t(f"guard.{'you' if here else 'away'}_{'and_others' if other else 'alone'}")
        self._put(guardText=text, depth=app.depth.status, faces=len(app.faces.faces))


# ── Band ──────────────────────────────────────────────────────────────────────


class LoopEditor(Editor):
    def __init__(self, app: App) -> None:
        super().__init__(app)
        self._put(bandStatus="", bandPlace=0.0, bandLevel=0.0, bandRecording=False, bandCounting=False, bandButton="record",
                  layers=[], microphones=[])

    @Slot()
    def opened(self) -> None:
        def job() -> None:
            try:
                names = microphones()
            except Exception:
                names = []
            self._app.post(lambda: self._put(microphones=names))

        threading.Thread(target=job, name="microphones", daemon=True).start()

    @Slot(int, bool)
    def mute(self, number: int, muted: bool) -> None:
        for layer in self._app.loops.layers:
            if layer.number == number:
                layer.muted = muted

    @Slot(int)
    def remove(self, number: int) -> None:
        self._app.loops.remove(number)

    @Slot()
    def clear(self) -> None:
        """The page has already asked."""
        self._app.loops.clear()

    def tick(self) -> None:
        loops = self._app.loops
        self._put(bandStatus=loops.status(), bandPlace=round(loops.position(), 3), bandRecording=loops.recording,
                  bandCounting=loops.counting_in,
                  bandButton="finish" if loops.finishing else "cancel" if loops.recording or loops.counting_in else "record",
                  bandLevel=round(min(float(self._app.hub.level), 1.0), 2),
                  layers=[{"number": n.number, "muted": n.muted, "backwards": n.backwards} for n in loops.layers])


# ── Settings ──────────────────────────────────────────────────────────────────


# The lines of the page "Language and look" and their labels. search.<line> holds other words people may type.
LOOK_LINES = {"language": "look_page.language", "theme": "look_page.theme", "indicator": "look_page.floating_indicator",
              "close": "look_page.close_button", "autostart": "look_page.start_with_windows",
              "motion": "look_page.interface_animation", "files": "look_page.log_and_app_files"}


class Settings(Editor):
    def __init__(self, app: App) -> None:
        super().__init__(app)
        self._put(presets=[])

    def refresh(self) -> None:
        now = self.active_preset()
        self._put(presets=[{"name": name, "label": preset_label(name), "note": "" if own else f"preset_note.{name}",
                            "own": own, "on": name == now} for name, own in opt.presets().items()])

    def active_preset(self) -> str:
        """The preset that matches what is on now; "" when something has been changed since."""
        copies = bool(self._app.loops.layers)    # with them "Everything off" would not be true
        return next((name for name in opt.presets() if opt.matches(name) and not (name == "clean" and copies)), "")

    @Slot(str, result="QVariantList")
    def findLook(self, text: str) -> list[str]:
        """The lines of "Language and look" are not options of the schema, but people look for them too."""
        parts = text.lower().split()

        def everything(line: str) -> str:
            keys = ["common.look_and_startup", LOOK_LINES[line], f"search.{line}",
                    *(f"pref.{line}.{value}" for value in CHOICES.get(line, ()))]
            return " ".join(text for key in keys for text in t.every(key)).lower()

        return [line for line in LOOK_LINES if parts and all(part in everything(line) for part in parts)]

    @Slot(str, result="QVariantList")
    def section(self, key: str) -> list[dict[str, Any]]:
        """Pages with a layout of their own are not in the schema: a page that is just closing may ask for one."""
        return [{"id": group, "title": f"group.{key}.{group}", "options": [option_dict(option) for option in options]}
                for group, options in SECTIONS.get(key, {}).items()]

    @Slot(str, "QVariant")
    def set(self, key: str, value: Any) -> None:
        if key not in OPTIONS:
            return
        try:
            opt.set(key, value)
        except ValueError as error:
            log.warning("Option: %s", english(error))
        self._app.state.put_option(key)

    @Slot(str)
    def reset(self, section: str) -> None:
        opt.reset(section)

    @Slot(str, result="QVariantList")
    def find(self, text: str) -> list[dict[str, Any]]:
        """Searches in names, hints, choices, groups and sections in both languages."""
        parts, groups = text.lower().split(), []
        for key, sections in SECTIONS.items():
            for group, options in sections.items():
                title = "settings.video_after_restart" if group == "video" else f"group.{key}.{group}"
                found = []
                for option in options:
                    shown = [f"section.{key}", title, option.label, option.hint, *map(option.choice_label, option.choices)]
                    everything = " ".join(text for item in shown for text in t.every(item)).lower()
                    if all(part in everything for part in parts):
                        found.append(option_dict(option))
                if found:
                    groups.append({"title": title, "section": key, "of": f"section.{key}", "options": found})
        return groups[:24]

    @Slot(str, result=str)
    def savePreset(self, name: str) -> str:
        try:
            opt.save_preset(name)
        except UserError as error:
            return str(error)
        self.refresh()
        return ""

    @Slot(str)
    def deletePreset(self, name: str) -> None:
        if name not in BUILTIN_PRESETS:
            opt.delete_preset(name)
            self.refresh()


class Editors:
    """All editors together. Only the one whose page is visible works."""

    def __init__(self, app: App) -> None:
        self._app = app
        app.state.put(editorNote="", editorNoteAt=0.0, depth="", faces=0, previewProblem="", fxShare=0.0, fxHeld=False,
                      lookInHand=False)
        self.effects = EffectEditor(app)
        self.light = LightEditor(app)
        self.gestures = GestureEditor(app)
        self.guard = GuardEditor(app)
        self.loops = LoopEditor(app)
        self.settings = Settings(app)
        self._sets_stale = True                  # whether to check again which preset is on

    def start(self) -> None:
        self.effects.start()
        self.light.start()
        self.refresh()

    def refresh(self) -> None:
        """The language or a library has changed: refresh all lists."""
        if self._app.engine is None:
            return
        for editor in (self.effects, self.light, self.gestures, self.guard, self.settings):
            editor.refresh()

    def option_changed(self, key: str) -> None:
        if key == "light.look" and self._app.engine is not None:
            self.light.refresh()
        self._sets_stale = True

    def tick(self) -> None:
        app, state = self._app, self._app.state
        if state.get("editorNote") and time.perf_counter() - state.get("editorNoteAt", 0.0) > 7.0:
            state.put(editorNote="")
        route = state.get("route") if app.shell.window_visible and state.get("page") == "main" else ""
        # While the person sets up gestures, effects or light, their movements are only tested and do nothing.
        testing = route in ("effects", "settings:gesture", "settings:light")
        app.gesture.on_test = self.gestures.fired if testing else None
        if route in ("effects", "settings:light", "settings:mask"):
            app.preview.active.set()
        else:
            app.preview.active.clear()
        if route in ("effects", "settings:mask"):
            self.effects.tick()
        elif route == "settings:light":
            self.light.tick()
        if route == "settings:gesture":
            self.gestures.tick()
        elif route == "settings:guard":
            self.guard.tick()
        elif route in ("settings:loop", "settings:echo"):
            self.loops.tick()
        elif route == "settings:sets" and self._sets_stale:
            self._sets_stale = False
            self.settings.refresh()

