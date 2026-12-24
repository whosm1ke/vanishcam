"""Gestures: hand poses (built-in and recorded), combinations of them and the thread that recognises them."""

from __future__ import annotations

import json
import math
import threading
import time
import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision
from mediapipe.tasks.python.components.processors import ClassifierOptions

from . import simulation
from .base import keep_aside, log, write_json
from .common import Latest
from .effects import EffectLibrary
from .i18n import Text, t, why
from .models import GESTURE_MODEL
from .options import opt
from .settings import GESTURE_HOLD_SECONDS

# The names the MediaPipe model gives. Their names for people are the texts pose.<name>.
BUILTIN_POSES = ("Victory", "Open_Palm", "Closed_Fist", "Pointing_Up", "Thumb_Up", "Thumb_Down", "ILoveYou")
OWN_POSE_PREFIX = "pose/"
MAX_STEPS = 4
_FINGER_JOINTS = np.array([[2, 3, 4], [6, 7, 8], [10, 11, 12], [14, 15, 16], [18, 19, 20]])

Step = tuple[str, ...]           # one pose, or two shown with both hands at once


# ── Poses ─────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class OwnPose:
    """A recorded gesture. Keeps only the shape of the hand: the coordinates of 21 points, no pictures."""

    id: str
    name: str
    samples: np.ndarray          # N x 21 x 3 in the coordinates of the palm
    angle: float                 # tilt of the hand in the frame, degrees
    tolerance: float             # the biggest difference still counted as this pose


@dataclass(frozen=True)
class Hand:
    """One hand in the frame."""

    pose: str | None             # the pose id, or None when not recognised
    score: float                 # confidence from 0 to 1
    guess: str | None            # the closest built-in pose, even when the confidence is too low
    guess_score: float
    points: np.ndarray           # 21 x 2, shares of the frame
    shape: np.ndarray            # 21 x 3 in the coordinates of the palm
    angle: float

    @property
    def center(self) -> tuple[float, float]:
        x, y = self.points[9]
        return float(min(max(x, 0.0), 1.0)), float(min(max(y, 0.0), 1.0))


def hand_shape(world: np.ndarray, is_left: bool) -> np.ndarray:
    """The hand shape without position, size, rotation and side (left or right)."""
    points = world - world[0]
    if is_left:
        points = points * np.array([-1.0, 1.0, 1.0])
    up = points[9] / max(np.linalg.norm(points[9]), 1e-6)          # from the wrist to the middle finger
    side = points[5] - points[17]                                  # from the little finger to the index finger
    side = side - up * float(side @ up)
    side = side / max(np.linalg.norm(side), 1e-6)
    frame = np.stack([side, up, np.cross(side, up)])
    return points @ frame.T / max(np.linalg.norm(points[9]), 1e-6)


def shape_distance(shape: np.ndarray, samples: np.ndarray) -> float:
    """Difference from the closest sample: the shift of the most different finger, in palm sizes.

    The worst finger and not the average: "three fingers" and V differ by one finger only.
    """
    offsets = np.linalg.norm(samples - shape, axis=2)[:, _FINGER_JOINTS].mean(axis=2)
    return float(offsets.max(axis=1).min())


def angle_between(first: float, second: float) -> float:
    return abs((first - second + 180.0) % 360.0 - 180.0)


def make_pose(name: str, hands: list[Hand], pose_id: str = "") -> OwnPose:
    """Builds a pose from the recorded frames. The tolerance depends on how steady the hand was."""
    samples = np.array([hand.shape for hand in hands], np.float32)
    nearest = np.array([shape_distance(s, np.delete(samples, i, axis=0)) for i, s in enumerate(samples)])
    steady = nearest <= 0.3                      # drop the frames where the hand was detected wrongly
    if steady.sum() >= 5:
        samples, nearest, hands = samples[steady], nearest[steady], [h for h, ok in zip(hands, steady, strict=False) if ok]
    directions = np.radians([hand.angle for hand in hands])
    angle = math.degrees(math.atan2(np.sin(directions).mean(), np.cos(directions).mean()))
    tolerance = float(np.clip(2.5 * np.percentile(nearest, 90), 0.24, 0.32))
    return OwnPose(pose_id or OWN_POSE_PREFIX + uuid.uuid4().hex[:8], name, samples, angle, tolerance)


