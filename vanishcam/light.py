""""Light in your palm": sets of lamps and the hand that moves them. The lighting itself is in scene.py."""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any

import numpy as np

from .common import ASPECT, MASK_H, MASK_W
from .effects import Color, Slider
from .gestures import Hand
from .i18n import Text
from .library import Library
from .options import opt

LAMPS = 3
KINDS = ("orb", "flame", "star", "ring", "bolt", "none")
PLACES = ("hand", "fixed")


@dataclass(frozen=True)
class Lamp:
    on: bool = True
    place: str = "fixed"
    kind: str = "orb"
    color: Color = (255, 214, 170)
    x: float = 0.25              # the place when the lamp is not in the hand: shares of the frame
    y: float = 0.25
    z: float = 1.0               # 0 at the wall, 0.6 at the face, more is closer to the camera
    power: float = 1.4
    reach: float = 0.9           # how far it reaches, in frame heights
    size: float = 0.05           # visible size of the source
    flicker: float = 0.0
    flicker_speed: float = 6.0
    rainbow: float = 0.0         # colour turns per minute
    orbit: float = 0.0           # radius of the circling
    orbit_speed: float = 0.2     # turns per second
    strobe: float = 0.0          # flashes per second


@dataclass(frozen=True)
class LightLook:
    id: str
    name: str = ""               # empty for the built-in ones: their names are in the locale files
    ambient: float = 0.55        # how much of the ordinary room light is left
    ambient_color: Color = (255, 255, 255)
    room: float = 0.8            # how much of the lamp light reaches the walls
    relief: float = 0.75
    shadow: float = 0.75
    shadow_soft: float = 0.35
    shine: float = 0.35
    detail: float = 0.3
    lift: float = 0.35
    glow: float = 1.0
    dust: float = 0.25
    lamps: tuple[Lamp, ...] = field(default_factory=lambda: (Lamp(place="hand"), Lamp(on=False), Lamp(on=False)))

    @property
    def is_own(self) -> bool:
        return self.id.startswith("own/")


LOOK_SLIDERS = [
    Slider("ambient", 0.0, 1.5, 0.05),
    Slider("room", 0.0, 1.5, 0.05),
    Slider("lift", 0.0, 1.0, 0.05),
    Slider("relief", 0.1, 2.0, 0.05),
    Slider("detail", 0.0, 1.0, 0.05),
    Slider("shine", 0.0, 1.5, 0.05),
    Slider("shadow", 0.0, 1.0, 0.05),
    Slider("shadow_soft", 0.05, 1.0, 0.05),
    Slider("glow", 0.0, 3.0, 0.05),
    Slider("dust", 0.0, 1.0, 0.05),
]
LAMP_SLIDERS = [
    Slider("power", 0.0, 5.0, 0.05),
    Slider("reach", 0.1, 3.0, 0.05),
    Slider("size", 0.005, 0.25, 0.005),
    Slider("x", -0.3, 1.3, 0.01),
    Slider("y", -0.3, 1.3, 0.01),
    Slider("z", 0.05, 1.6, 0.05),
    Slider("flicker", 0.0, 1.0, 0.05),
    Slider("flicker_speed", 0.5, 20.0, 0.5),
    Slider("rainbow", 0.0, 60.0, 1.0),
    Slider("orbit", 0.0, 0.6, 0.01),
    Slider("orbit_speed", -2.0, 2.0, 0.05),
    Slider("strobe", 0.0, 3.0, 0.1),   # faster flashes are dangerous for sensitive people
]
_LOOK_LIMITS = {s.key: s for s in LOOK_SLIDERS}
_LAMP_LIMITS = {s.key: s for s in LAMP_SLIDERS}
OFF = Lamp(on=False)

