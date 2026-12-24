"""Effects as sets of parameters: the built-in ones are here, the person's own are in effects/*.json."""

from __future__ import annotations

import random
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

from .i18n import Text
from .library import OWN_PREFIX, Library

# The order matters: the position in the list is the number the shader gets.
FRONTS = ("hand", "center", "inward", "up", "down", "right", "left", "everywhere")
SHAPES = ("circle", "square", "streak", "star")
SOUNDS = ("ash", "fire", "beam", "vortex", "digital", "ice", "none")
Color = tuple[int, int, int]


@dataclass(frozen=True)
class Effect:
    id: str
    name: str = ""               # empty for the built-in ones: their names are in the locale files
    # Time
    seconds: float = 2.0
    wave: float = 0.55           # share of the time the wave needs to cross the body
    # The crumbling edge
    front: str = "hand"
    roughness: float = 0.30
    block: float = 0.0           # size of the squares in pixels; 0 = a smooth edge
    glow1: Color = (60, 170, 255)
    glow2: Color = (150, 70, 255)
    glow: float = 1.0
    glow_width: float = 1.0
    # Body
    ripple: float = 1.0
    scorch: float = 0.45
    stain: float = 0.0
    shrink: float = 0.0
    twist: float = 0.0
    glitch: float = 0.0
    # Particles
    particles: float = 30_000
    size: float = 5.5
    shape: str = "circle"
    tint: float = 0.0
    wind_side: float = 0.45
    wind_up: float = 0.60
    turbulence: float = 0.75
    burst: float = 0.05
    pull: float = 0.0
    swirl: float = 0.0
    # Air
    haze: float = 1.0
    # Sound: a name from SOUNDS or a path to an own .wav
    sound_vanish: str = "ash"
    sound_appear: str = "ash"

    @property
    def is_own(self) -> bool:
        return self.id.startswith(OWN_PREFIX)


@dataclass(frozen=True)
class Slider:
    key: str
    low: float
    high: float
    step: float


# The window builds its sliders from this table, and the file loader takes the limits from it.
SLIDERS: dict[str, list[Slider]] = {
    "time": [
        Slider("seconds", 0.6, 6.0, 0.1),
        Slider("wave", 0.25, 0.85, 0.05),
        Slider("roughness", 0.0, 0.9, 0.05),
        Slider("block", 0, 60, 1),
        Slider("glow", 0.0, 2.0, 0.05),
        Slider("glow_width", 0.3, 5.0, 0.1),
    ],
    "body": [
        Slider("ripple", 0.0, 4.0, 0.1),
        Slider("scorch", 0.0, 1.0, 0.05),
        Slider("stain", 0.0, 1.0, 0.05),
        Slider("shrink", 0.0, 1.0, 0.05),
        Slider("twist", -10.0, 10.0, 0.5),
        Slider("glitch", 0.0, 1.0, 0.05),
        Slider("haze", 0.0, 3.0, 0.1),
    ],
    "particles": [
        Slider("particles", 0, 80_000, 1000),
        Slider("size", 1.0, 30.0, 0.5),
        Slider("tint", 0.0, 1.0, 0.05),
        Slider("wind_up", -1.5, 1.5, 0.05),
        Slider("wind_side", -1.5, 1.5, 0.05),
        Slider("turbulence", 0.0, 2.5, 0.05),
        Slider("burst", 0.0, 1.0, 0.05),
        Slider("pull", 0.0, 1.0, 0.05),
        Slider("swirl", -12.0, 12.0, 0.5),
    ],
}
_LIMITS = {slider.key: slider for group in SLIDERS.values() for slider in group}
_CHOICES = {"front": FRONTS, "shape": SHAPES}

