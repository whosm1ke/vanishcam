"""Every setting of the app in one schema.

The window builds its controls from the schema and the loader takes the limits from it. Some defaults come from
settings.py. What the person changes is saved to config.json. Labels, hints and choices are texts in locales/*.json:
option.<key>, hint.<key> and choice.<key>.<value>.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import settings
from .base import CONFIG_FILE, PRESETS_DIR, UserError, keep_aside, log, write_json
from .i18n import Text, english, t, why


@dataclass(frozen=True)
class Option:
    key: str
    kind: str                    # slider, switch, choice, text
    default: Any
    low: float = 0.0
    high: float = 1.0
    step: float = 0.01
    choices: tuple[str, ...] = ()
    choice_texts: str = ""       # where the names of the choices are, when several options share them
    setting: str = ""            # the constant in settings.py; applies after a restart

    @property
    def label(self) -> str:
        """A key in the locale files, like the next two."""
        return f"option.{self.key}"

    @property
    def hint(self) -> str:
        return f"hint.{self.key}" if t.has(f"hint.{self.key}") else ""

    def choice_label(self, value: str) -> str:
        return f"{self.choice_texts or 'choice.' + self.key}.{value}"

    def clean(self, value: Any) -> Any:
        """Brings the value to an allowed one or raises ValueError."""
        if self.kind == "slider":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
                raise ValueError(Text("value.number", key=self.key))
            value = min(max(float(value), self.low), self.high)
            return int(round(value)) if self.step >= 1 and float(self.step).is_integer() else round(value, 4)
        if self.kind == "switch":
            if not isinstance(value, bool):
                raise ValueError(Text("value.switch", key=self.key))
            return value
        if self.kind == "choice":
            if value not in self.choices:
                raise ValueError(Text("value.choice", key=self.key, value=repr(value)))
            return value
        if not isinstance(value, str):
            raise ValueError(Text("value.text", key=self.key))
        return value[:200]


def slider(key: str, default: float, low: float, high: float, step: float, setting: str = "") -> Option:
    return Option(key, "slider", default, low, high, step, setting=setting)


def switch(key: str, default: bool, setting: str = "") -> Option:
    return Option(key, "switch", default, setting=setting)


def choice(key: str, default: str, choices: tuple[str, ...], texts: str = "", setting: str = "") -> Option:
    return Option(key, "choice", default, choices=choices, choice_texts=texts, setting=setting)


def text(key: str, default: str) -> Option:
    return Option(key, "text", default)


# The order matters: the position in the list is the number the shader gets.
LOOKS = ("normal", "ghost", "hologram", "mono", "duotone", "neon", "poster", "silhouette", "thermal")
_LETTERS = (*"ABCDEFGHIJKLMNOPQRSTUVWXYZ", "")   # an empty letter means no hotkey

# Section -> group -> options. Their titles are section.<name> and group.<section>.<name>.
SECTIONS: dict[str, dict[str, list[Option]]] = {
    "guard": {
        "who": [
            switch("guard.on", False),
            choice("guard.hide", "everything", ("everything", "people")),
            choice("guard.keep", "tracked", ("tracked", "near", "face")),
            choice("guard.touching", "keep", ("keep", "hide")),
            slider("guard.behind", 0.22, 0.05, 0.6, 0.01),
        ],
        "how": [
            choice("guard.style", "room", ("room", "blur", "pixels", "ghost", "shadow", "hologram", "frost")),
            slider("guard.strength", 0.6, 0.05, 1.0, 0.05),
            slider("guard.margin", 22, 0, 90, 1),
            slider("guard.feather", 14, 2, 60, 1),
            slider("guard.fade", 0.15, 0.0, 1.5, 0.05),
        ],
        "reliability": [
            slider("guard.lookahead", 2, 0, 8, 1),
            slider("guard.hold", 0.5, 0.0, 4.0, 0.1),
            slider("guard.sensitivity", 20, 8, 70, 1),
            slider("guard.min_size", 0.12, 0.0, 4.0, 0.02),
            switch("guard.depth", True),
        ],
        "away": [
            choice("guard.away", "room", ("room", "everyone")),
            text("guard.away_text", ""),
            slider("guard.away_after", 4, 1, 60, 1),
        ],
        "alerts": [
            switch("guard.alert", True),
            switch("guard.alert_sound", False),
            slider("guard.alert_pause", 30, 5, 600, 5),
        ],
        "zones": [
            choice("guard.zone_style", "blur", ("blur", "pixels", "room", "dark")),
            slider("guard.zone_strength", 0.7, 0.1, 1.0, 0.05),
        ],
        "smart_background": [
            switch("guard.learn", True),
            slider("guard.learn_after", 20, 5, 180, 5),
        ],
    },
    "light": {
        "control": [
            switch("light.on", False),
            choice("light.hold_point", "above", ("above", "finger", "palm")),
            slider("light.lift", 0.10, 0.0, 0.4, 0.01),
            slider("light.follow", 0.55, 0.0, 0.95, 0.05),
            switch("light.pinch", True),
            switch("light.near_far", True),
            choice("light.lost", "stay", ("stay", "home", "off")),
            slider("light.fade", 0.5, 0.0, 3.0, 0.1),
        ],
        "look": [
            switch("light.show", True),
            slider("light.power", 1.0, 0.0, 3.0, 0.05),
            switch("light.when_hidden", True),
            slider("light.blend", 1.0, 0.0, 1.0, 0.05),
        ],
        "reacts_to": [
            choice("light.react", "none", ("none", "mic", "loops")),
            slider("light.react_amount", 0.6, 0.0, 2.0, 0.05),
        ],
        "quality": [
            choice("light.quality", "half", ("third", "half", "full")),
            choice("light.depth", "auto", ("auto", "fast", "fine", "simple")),
            slider("light.steady", 0.5, 0.0, 0.9, 0.05),
        ],
    },
    "loop": {
        "rhythm": [
            choice("loop.mode", "free", ("free", "bars")),
            slider("loop.bpm", 100, 40, 220, 1),
            slider("loop.beats", 4, 2, 9, 1),
            slider("loop.bars", 2, 1, 16, 1),
            slider("loop.count_in", 4, 0, 8, 1),
            switch("loop.click", True),
            slider("loop.click_volume", 0.4, 0.0, 1.0, 0.05),
            slider("loop.max_seconds", 16, 2, 60, 1),
        ],
        "recording": [
            switch("loop.chain", False),
            slider("loop.layers", 6, 1, 12, 1),
            slider("loop.gain", 1.0, 0.0, 4.0, 0.05),
            slider("loop.gate", 0.0, 0.0, 0.1, 0.005),
            slider("loop.audio_shift", 0, -300, 300, 5),
            slider("loop.video_shift", 60, -200, 400, 5),
            choice("loop.detail", "medium", ("low", "medium", "high")),
            slider("loop.fps", 30, 8, 30, 1),
        ],
        "volume": [
            slider("loop.monitor", 0.7, 0.0, 1.5, 0.05),
            slider("loop.call", 0.7, 0.0, 1.5, 0.05),
            switch("loop.reverse", False),
            slider("loop.echo", 0.0, 0.0, 0.8, 0.05),
        ],
        "placement": [
            choice("loop.layout", "recorded", ("recorded", "choir", "fan", "line", "mirror", "orbit", "stairs")),
            slider("loop.spread", 0.24, 0.05, 0.7, 0.01),
            slider("loop.size", 0.9, 0.2, 1.4, 0.05),
            slider("loop.depth_step", 0.10, 0.0, 0.35, 0.01),
            choice("loop.order", "behind", ("behind", "front")),
        ],
        "look": [
            choice("loop.look", "normal", LOOKS, "look"),
            slider("loop.opacity", 1.0, 0.1, 1.0, 0.05),
            switch("loop.tints", False),
            slider("loop.dim", 0.12, 0.0, 0.5, 0.02),
            slider("loop.pulse", 0.25, 0.0, 1.0, 0.05),
            slider("loop.sway", 0.0, 0.0, 1.0, 0.05),
            switch("loop.when_hidden", True),
        ],
    },
    "echo": {
        "copies": [
            switch("echo.on", False),
            slider("echo.copies", 4, 1, 10, 1),
            slider("echo.delay", 260, 40, 1500, 20),
            choice("echo.order", "behind", ("behind", "front")),
        ],
        "look": [
            choice("echo.look", "ghost", LOOKS, "look"),
            slider("echo.opacity", 0.75, 0.05, 1.0, 0.05),
            slider("echo.fade", 0.18, 0.0, 0.6, 0.02),
            switch("echo.rainbow", True),
        ],
        "motion": [
            slider("echo.shift_x", 0.0, -0.4, 0.4, 0.01),
            slider("echo.shift_y", 0.0, -0.3, 0.3, 0.01),
            slider("echo.scale", 0.0, -0.2, 0.2, 0.01),
            switch("echo.mirror", False),
        ],
    },
    "picture": {
        "frame": [
            slider("picture.zoom", 1.0, 1.0, 3.0, 0.05),
            slider("picture.x", 0.0, -1.0, 1.0, 0.02),
            slider("picture.y", 0.0, -1.0, 1.0, 0.02),
            switch("picture.follow", False),
            slider("picture.follow_speed", 0.25, 0.05, 1.0, 0.05),
            switch("picture.mirror", False),
        ],
        "colour": [
            slider("picture.brightness", 0.0, -0.5, 0.5, 0.01),
            slider("picture.contrast", 1.0, 0.5, 1.8, 0.02),
            slider("picture.gamma", 1.0, 0.5, 2.0, 0.02),
            slider("picture.saturation", 1.0, 0.0, 2.0, 0.02),
            slider("picture.warmth", 0.0, -1.0, 1.0, 0.02),
            slider("picture.tint", 0.0, -1.0, 1.0, 0.02),
        ],
        "style": [
            slider("picture.sharpen", 0.0, 0.0, 2.0, 0.05),
            slider("picture.vignette", 0.0, 0.0, 1.0, 0.02),
            slider("picture.grain", 0.0, 0.0, 1.0, 0.02),
            slider("picture.bars", 0.0, 0.0, 0.25, 0.01),
            slider("picture.scanlines", 0.0, 0.0, 1.0, 0.05),
        ],
    },
    "gesture": {
        "recognition": [
            slider("gesture.min_score", settings.GESTURE_MIN_SCORE, 0.1, 0.95, 0.01),
            slider("gesture.tolerance", settings.OWN_POSE_TOLERANCE, 0.5, 2.0, 0.05),
            slider("gesture.max_angle", 45, 10, 180, 5),
            slider("gesture.rate", settings.GESTURE_CHECKS_PER_SECOND, 4, 30, 1),
        ],
        "timing": [
            slider("gesture.cooldown", settings.GESTURE_COOLDOWN_SECONDS, 0.3, 6.0, 0.1),
            slider("gesture.gap", settings.SEQUENCE_GAP_SECONDS, 0.4, 4.0, 0.1),
            slider("gesture.grace", 0.25, 0.05, 1.0, 0.05),
        ],
        "behaviour": [
            switch("gesture.on", settings.GESTURE_ON_AT_START),
            switch("gesture.upright", True),
            switch("gesture.confirm", True),
        ],
    },
    "sound": {
        "volume": [
            switch("sound.on", settings.SOUND_ON),
            slider("sound.volume", settings.SOUND_VOLUME, 0.0, 1.0, 0.05),
            slider("sound.call_volume", settings.CALL_SOUND_VOLUME, 0.0, 1.0, 0.05),
        ],
        "devices": [
            text("sound.call_device", settings.CALL_SOUND_DEVICE),
            text("sound.mic", ""),
        ],
    },
    "mask": {
        "silhouette": [
            slider("mask.smoothing", settings.MASK_SMOOTHING, 0.0, 0.95, 0.05),
            slider("mask.grow", settings.MASK_GROW, 0.0, 0.15, 0.005),
            slider("mask.edge", 0.8, 0.0, 4.0, 0.1),
            slider("mask.reach", 0.35, 0.0, 1.0, 0.05),
        ],
    },
    "system": {
        "video": [
            choice("system.size", f"{settings.WIDTH}x{settings.HEIGHT}", ("960x540", "1280x720", "1920x1080"),
                    setting="WIDTH,HEIGHT"),
            choice("system.fps", str(settings.FPS), ("15", "24", "30", "60"), setting="FPS"),
            choice("system.camera_api", settings.CAMERA_API, ("dshow", "msmf"), setting="CAMERA_API"),
            choice("system.segmentation", settings.SEGMENTATION_MODEL, ("fast", "accurate"),
                    setting="SEGMENTATION_MODEL"),
            slider("system.particles", settings.PARTICLE_SCALE, 0.1, 2.0, 0.1, setting="PARTICLE_SCALE"),
        ],
        "capture": [
            slider("system.countdown", settings.COUNTDOWN_SECONDS, 1, 30, 1, setting="COUNTDOWN_SECONDS"),
            slider("system.background_frames", settings.BACKGROUND_FRAMES, 5, 61, 2, setting="BACKGROUND_FRAMES"),
            switch("system.beep", settings.BACKGROUND_BEEP, setting="BACKGROUND_BEEP"),
        ],
        "hotkeys": [
            choice("system.key_toggle", settings.HOTKEY_TOGGLE, _LETTERS, setting="HOTKEY_TOGGLE"),
            choice("system.key_background", settings.HOTKEY_BACKGROUND, _LETTERS, setting="HOTKEY_BACKGROUND"),
            choice("system.key_gesture", settings.HOTKEY_GESTURE, _LETTERS, setting="HOTKEY_GESTURE"),
            choice("system.key_guard", settings.HOTKEY_GUARD, _LETTERS, setting="HOTKEY_GUARD"),
            choice("system.key_light", settings.HOTKEY_LIGHT, _LETTERS, setting="HOTKEY_LIGHT"),
            choice("system.key_pin", settings.HOTKEY_PIN, _LETTERS, setting="HOTKEY_PIN"),
            choice("system.key_next", settings.HOTKEY_NEXT, _LETTERS, setting="HOTKEY_NEXT"),
            choice("system.key_record", settings.HOTKEY_RECORD, _LETTERS, setting="HOTKEY_RECORD"),
            choice("system.key_undo", settings.HOTKEY_UNDO, _LETTERS, setting="HOTKEY_UNDO"),
            choice("system.key_clear", settings.HOTKEY_CLEAR, _LETTERS, setting="HOTKEY_CLEAR"),
            choice("system.key_echo", settings.HOTKEY_ECHO, _LETTERS, setting="HOTKEY_ECHO"),
        ],
    },
}
OPTIONS: dict[str, Option] = {
    option.key: option for groups in SECTIONS.values() for options in groups.values() for option in options}

# Ready presets change only what they list and leave the rest as it was.
BUILTIN_PRESETS: dict[str, dict[str, Any]] = {
    "clean": {"guard.on": False, "light.on": False, "echo.on": False} | {
        option.key: option.default for options in SECTIONS["picture"].values() for option in options},
    "workday": {"guard.on": True, "guard.style": "room", "light.on": False, "echo.on": False, "picture.gamma": 1.1,
                     "picture.sharpen": 0.3, "picture.follow": False, "picture.zoom": 1.0, "guard.alert": True},
    "evening": {"light.on": True, "light.show": False, "light.blend": 1.0, "guard.on": True, "picture.warmth": 0.1},
    "stream": {"guard.on": True, "picture.follow": True, "picture.zoom": 1.25, "picture.contrast": 1.08,
              "picture.saturation": 1.12, "picture.vignette": 0.25, "light.on": False, "echo.on": False},
    "concert": {"guard.on": False, "loop.layout": "choir", "loop.pulse": 0.45, "loop.look": "normal", "loop.dim": 0.14,
                "echo.on": False, "picture.vignette": 0.35},
    "dance": {"echo.on": True, "echo.copies": 7, "echo.delay": 140, "echo.look": "duotone", "echo.rainbow": True,
              "guard.on": False, "picture.contrast": 1.1},
    "noir": {"picture.saturation": 0.0, "picture.contrast": 1.3, "picture.vignette": 0.6, "picture.grain": 0.45,
             "picture.bars": 0.1, "echo.on": False},
}


class Options:
    """The current values. Read them from any thread: opt["guard.on"]."""

    def __init__(self) -> None:
        self._values = {key: option.default for key, option in OPTIONS.items()}
        self._extra: dict[str, Any] = {}         # data that does not fit in a control: zones, the chosen light
        self.stored: set[str] = set()            # what the file had: the rest followed the defaults of that version
        self._lock = threading.Lock()
        self.on_change: Callable[[str], None] = lambda key: None

    def __getitem__(self, key: str) -> Any:
        return self._values[key]

    def set(self, key: str, value: Any) -> None:
        value = OPTIONS[key].clean(value)
        if self._values[key] != value:
            self._values[key] = value
            self.on_change(key)

    def extra(self, key: str, default: Any = None) -> Any:
        return self._extra.get(key, default)

    def set_extra(self, key: str, value: Any) -> None:
        self._extra[key] = value
        self.on_change(key)

    def reset(self, section: str) -> None:
        for key in OPTIONS:
            if key.startswith(section + "."):
                self.set(key, OPTIONS[key].default)

    def changed(self) -> dict[str, Any]:
        """Only what differs from the defaults."""
        return {key: value for key, value in self._values.items() if value != OPTIONS[key].default}

    def apply(self, data: dict[str, Any]) -> list[Text]:
        """Applies a set of values. Skips the unknown and the wrong, and explains the latter."""
        problems = []
        for key, value in data.items():
            if key not in OPTIONS:
                continue
            try:
                self.set(key, value)
            except ValueError as error:
                problems.append(error.args[0])
        return problems

    def load(self, path: Path = CONFIG_FILE) -> Text | None:
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            values, extra = data.get("options", {}), data.get("extra", {})
            if not isinstance(values, dict) or not isinstance(extra, dict):
                raise ValueError(Text("value.object"))
        except (OSError, ValueError, AttributeError) as error:
            log.warning("Settings not read: %s", english(error))
            try:
                return Text("notice.settings_broken", file=keep_aside(path).name)
            except OSError:
                return Text("notice.settings_unreadable", file=path.name, reason=why(error))
        self._extra, self.stored = extra, set(values)
        problems = self.apply(values)
        return Text("notice.settings_partly", reason=problems[0]) if problems else None

    def save(self, path: Path = CONFIG_FILE) -> None:
        with self._lock:
            write_json(path, {"options": self.changed(), "extra": self._extra})

    # ── Presets ──

    def presets(self) -> dict[str, bool]:
        """The built-in ones by id, the person's own by name. True means the preset is their own."""
        own = sorted(path.stem for path in PRESETS_DIR.glob("*.json")) if PRESETS_DIR.is_dir() else []
        return dict.fromkeys(BUILTIN_PRESETS, False) | dict.fromkeys(own, True)

    def matches(self, name: str) -> bool:
        """Whether everything the preset sets is so right now."""
        if name in BUILTIN_PRESETS:
            return all(self._values[key] == value for key, value in BUILTIN_PRESETS[name].items())
        try:
            data = json.loads((PRESETS_DIR / f"{name}.json").read_text(encoding="utf-8-sig"))
            saved, extra = data.get("options", {}), data.get("extra", {})
            return extra == self._extra and all(self._values[key] == saved.get(key, option.default)
                                                for key, option in OPTIONS.items() if not key.startswith("system."))
        except (OSError, ValueError, AttributeError):
            return False

    def load_preset(self, name: str) -> Text | None:
        if name in BUILTIN_PRESETS:
            fresh, last = BUILTIN_PRESETS[name], BUILTIN_PRESETS.get(self._extra.get("preset", ""), {})
            for key, value in last.items():      # the bars of Noir must not stay in Stream; what the person has set stays
                if key not in fresh and self._values[key] == value:
                    self.set(key, OPTIONS[key].default)
            self.apply(fresh)
            self.set_extra("preset", name)
            return None
        path = PRESETS_DIR / f"{name}.json"
        for key, option in OPTIONS.items():      # an own preset is the whole state, not an addition
            if not key.startswith("system."):
                self.set(key, option.default)
        return self.load(path)

    def save_preset(self, name: str) -> None:
        name = "".join(c for c in name if c.isalnum() or c in " -_").strip()[:40]
        if not name:
            raise UserError(Text("error.preset_name_needed"))
        if name in BUILTIN_PRESETS or any(name in t.every(f"preset.{preset}") for preset in BUILTIN_PRESETS):
            raise UserError(Text("error.preset_builtin", name=name))
        try:
            self.save(PRESETS_DIR / f"{name}.json")
        except OSError as error:
            raise UserError(Text("error.preset_save", reason=why(error))) from error

    def delete_preset(self, name: str) -> None:
        (PRESETS_DIR / f"{name}.json").unlink(missing_ok=True)


opt = Options()


def preset_label(name: str) -> str:
    return t(f"preset.{name}") if name in BUILTIN_PRESETS else name


def away_caption() -> str:
    """The caption the call sees while the person is away. The untouched one follows the language of the app."""
    text = opt["guard.away_text"].strip()
    return t("caption.be_right_back") if text in t.every("caption.be_right_back") else text


def load_and_apply() -> Text | None:
    """Reads config.json and puts the system values into settings. Call it before importing the other modules."""
    problem = opt.load()
    for key, option in OPTIONS.items():
        if not option.setting:
            continue
        value = opt[key]
        if key == "system.size":
            settings.WIDTH, settings.HEIGHT = (int(part) for part in value.split("x"))
        elif key == "system.fps":
            settings.FPS = int(value)
        else:
            setattr(settings, option.setting, value)
    return problem