BUILTIN_LOOKS: tuple[LightLook, ...] = (
    LightLook("orb", lamps=(Lamp(place="hand", color=(150, 205, 255), power=2.0, reach=0.85), OFF, OFF)),
    LightLook("studio", ambient=0.95, room=0.15, shadow=0.35, shadow_soft=0.8, shine=0.2,
              lift=0.25, glow=0.0, dust=0.0, lamps=(
                  Lamp(kind="none", x=0.15, y=0.1, z=1.3, power=0.75, reach=1.6, color=(255, 236, 214)),
                  Lamp(kind="none", x=0.9, y=0.35, z=1.2, power=0.3, reach=1.5, color=(214, 230, 255)), OFF)),
    LightLook("ring", ambient=0.8, room=0.05, shadow=0.1, shine=0.45, lift=0.3, glow=0.0,
              dust=0.0, lamps=(Lamp(kind="none", x=0.5, y=0.38, z=1.5, power=1.0, reach=1.5, color=(255, 246, 236)), OFF, OFF)),
    LightLook("evening", ambient=0.85, room=0.35, shadow=0.45, shadow_soft=0.7, lift=0.85, glow=0.0,
              dust=0.0, lamps=(Lamp(kind="none", x=0.2, y=0.15, z=1.3, power=1.3, reach=1.6, color=(255, 226, 190)),
                               Lamp(kind="none", x=0.95, y=0.5, z=1.0, power=0.45, reach=1.2, color=(190, 210, 255)), OFF)),
    LightLook("candle", ambient=0.16, room=0.9, shadow=0.9, shadow_soft=0.45, shine=0.4, glow=1.2, dust=0.1,
              lamps=(Lamp(place="hand", kind="flame", color=(255, 150, 55), power=2.4, reach=0.75, size=0.055, flicker=0.35,
                          flicker_speed=7.0), OFF, OFF)),
    LightLook("neon", ambient=0.22, room=0.8, shadow=0.7, shine=0.8, lift=0.4, glow=0.0, dust=0.0,
              lamps=(Lamp(kind="none", x=0.02, y=0.35, z=1.15, power=2.6, reach=1.0, color=(255, 30, 150)),
                     Lamp(kind="none", x=0.98, y=0.4, z=1.15, power=2.6, reach=1.0, color=(20, 170, 255)), OFF)),
    LightLook("rim", ambient=0.45, room=0.5, shadow=0.3, shine=0.9, relief=1.1, glow=1.4, dust=0.6,
              lamps=(Lamp(kind="orb", x=0.72, y=0.16, z=0.32, power=3.6, reach=0.8, size=0.09, color=(255, 190, 120)),
                     Lamp(kind="none", x=0.25, y=0.2, z=0.3, power=2.0, reach=0.7, color=(120, 170, 255)), OFF)),
    LightLook("sunset", ambient=0.5, ambient_color=(190, 200, 255), room=1.1, shadow=0.8,
              shadow_soft=0.6, shine=0.4, glow=0.0, dust=0.3,
              lamps=(Lamp(kind="none", x=1.25, y=0.25, z=0.75, power=2.9, reach=1.6, color=(255, 128, 46)), OFF, OFF)),
    LightLook("campfire", ambient=0.12, ambient_color=(150, 170, 255), room=1.0, shadow=0.85, shadow_soft=0.7,
              shine=0.3, glow=0.0, dust=0.0,
              lamps=(Lamp(kind="none", x=0.4, y=1.15, z=1.1, power=2.6, reach=1.2, color=(255, 120, 30), flicker=0.6,
                          flicker_speed=9.0),
                     Lamp(kind="none", x=0.65, y=1.2, z=1.0, power=1.6, reach=1.1, color=(255, 170, 60), flicker=0.7,
                          flicker_speed=12.0), OFF)),
    LightLook("scary", ambient=0.06, room=0.7, shadow=1.0, shadow_soft=0.2, shine=0.5, detail=0.7,
              relief=1.2, glow=0.4, lamps=(Lamp(place="hand", kind="orb", color=(255, 250, 225), power=3.2, reach=0.65,
                                               size=0.03, y=1.0, x=0.5, z=1.1), OFF, OFF)),
    LightLook("fireflies", ambient=0.3, ambient_color=(170, 195, 255), room=0.8, shadow=0.5, glow=1.6, dust=0.3,
              lamps=(Lamp(place="hand", color=(190, 255, 110), power=1.6, reach=0.5, size=0.022, orbit=0.10, orbit_speed=0.45,
                          flicker=0.3),
                     Lamp(x=0.3, y=0.4, z=0.9, color=(210, 255, 120), power=1.3, reach=0.45, size=0.018, orbit=0.22,
                          orbit_speed=-0.18, flicker=0.35),
                     Lamp(x=0.7, y=0.35, z=0.5, color=(160, 255, 150), power=1.3, reach=0.45, size=0.018, orbit=0.26,
                          orbit_speed=0.13, flicker=0.35))),
    LightLook("disco", ambient=0.25, room=1.3, shadow=0.6, shine=0.9, glow=0.5, dust=0.5,
              lamps=(Lamp(kind="star", x=0.5, y=0.1, z=0.9, power=2.2, reach=1.1, rainbow=30, orbit=0.30, orbit_speed=0.5,
                          color=(255, 60, 60), size=0.03),
                     Lamp(kind="star", x=0.2, y=0.3, z=0.9, power=2.0, reach=0.9, rainbow=24, orbit=0.18, orbit_speed=-0.7,
                          color=(60, 255, 90), size=0.03),
                     Lamp(kind="star", x=0.8, y=0.3, z=0.9, power=2.0, reach=0.9, rainbow=36, orbit=0.18, orbit_speed=0.6,
                          color=(80, 90, 255), size=0.03))),
    LightLook("storm", ambient=0.2, ambient_color=(170, 190, 255), room=1.0, shadow=0.95, shine=0.9,
              glow=1.8, dust=0.5, lamps=(Lamp(place="hand", kind="bolt", color=(150, 170, 255), power=3.0, reach=0.8, size=0.07,
                                              flicker=0.75, flicker_speed=16.0), OFF, OFF)),
    LightLook("moon", ambient=0.28, ambient_color=(130, 160, 255), room=0.7, shadow=0.7, shadow_soft=0.5,
              shine=0.35, glow=0.9, lamps=(Lamp(kind="orb", x=0.82, y=0.12, z=0.45, power=1.7, reach=1.5, size=0.07,
                                                color=(205, 220, 255)), OFF, OFF)),
)