ASH = Effect("ash", glow1=(255, 170, 80), glow2=(255, 232, 200), glow=0.9)
BUILTIN: tuple[Effect, ...] = (
    ASH,
    Effect("fire", seconds=2.4, wave=0.62, front="up", roughness=0.42, glow1=(255, 120, 15),
           glow2=(255, 215, 70), glow=1.4, glow_width=2.2, ripple=1.8, scorch=1.0, particles=26_000, size=5.0,
           tint=0.85, wind_side=0.06, wind_up=0.85, turbulence=0.9, burst=0.0, haze=2.2,
           sound_vanish="fire", sound_appear="fire"),
    Effect("beam", seconds=2.2, wave=0.62, front="up", roughness=0.06, glow1=(90, 220, 255),
           glow2=(235, 250, 255), glow=1.5, glow_width=1.8, ripple=0.3, scorch=0.0, stain=0.85, particles=16_000,
           size=16.0, shape="streak", tint=0.9, wind_side=0.0, wind_up=1.1, turbulence=0.05, burst=0.0, haze=0.4,
           sound_vanish="beam", sound_appear="beam"),
    Effect("vortex", seconds=2.2, wave=0.75, front="inward", roughness=0.22, glow1=(170, 60, 255),
           glow2=(40, 230, 210), glow=1.2, glow_width=1.6, ripple=0.0, scorch=0.2, stain=0.2, shrink=0.9, twist=7.0,
           particles=30_000, size=4.0, tint=0.45, wind_side=0.0, wind_up=0.0, turbulence=0.25, burst=0.0, pull=0.95,
           swirl=8.0, haze=1.6, sound_vanish="vortex", sound_appear="vortex"),
    Effect("pixels", seconds=2.0, wave=0.60, front="right", roughness=0.45, block=18, glow1=(40, 255, 150),
           glow2=(60, 200, 255), glow=0.8, glow_width=1.3, ripple=0.0, scorch=0.0, particles=9_000, size=14.0,
           shape="square", tint=0.15, wind_side=0.75, wind_up=0.15, turbulence=0.35, burst=0.0, haze=0.0,
           sound_vanish="digital", sound_appear="digital"),
    Effect("glitch", seconds=1.4, wave=0.80, front="everywhere", roughness=0.8, block=26,
           glow1=(255, 40, 120), glow2=(40, 240, 255), glow=0.6, glow_width=0.8, ripple=0.0, scorch=0.0, stain=0.25,
           glitch=1.0, particles=4_000, size=10.0, shape="square", tint=0.7, wind_side=0.0, wind_up=0.0,
           turbulence=0.5, burst=0.0, haze=0.0, sound_vanish="digital", sound_appear="digital"),
    Effect("ice", seconds=2.6, wave=0.60, front="hand", roughness=0.5, glow1=(150, 215, 255),
           glow2=(240, 250, 255), glow=0.9, glow_width=0.8, ripple=0.0, scorch=0.0, stain=1.0, particles=22_000,
           size=9.0, shape="star", tint=0.6, wind_side=0.05, wind_up=-0.65, turbulence=0.3, burst=0.06, haze=0.0,
           sound_vanish="ice", sound_appear="ice"),
)


def effect_from_dict(data: Any, effect_id: str, fallback_name: str) -> Effect:
    """Reads an effect from a file. Skips the unknown, fills the missing with defaults, keeps numbers in range."""
    if not isinstance(data, dict):
        raise ValueError(Text("value.object"))
    values: dict[str, Any] = {}
    for field in fields(Effect):
        if field.name in ("id", "name") or field.name not in data:
            continue
        value = data[field.name]
        if field.name in _LIMITS:
            limit = _LIMITS[field.name]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
                raise ValueError(Text("value.number", key=field.name))
            value = min(max(float(value), limit.low), limit.high)
        elif field.name in _CHOICES:
            if value not in _CHOICES[field.name]:
                raise ValueError(Text("value.choice", key=field.name, value=repr(value)))
        elif field.name in ("glow1", "glow2"):
            if not isinstance(value, list) or len(value) != 3 or not all(isinstance(c, (int, float)) for c in value):
                raise ValueError(Text("value.color", key=field.name))
            value = tuple(min(max(int(c), 0), 255) for c in value)
        elif not isinstance(value, str):
            raise ValueError(Text("value.text", key=field.name))
        values[field.name] = value
    name = data.get("name")
    return Effect(effect_id, name.strip() if isinstance(name, str) and name.strip() else fallback_name, **values)


def random_effect() -> Effect:
    """Random parameters within reason: a starting point for an own effect."""
    pick = random.uniform

    def color() -> Color:
        hue = pick(0, 6)
        channel = [min(max(abs((hue + shift) % 6 - 3) - 1, 0), 1) for shift in (0, 4, 2)]
        return tuple(int(60 + 195 * value) for value in channel)

    strange = random.random()
    return Effect(
        "", seconds=round(pick(1.4, 3.0), 1), wave=round(pick(0.45, 0.75), 2),
        front=random.choice(FRONTS), roughness=round(pick(0.1, 0.7), 2),
        block=float(random.choice([0, 0, 0, 12, 20, 32])), glow1=color(), glow2=color(), glow=round(pick(0.5, 1.6), 2),
        glow_width=round(pick(0.6, 3.0), 1), ripple=round(pick(0, 2), 1), scorch=round(pick(0, 1), 2),
        stain=round(max(0.0, pick(-0.6, 1.0)), 2), shrink=round(pick(0.5, 0.9), 2) if strange < 0.3 else 0.0,
        twist=round(pick(-9, 9)) if strange < 0.3 else 0.0, glitch=round(pick(0.4, 1), 2) if strange > 0.85 else 0.0,
        particles=float(random.randrange(6, 45) * 1000), size=round(pick(3, 13), 1), shape=random.choice(SHAPES),
        tint=round(pick(0, 1), 2), wind_side=round(pick(-0.8, 0.8), 2), wind_up=round(pick(-0.9, 1.1), 2),
        turbulence=round(pick(0.1, 1.4), 2), burst=round(max(0.0, pick(-0.4, 0.5)), 2),
        pull=round(pick(0.5, 1), 2) if strange < 0.4 else 0.0, swirl=round(pick(-9, 9)) if strange < 0.4 else 0.0,
        haze=round(pick(0, 2), 1), sound_vanish=(sound := random.choice([s for s in SOUNDS if s != "none"])),
        sound_appear=sound,
    )


class EffectLibrary(Library[Effect]):
    def __init__(self, folder: Path) -> None:
        super().__init__(folder, BUILTIN, effect_from_dict, "effect")
