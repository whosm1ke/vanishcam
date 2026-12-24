"""The basics everyone shares: folders, the log, messages, safe file writing. Does not depend on settings."""

from __future__ import annotations

import ctypes
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any

from .i18n import Text

APP_NAME = "VanishCam"
PACKED = bool(getattr(sys, "frozen", False))    # True in the installed app, which carries Python inside


def _folder(variable: str) -> Path:
    """A folder of the app inside %APPDATA% or %LOCALAPPDATA%. VANISHCAM_HOME moves everything elsewhere, for tests."""
    if home := os.environ.get("VANISHCAM_HOME"):
        return Path(home) / variable.lower()
    return Path(os.environ.get(variable) or Path.home()) / APP_NAME


DATA_DIR = _folder("APPDATA")                    # what the person made: settings, gestures, effects, lights
CACHE_DIR = _folder("LOCALAPPDATA")              # what the app can make again: models, sounds, the log
MODELS_DIR = CACHE_DIR / "models"
SOUNDS_DIR = CACHE_DIR / "sounds"
LOG_FILE = CACHE_DIR / "vanishcam.log"
EFFECTS_DIR = DATA_DIR / "effects"
LIGHTS_DIR = DATA_DIR / "lights"
PRESETS_DIR = DATA_DIR / "presets"
CONFIG_FILE = DATA_DIR / "config.json"
PROFILE_FILE = DATA_DIR / "profile.json"
FACES_FILE = DATA_DIR / "faces.json"
UI_FILE = DATA_DIR / "ui.json"
log = logging.getLogger(APP_NAME)


def command(*arguments: str) -> list[str]:
    """What starts this app: VanishCam.exe when it is installed, Python without a console when it runs from the code."""
    if PACKED:
        return [sys.executable, *arguments]
    return [str(Path(sys.executable).with_name("pythonw.exe")), "-m", "vanishcam", *arguments]


def system_message(text: str, error: bool = True) -> None:
    """A message box that needs no third-party library."""
    icon = 0x10 if error else 0x40
    ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, icon | 0x40000)  # MB_TOPMOST


class UserError(Exception):
    """An error with a translated explanation for the person. code tells the interface which screen to show."""

    def __init__(self, text: Text, code: str = "") -> None:
        super().__init__(text)
        self.code = code


def keep_aside(path: Path) -> Path:
    """Renames a damaged file, so that the next save does not destroy what can still be read by a person."""
    spare = path.with_name(f"{path.stem}.broken-{time.strftime('%Y%m%d-%H%M%S')}{path.suffix}")
    path.replace(spare)
    return spare


def write_json(path: Path, data: Any) -> None:
    """Writes the whole file or leaves the old one alone: a crash in the middle spoils nothing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    partial.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(partial, path)