def familiar_pose(hands: list[Hand], poses: list[OwnPose]) -> str | None:
    """Whether the app already knows the recorded gesture. Returns the id of the similar pose."""
    for own in poses:
        close = [shape_distance(hand.shape, own.samples) < own.tolerance
                 and angle_between(hand.angle, own.angle) < opt["gesture.max_angle"] for hand in hands]
        if np.mean(close) > 0.6:
            return own.id
    label, count = Counter(hand.guess for hand in hands if hand.guess_score >= opt["gesture.min_score"]).most_common(1)[0] \
        if any(hand.guess_score >= opt["gesture.min_score"] for hand in hands) else (None, 0)
    return label if label in BUILTIN_POSES and count > 0.6 * len(hands) else None


# ── Combinations ──────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Combo:
    """A sequence of steps that starts an effect. One step is an ordinary gesture."""

    id: str
    name: str
    steps: tuple[Step, ...]
    effect: str
    hold: float = GESTURE_HOLD_SECONDS
    enabled: bool = True

    @property
    def label(self) -> str:
        return self.name or t(f"combo.{self.id}")


def own_name(combo_id: str, name: str) -> str:
    """The default name is stored empty: then it always follows the language of the app."""
    return "" if name in t.every(f"combo.{combo_id}") else name


# Besides an effect, a combination can run an action. Its id is stored where the effect id would be.
ACTIONS = ("do/light", "do/pin", "do/next_light", "do/guard", "do/record", "do/undo", "do/clear", "do/pause", "do/echo",
           "do/background")


# Vanish the way that is chosen in the main window, whatever it is at the moment.
MAIN = "main"


def new_combo_id() -> str:
    return uuid.uuid4().hex[:8]


# People show most of these in an ordinary talk, so a newcomer starts with one gesture and turns on the rest when needed.
DEFAULT_COMBOS = (
    Combo("v", "", (("Victory",),), MAIN),
    Combo("ily", "", (("ILoveYou",),), "vortex", enabled=False),
    Combo("two-v", "", (("Victory", "Victory"),), "beam", enabled=False),
    Combo("snap", "", (("Closed_Fist",), ("Open_Palm",)), "fire", enabled=False),
    Combo("light", "", (("Pointing_Up",),), "do/light", 0.7, enabled=False),
    Combo("pin", "", (("Thumb_Up",),), "do/pin", enabled=False),
    Combo("record", "", (("Closed_Fist", "Closed_Fist"),), "do/record", 0.6, enabled=False),
)


class _Presence:
    """How long a step has been visible without a break."""

    def __init__(self) -> None:
        self.since = math.inf
        self.last = -math.inf


@dataclass
class _Progress:
    index: int = 0
    done_at: float = -math.inf   # when the previous step was finished