def _lamp_from_dict(data: Any) -> Lamp:
    if not isinstance(data, dict):
        raise ValueError(Text("value.object"))
    values = {}
    for name in (f.name for f in fields(Lamp)):
        if name in data:
            values[name] = _clean(name, data[name], _LAMP_LIMITS, {"kind": KINDS, "place": PLACES})
    return Lamp(**values)


def _clean(name: str, value: Any, limits: dict[str, Slider], choices: dict[str, tuple[str, ...]]) -> Any:
    if name in limits:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
            raise ValueError(Text("value.number", key=name))
        return min(max(float(value), limits[name].low), limits[name].high)
    if name in choices:
        if value not in choices[name]:
            raise ValueError(Text("value.choice", key=name, value=repr(value)))
        return value
    if name == "on":
        return bool(value)
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(Text("value.color", key=name))
    return tuple(min(max(int(c), 0), 255) for c in value)


def look_from_dict(data: Any, look_id: str, fallback_name: str) -> LightLook:
    if not isinstance(data, dict):
        raise ValueError(Text("value.object"))
    values = {key: _clean(key, data[key], _LOOK_LIMITS, {})
              for key in (*_LOOK_LIMITS, "ambient_color") if key in data}
    if "lamps" in data:
        lamps = [_lamp_from_dict(item) for item in data["lamps"][:LAMPS]]
        values["lamps"] = tuple(lamps + [OFF] * (LAMPS - len(lamps)))
    name = data.get("name")
    return LightLook(look_id, name.strip() if isinstance(name, str) and name.strip() else fallback_name, **values)


