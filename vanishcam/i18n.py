"""Texts for people: every one lives in locales/*.json under a key, the code knows only keys.

A text can hold variables, "Camera {name} is gone", and can be a set of plural forms chosen by the variable n:
{"one": "{n} layer", "other": "{n} layers"}. A text that is missing in the chosen language is shown in English.
This module needs only the standard library, so it also works when nothing else could be imported.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

LOCALES = Path(__file__).with_name("locales")
LANGUAGES = {"en": "English", "uk": "Українська"}
DEFAULT = "en"
_VARIABLE = re.compile(r"\{(\w+)\}")
log = logging.getLogger("VanishCam")


def plural_form(language: str, n: float) -> str:
    """The CLDR plural category: 1 камера (one), 2 камери (few), 5 камер (many), 1,5 камери (other)."""
    if n != int(n):
        return "other"
    n = abs(int(n))
    if language == "uk":
        if n % 10 == 1 and n % 100 != 11:
            return "one"
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            return "few"
        return "many"
    return "one" if n == 1 else "other"


class Translator:
    """Call it with a key: t("notice.camera_lost", name="HD Webcam"). Safe to use from any thread."""

    def __init__(self, folder: Path = LOCALES) -> None:
        self.texts: dict[str, dict[str, str | dict[str, str]]] = {
            code: json.loads((folder / f"{code}.json").read_text(encoding="utf-8")) for code in LANGUAGES}
        self.language = DEFAULT

    def __call__(self, key: str, /, **values: Any) -> str:
        return self.translate(self.language, key, values)

    def translate(self, wanted: str, key: str, values: dict[str, Any]) -> str:
        for language in (wanted, DEFAULT):
            text = self.texts[language].get(key)
            if isinstance(text, dict):
                text = text.get(plural_form(language, values.get("n", 0))) or text.get("other")
            if text:
                return _VARIABLE.sub(lambda found: str(values.get(found[1], found[0])), text)
        log.warning("No text for the key %s", key)
        return key

    def has(self, key: str) -> bool:
        return key in self.texts[DEFAULT]

    def every(self, key: str) -> list[str]:
        """The text in all languages: to search in them and to recognise a built-in name."""
        found = [texts[key] for texts in self.texts.values() if key in texts]
        return [form for text in found for form in (text.values() if isinstance(text, dict) else (text,))]


t = Translator()


class Text:
    """A text for people that is translated when it is shown, not when it is made. The log always gets English."""

    def __init__(self, key: str, /, **values: Any) -> None:
        self.key = key
        self.values = values

    def __str__(self) -> str:
        return t(self.key, **self.values)

    @property
    def english(self) -> str:
        return t.translate(DEFAULT, self.key, {name: english(value) for name, value in self.values.items()})


def why(error: BaseException) -> Text | str:
    """The reason a file could not be read, in words that make sense without knowing the code."""
    if error.args and isinstance(error.args[0], Text):
        return error.args[0]
    if isinstance(error, OSError):
        return (error.strerror or str(error)).rstrip(".")
    if isinstance(error, (ValueError, TypeError, KeyError, AttributeError)):
        return Text("reason.damaged_file")
    return (str(error).splitlines() or [type(error).__name__])[0].rstrip(".")


def english(value: Any) -> Any:
    """The same thing for the log: a Text, or an error made with a Text, in English."""
    if isinstance(value, BaseException) and value.args and isinstance(value.args[0], Text):
        value = value.args[0]
    return value.english if isinstance(value, Text) else value