class ComboMachine:
    """Watches all combinations at once and tells which one has fired.

    The rules that make it predictable:
    - losing the hand for a moment does not reset the hold;
    - after firing, the gesture must be removed, otherwise a long hold would bring the person right back;
    - two hands win over one, a longer sequence wins over a shorter one;
    - if a combination is the beginning of another one, it waits a little for the continuation.
    """

    def __init__(self, combos: list[Combo] | tuple[Combo, ...]) -> None:
        self.combos = [combo for combo in combos if combo.enabled and combo.steps]
        self._presence = {step: _Presence() for combo in self.combos for step in combo.steps}
        self._progress = {combo.id: _Progress() for combo in self.combos}
        self._fired_at = -math.inf
        self._blocked: Step | None = None
        self._waiting: tuple[Combo, float] | None = None

    def reset(self) -> None:
        self._presence = {step: _Presence() for step in self._presence}
        self._progress = {combo_id: _Progress() for combo_id in self._progress}
        self._blocked = self._waiting = None

    @property
    def busy(self) -> bool:
        """Whether something that may fire any moment is visible now."""
        return self._blocked is None and any(p.since < math.inf for p in self._presence.values())

    def update(self, shown: list[str], now: float) -> Combo | None:
        """shown: the poses the hands show now. Returns the combination that has just fired."""
        self._watch(shown, now)
        if self._blocked is not None:
            if self._presence[self._blocked].since < math.inf:
                return None
            self._blocked = None
        if now - self._fired_at < opt["gesture.cooldown"]:
            return None

        finished = [combo for combo in self.combos if self._advance(combo, now)]
        if finished:
            best = max(finished, key=lambda combo: (len(combo.steps), sum(map(len, combo.steps))))
            if any(self._starts_with(other, best) for other in self.combos):
                self._waiting = (best, now + opt["gesture.gap"])
            else:
                return self._fire(best, now)
        if self._waiting is not None:
            combo, deadline = self._waiting
            going_on = any(self._starts_with(other, combo) and self._progress[other.id].index >= len(combo.steps)
                           for other in self.combos)
            if now >= deadline or not going_on:
                return self._fire(combo, now)
        return None

    def _watch(self, shown: list[str], now: float) -> None:
        counts = Counter(shown)
        visible = [step for step in self._presence if not Counter(step) - counts]
        # Two hands with V are not "V with one hand": the more precise step takes over the simpler one.
        visible = [step for step in visible
                   if not any(len(other) > len(step) and not Counter(step) - Counter(other) for other in visible)]
        for step, presence in self._presence.items():
            if step in visible:
                presence.since = min(presence.since, now)
                presence.last = now
            elif now - presence.last > opt["gesture.grace"]:
                presence.since = math.inf

    def _advance(self, combo: Combo, now: float) -> bool:
        """Moves the combination one step on if the step was held. True when it was the last one."""
        progress = self._progress[combo.id]
        if progress.index:
            previous = self._presence[combo.steps[progress.index - 1]]
            current = self._presence[combo.steps[progress.index]]
            if now - max(progress.done_at, previous.last, current.last) > opt["gesture.gap"]:
                progress.index = 0               # too slow: start over
        step = combo.steps[progress.index]
        presence = self._presence[step]
        if presence.last != now or presence.since == math.inf:
            return False
        repeated = progress.index and combo.steps[progress.index - 1] == step
        if (repeated or not progress.index) and presence.since <= progress.done_at:
            return False                         # the same gesture must be shown again
        if now - max(presence.since, progress.done_at) < combo.hold - 0.02:   # allowance for the interval between checks
            return False
        if progress.index + 1 == len(combo.steps) and self._longer_needs(combo, step):
            return False
        progress.done_at = now
        progress.index = (progress.index + 1) % len(combo.steps)
        return progress.index == 0

    def _longer_needs(self, combo: Combo, step: Step) -> bool:
        """Whether a longer sequence that has already been started is waiting for this very gesture."""
        return any(len(other.steps) > len(combo.steps) and self._progress[other.id].index
                   and other.steps[self._progress[other.id].index] == step
                   for other in self.combos if other.id != combo.id)

    @staticmethod
    def _starts_with(longer: Combo, shorter: Combo) -> bool:
        return len(longer.steps) > len(shorter.steps) and longer.steps[:len(shorter.steps)] == shorter.steps

    def _fire(self, combo: Combo, now: float) -> Combo:
        self._progress = {combo_id: _Progress(done_at=now) for combo_id in self._progress}
        self._waiting = None
        self._fired_at = now
        self._blocked = combo.steps[-1]
        return combo


class StepRecorder:
    """Builds a combination by watching: every gesture that is held becomes a step."""

    HOLD, GAP = 0.4, 0.3

    def __init__(self) -> None:
        self.steps: list[Step] = []
        self._current: Step = ()
        self._since = 0.0
        self._taken = False      # the current gesture is already recorded
        self._empty_since: float | None = None

    def update(self, shown: list[str], now: float) -> bool:
        """Returns True when a new step was added."""
        step = tuple(sorted(shown)[:2])
        if not step:
            self._empty_since = now if self._empty_since is None else self._empty_since
            if now - self._empty_since >= self.GAP:
                self._current, self._taken = (), False
            return False
        self._empty_since = None
        if step != self._current:
            self._current, self._since, self._taken = step, now, False
        if self._taken or now - self._since < self.HOLD or len(self.steps) >= MAX_STEPS:
            return False
        self._taken = True
        self.steps.append(step)
        return True


# ── Profile: the saved gestures and the main effect ───────────────────────────


