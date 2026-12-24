"""The look of the app: theme, language, indicator, window place.

Kept apart from the video options, so presets do not change it.
"""

from __future__ import annotations

import json
import subprocess
import winreg
from pathlib import Path
from typing import Any

from ..base import APP_NAME, PACKED, UI_FILE, command, log, write_json

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

CHOICES = {
    "theme": ("system", "light", "dark"),
    "language": ("en", "uk"),
    "indicator": ("never", "hidden", "always"),
    "close": ("tray", "quit"),
    "motion": ("system", "less"),
}
# told: how many times each hint was shown; section: the last opened page of the settings; edition: which defaults were applied.
_PLAIN: dict[str, Any] = {"setup_done": False, "camera": "", "compact": False, "indicator_at": None, "indicator_small": False,
                          "told": {}, "section": "look", "edition": 0}


class Prefs:
    def __init__(self, path: Path = UI_FILE) -> None:
        self._path = path
        self._values: dict[str, Any] = {key: choices[0] for key, choices in CHOICES.items()} | dict(_PLAIN)
        self._values["indicator"] = "hidden"
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {}
            for key, value in data.items():
                if key in CHOICES and value in CHOICES[key] or key in _PLAIN and (
                        _PLAIN[key] is None or type(value) is type(_PLAIN[key])):
                    self._values[key] = value
        except (OSError, ValueError, AttributeError) as error:
            log.warning("Look not read: %s", error)

    def __getitem__(self, key: str) -> Any:
        return self._values[key]

    def __setitem__(self, key: str, value: Any) -> None:
        if self._values[key] == value:
            return
        self._values[key] = value
        try:
            write_json(self._path, self._values)
        except OSError as error:
            log.warning("Look not saved: %s", error)


# ── Starting with Windows ──


def autostart() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            return bool(winreg.QueryValueEx(key, APP_NAME)[0])
    except OSError:
        return False


def set_autostart(on: bool) -> None:
    """A value in the Run key of the current user: no administrator rights needed."""
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
        if on:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(command("--tray")))
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass


def renew_autostart() -> None:
    """The installed app takes over a startup entry left by a copy that ran from the code or from another folder."""
    if not PACKED or not autostart():
        return
    try:
        set_autostart(True)
    except OSError as error:
        log.warning("Startup entry not renewed: %s", error)