class LightLibrary(Library[LightLook]):
    def __init__(self, folder: Path) -> None:
        super().__init__(folder, BUILTIN_LOOKS, look_from_dict, "light")


@dataclass(frozen=True)
class LampState:
    """A lamp ready to be drawn."""

    position: tuple[float, float, float]     # x, y in frame heights, z in relief heights
    color: tuple[float, float, float]        # already multiplied by the brightness
    reach: float
    size: float
    kind: int
    visible: float                           # brightness of the source itself, 0 = do not draw


@dataclass(frozen=True)
class LightFrame:
    look: LightLook
    strength: float
    lamps: tuple[LampState, ...]


def _shift_hue(color: tuple[float, float, float], turns: float) -> tuple[float, float, float]:
    angle = turns * 2 * math.pi
    c, s = math.cos(angle), math.sin(angle)
    r, g, b = color
    third, root = (1 - c) / 3, s / math.sqrt(3)
    return tuple(max(v, 0.0) for v in (
        r * (c + third) + g * (third - root) + b * (third + root),
        r * (third + root) + g * (c + third) + b * (third - root),
        r * (third - root) + g * (third + root) + b * (c + third)))


class LightRig:
    """State of the light: where the hand is, what is hung, how bright it is. The engine takes frames, other threads control."""

    def __init__(self, look: LightLook) -> None:
        self.look = look
        self.pinned = False
        self._level = 0.0                        # lights up smoothly
        self._hand: np.ndarray | None = None     # smoothed place of the hand: x, y, z
        self._hand_seen = -1e9
        self._pinch = 1.0
        self._last = 0.0
        self._lock = threading.Lock()

    @property
    def lit(self) -> bool:
        return self._level > 0.003 or opt["light.on"]

    def pin(self) -> bool:
        """Hangs the lamp where it is now, or takes it back in the hand."""
        self.pinned = not self.pinned
        return self.pinned

    def home(self) -> None:
        with self._lock:
            self._hand = None
        self.pinned = False

    def frame(self, now: float, hands: list[Hand], height: np.ndarray | None, sound: float,
              force: bool = False) -> LightFrame | None:
        """force: shine regardless of the switch (the test in the window)."""
        elapsed = min(max(now - self._last, 0.0), 0.2)
        self._last = now
        look = self.look
        fade = opt["light.fade"]
        target = 1.0 if opt["light.on"] or force else 0.0
        step = elapsed / fade if fade > 0.01 else 1.0
        self._level = min(self._level + step, target) if target > self._level else max(self._level - step, target)
        if self._level <= 0.0:
            with self._lock:
                self._hand = None
            self.pinned = False
            return None

        self._follow(now, elapsed, hands, height)
        pulse = 1.0 + (sound - 0.35) * opt["light.react_amount"] * 1.6 if opt["light.react"] != "none" else 1.0
        states = tuple(self._state(lamp, number, now, max(pulse, 0.05))
                       for number, lamp in enumerate(look.lamps) if lamp.on)
        eased = self._level * self._level * (3 - 2 * self._level)
        return LightFrame(look, eased * opt["light.blend"], states)

    @property
    def in_hand(self) -> bool:
        return not self.pinned and any(lamp.on and lamp.place == "hand" for lamp in self.look.lamps)

    def _follow(self, now: float, elapsed: float, hands: list[Hand], height: np.ndarray | None) -> None:
        if not self.in_hand:
            return
        if not hands:
            if now - self._hand_seen > 0.6 and opt["light.lost"] == "home":
                self._hand = None
            return
        if self._hand is not None and now - self._hand_seen < 1.0 and len(hands) > 1:
            hand = min(hands, key=lambda h: np.hypot((h.points[9][0] - self._hand[0]) * ASPECT, h.points[9][1] - self._hand[1]))
        else:
            hand = max(hands, key=lambda h: h.score)
        points = hand.points
        palm = float(np.hypot((points[9][0] - points[0][0]) * ASPECT, points[9][1] - points[0][1]))
        mode = opt["light.hold_point"]
        if mode == "finger":
            x, y = points[8]
        elif mode == "palm":
            x, y = points[[0, 5, 9, 13, 17]].mean(axis=0)
        else:                                    # above the palm, along the fingers
            x, y = points[9]
            y -= opt["light.lift"] + palm * 0.6
        z = 0.62 + min(palm, 0.5) * 0.9          # a bigger palm = closer to the camera
        if height is not None:
            row = min(max(int(points[9][1] * MASK_H), 2), MASK_H - 3)
            column = min(max(int(points[9][0] * MASK_W), 2), MASK_W - 3)
            z = max(float(np.median(height[row - 2:row + 3, column - 2:column + 3])) + 0.12, 0.3)
        if not opt["light.near_far"]:
            z = 0.95
        target = np.array([x, y, z], np.float64)
        if self._hand is None or now - self._hand_seen > 1.5:
            self._hand = target
        else:
            keep = opt["light.follow"] ** (elapsed * 30.0) if opt["light.follow"] > 0 else 0.0
            self._hand = self._hand * keep + target * (1.0 - keep)
        self._hand_seen = now
        if opt["light.pinch"]:
            gap = float(np.linalg.norm(hand.shape[4] - hand.shape[8]))
            wanted = min(max((gap - 0.2) / 0.8, 0.06), 1.25)
            self._pinch += (wanted - self._pinch) * min(elapsed * 6.0, 1.0)
        else:
            self._pinch = 1.0

    def _state(self, lamp: Lamp, number: int, now: float, pulse: float) -> LampState:
        x, y, z, power = lamp.x, lamp.y, lamp.z, lamp.power
        level = 1.0
        if lamp.place == "hand" and self._hand is not None:
            x, y, z = self._hand
            power *= self._pinch
            if not self.pinned and opt["light.lost"] == "off":
                level = min(max(1.6 - (now - self._hand_seen) * 1.5, 0.0), 1.0)
        if lamp.orbit > 0:
            angle = (now * lamp.orbit_speed + number / LAMPS) * 2 * math.pi
            x += math.cos(angle) * lamp.orbit / ASPECT
            y += math.sin(angle * 1.31) * lamp.orbit * 0.6
            z = max(z + math.sin(angle) * lamp.orbit * 0.9, 0.05)
        if lamp.flicker > 0:
            beat = now * lamp.flicker_speed + number * 17.3
            noise = 0.5 * math.sin(beat) + 0.3 * math.sin(beat * 2.37 + 1.1) + 0.2 * math.sin(beat * 5.11 + 0.4)
            level *= 1.0 - lamp.flicker * (0.35 + 0.45 * noise)
        if lamp.strobe > 0:
            level *= 1.0 if (now * lamp.strobe) % 1.0 < 0.3 else 0.08
        level = max(level, 0.0) * pulse
        color = tuple((c / 255) ** 1.6 for c in lamp.color)      # closer to linear light: richer colours
        if lamp.rainbow > 0:
            color = _shift_hue(color, now * lamp.rainbow / 60)
        strength = power * level * opt["light.power"]
        shown = min(level, 1.6) * (0.35 + 0.65 * min(self._pinch, 1.0) if lamp.place == "hand" else 1.0)
        return LampState((x * ASPECT, y, z), tuple(c * strength for c in color), lamp.reach, lamp.size,
                         KINDS.index(lamp.kind), shown if opt["light.show"] and lamp.kind != "none" else 0.0)


def move_lamp(look: LightLook, number: int, x: float, y: float) -> LightLook:
    """Moves a lamp with the mouse in the window."""
    lamps = list(look.lamps)
    lamps[number] = replace(lamps[number], x=min(max(x, -0.3), 1.3), y=min(max(y, -0.3), 1.3))
    return replace(look, lamps=tuple(lamps))