@dataclass
class Profile:
    path: Path
    combos: list[Combo] = field(default_factory=lambda: list(DEFAULT_COMBOS))
    poses: list[OwnPose] = field(default_factory=list)
    default_effect: str = "ash"

    def load(self) -> Text | None:
        """Reads the profile. A damaged file is put aside, not overwritten. Returns an explanation if that happened."""
        if not self.path.is_file():
            return None
        try:
            data = json.loads(self.path.read_text(encoding="utf-8-sig"))
            poses = [self._read_pose(item) for item in data.get("poses", [])]
            combos = [self._read_combo(item) for item in data["combos"]]
            default = data.get("default_effect", "ash")
            if not isinstance(default, str):
                raise ValueError(Text("value.text", key="default_effect"))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            log.exception("Gestures not read")
            try:
                spare = keep_aside(self.path)
            except OSError:
                return Text("notice.profile_unreadable", file=self.path.name, reason=why(error))
            return Text("notice.profile_broken", file=spare.name)
        if data.get("version", 1) < 2:               # an old profile: add the gestures for the newer modes
            taken = {combo.steps for combo in combos}
            combos += [c for c in DEFAULT_COMBOS if c.effect in ACTIONS and c.steps not in taken]
        self.poses, self.combos, self.default_effect = poses, combos, default
        return None

    @staticmethod
    def _read_pose(item: dict[str, Any]) -> OwnPose:
        samples = np.array(item["samples"], np.float32)
        if samples.ndim != 3 or samples.shape[1:] != (21, 3) or not np.isfinite(samples).all():
            raise ValueError(Text("value.pose"))
        return OwnPose(str(item["id"]), str(item["name"]), samples, float(item["angle"]), float(item["tolerance"]))

    @staticmethod
    def _read_combo(item: dict[str, Any]) -> Combo:
        steps = tuple(tuple(sorted(str(pose) for pose in step)) for step in item["steps"])
        if not 1 <= len(steps) <= MAX_STEPS or not all(1 <= len(step) <= 2 for step in steps):
            raise ValueError(Text("value.combo"))
        return Combo(str(item["id"]), own_name(str(item["id"]), str(item["name"])), steps, str(item["effect"]),
                     min(max(float(item.get("hold", GESTURE_HOLD_SECONDS)), 0.1), 3.0), bool(item.get("enabled", True)))

    def keep_old_habits(self) -> None:
        """For a person who used the app when all gestures were on and V always turned them into ash."""
        if not self.path.is_file():
            self.combos = [replace(combo, enabled=True) for combo in self.combos]
        elif self.default_effect == "ash":       # so far V and the main effect are the same: from now on they stay so
            self.combos = [replace(combo, effect=MAIN) if combo.id == "v" and combo.effect == "ash" else combo
                           for combo in self.combos]

    def save(self) -> None:
        write_json(self.path, {
            "version": 2,
            "default_effect": self.default_effect,
            "combos": [{"id": c.id, "name": c.name, "steps": [list(step) for step in c.steps], "effect": c.effect,
                        "hold": c.hold, "enabled": c.enabled} for c in self.combos],
            "poses": [{"id": p.id, "name": p.name, "angle": round(p.angle, 1), "tolerance": round(p.tolerance, 3),
                       "samples": np.round(p.samples, 3).tolist()} for p in self.poses],
        })

    def uses_pose(self, pose_id: str) -> list[Combo]:
        return [combo for combo in self.combos if any(pose_id in step for step in combo.steps)]

    def uses_effect(self, effect_id: str) -> list[Combo]:
        return [combo for combo in self.combos if combo.effect == effect_id]

    def forget_effect(self, effect_id: str, library: EffectLibrary) -> None:
        """When an effect is deleted, its combinations get the main one."""
        if self.default_effect == effect_id or not library.exists(self.default_effect):
            self.default_effect = "ash"
        self.combos = [Combo(c.id, c.name, c.steps, MAIN, c.hold, c.enabled)
                       if c.effect == effect_id else c for c in self.combos]


# ── Recognition ───────────────────────────────────────────────────────────────


class GestureThread(threading.Thread):
    """Looks for gestures in the original camera frame, so it works while the person is invisible too."""

    def __init__(self, frames: Latest, keep_awake: Callable[[], None],
                 on_fire: Callable[[Combo, tuple[float, float] | None], None]) -> None:
        super().__init__(name="gesture", daemon=True)
        self.enabled = opt["gesture.on"]
        self.paused = False      # while the room is being captured
        self.hands: list[Hand] = []
        self.seen = 0            # how many frames have been checked
        self.on_test: Callable[[Combo], None] | None = None  # the gestures page: show it, but do not vanish
        self.tracking: Callable[[], bool] = lambda: False    # whether to follow the hand as often as possible
        self.accept: Callable[[Hand], bool] = lambda hand: True              # whether this is the owner's hand
        self.stop_event = threading.Event()
        self._frames = frames
        self._keep_awake = keep_awake
        self._on_fire = on_fire
        self._poses: list[OwnPose] = []
        self._machine = ComboMachine(())
        self._recognizer = vision.GestureRecognizer.create_from_options(vision.GestureRecognizerOptions(
            base_options=BaseOptions(model_asset_buffer=GESTURE_MODEL.path.read_bytes()),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=2,
            # Without this a weakly recognised gesture would be lost behind the category "None".
            canned_gesture_classifier_options=ClassifierOptions(category_denylist=["None"], score_threshold=0.0),
        ))

    def configure(self, combos: list[Combo], poses: list[OwnPose]) -> None:
        """A new set of gestures. The assignments are atomic, so the thread keeps running."""
        self._poses = list(poses)
        self._machine = ComboMachine(combos)

    def run(self) -> None:
        version, timestamp = 0, 0
        last_center: tuple[float, float] | None = None
        center_at = 0.0
        while not self.stop_event.is_set():
            started = time.perf_counter()
            tracking = self.tracking()
            if self.paused or not (self.enabled or self.on_test or tracking):
                self._machine.reset()
                self.hands = []
                self.stop_event.wait(0.1)
                continue
            version, frame = self._frames.wait_newer(version, 0.5)
            if frame is not None:
                try:
                    timestamp = max(timestamp + 1, int(frame.t * 1000))
                    self.hands = hands = [h for h in self._find_hands(frame.image, timestamp) if self.accept(h)]
                    self.seen += 1
                    if not (self.enabled or self.on_test):
                        continue
                    machine = self._machine
                    shown = [hand for hand in hands if hand.pose]
                    if shown:
                        last_center, center_at = max(shown, key=lambda hand: hand.score).center, frame.t
                    combo = machine.update([hand.pose for hand in shown], frame.t)
                    if machine.busy:
                        self._keep_awake()       # the mask will be ready by the time it fires
                    if combo is not None:
                        origin = last_center if frame.t - center_at < 2.0 else None
                        if self.on_test is not None:
                            self.on_test(combo)
                        else:
                            self._on_fire(combo, origin)
                except Exception:
                    log.exception("Gesture recognition failed")
                    self.stop_event.wait(0.5)
                finally:
                    rate = 30.0 if tracking else opt["gesture.rate"]
                    self.stop_event.wait(max(0.0, 1.0 / rate - (time.perf_counter() - started)))
        self._recognizer.close()

    def _find_hands(self, image: np.ndarray, timestamp: int) -> list[Hand]:
        if simulation.active.gestures:
            still = np.zeros((21, 3), np.float32)
            return [Hand(pose, 0.9, pose, 0.9, np.full((21, 2), (0.3 + 0.4 * n, 0.5), np.float32), still, 0.0)
                    for n, pose in enumerate(simulation.active.poses(time.perf_counter()))]
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        result = self._recognizer.recognize_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), timestamp)
        hands = []
        for categories, points, world, side in zip(
                result.gestures, result.hand_landmarks, result.hand_world_landmarks, result.handedness, strict=False):
            flat = np.array([(p.x, p.y) for p in points], np.float32)
            shape = hand_shape(np.array([(p.x, p.y, p.z) for p in world], np.float32),
                               bool(side) and side[0].category_name == "Left")
            direction = (flat[9] - flat[0]) * (image.shape[1], image.shape[0])
            angle = math.degrees(math.atan2(direction[0], -direction[1]))   # 0 = hand up
            guess, guess_score = (categories[0].category_name, categories[0].score) if categories else (None, 0.0)
            pose, score = self._name_pose(guess, guess_score, flat, shape, angle)
            hands.append(Hand(pose, score, guess, guess_score, flat, shape, angle))
        return hands

    def _name_pose(self, guess: str | None, guess_score: float, points: np.ndarray, shape: np.ndarray,
                   angle: float) -> tuple[str | None, float]:
        """Recorded gestures win over the built-in ones: the person chose them."""
        best, best_part = None, 1.0
        for own in self._poses:
            limit = own.tolerance * opt["gesture.tolerance"]
            if angle_between(angle, own.angle) <= opt["gesture.max_angle"]:
                part = shape_distance(shape, own.samples) / limit
                if part < best_part:
                    best, best_part = own.id, part
        if best is not None:
            return best, 1.0 - 0.5 * best_part
        if guess not in BUILTIN_POSES or guess_score < opt["gesture.min_score"]:
            return None, guess_score
        if guess == "Victory" and opt["gesture.upright"] and max(points[8][1], points[12][1]) >= points[0][1]:
            return None, guess_score             # V counts only with the fingers up
        return guess, guess_score
