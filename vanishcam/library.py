"""A library of parameter sets: built-in ones from the code, own ones from *.json files."""

from __future__ import annotations

import json
import random
import re
import threading
from collections.abc import Callable, Sequence
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from .base import UserError, log, write_json
from .i18n import Text, english, t, why

RANDOM = "random"                # instead of an id: a different one each time
OWN_PREFIX = "own/"


class Library[T]:
    """All sets together. Safe to read from any thread.

    T is Effect or LightLook: an immutable dataclass with the fields id and name.
    """

    def __init__(self, folder: Path, builtin: Sequence[T], parse: Callable[[Any, str, str], T], kind: str) -> None:
        self.folder = folder
        self._builtin = {item.id: item for item in builtin}
        self._parse = parse
        self._kind = kind        # effect or light: the keys of the names start with this word
        self._own: dict[str, T] = {}
        self._last_random = ""
        self._lock = threading.Lock()

    def load(self) -> list[Text]:
        """Reads the folder again. Returns explanations for the files that could not be read."""
        own, problems = {}, []
        for path in sorted(self.folder.glob("*.json")) if self.folder.is_dir() else []:
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
                own[OWN_PREFIX + path.stem] = self._parse(data, OWN_PREFIX + path.stem, path.stem)
            except (OSError, ValueError, TypeError) as error:
                log.warning("%s %s: %s", self._kind, path.name, english(error))
                problems.append(Text("notice.file_skipped", file=path.name, reason=why(error)))
        with self._lock:
            self._own = own
        return problems

    def all(self) -> list[T]:
        with self._lock:
            return [*self._builtin.values(), *sorted(self._own.values(), key=lambda item: item.name.lower())]

    def label(self, item: T) -> str:
        """The name for people: they named their own ones, the built-in ones come from the locale files."""
        return item.name or t(f"{self._kind}.{item.id}")

    def get(self, item_id: str) -> T:
        """A set by its id. For RANDOM a different one each time, for a deleted one the first built-in."""
        if item_id == RANDOM:
            chosen = random.choice([item for item in self.all() if item.id != self._last_random])
            self._last_random = chosen.id
            return chosen
        with self._lock:
            return self._own.get(item_id) or self._builtin.get(item_id) or next(iter(self._builtin.values()))

    def exists(self, item_id: str) -> bool:
        return item_id == RANDOM or item_id in {item.id for item in self.all()}

    def _builtin_names(self) -> set[str]:
        return {text.lower() for key in self._builtin for text in t.every(f"{self._kind}.{key}")}

    def save(self, item: T) -> T:
        """Writes an own set. Does not change a built-in one: saves a copy under a new id."""
        name = item.name.strip()
        if not name:
            raise UserError(Text("error.name_needed"))
        if not item.id.startswith(OWN_PREFIX) and name.lower() in self._builtin_names():
            raise UserError(Text("error.name_builtin", name=name))
        if any(other.name.lower() == name.lower() and other.id != item.id for other in self.all()):
            raise UserError(Text(f"error.{self._kind}_exists", name=name))
        if item.id.startswith(OWN_PREFIX):
            stem = item.id.removeprefix(OWN_PREFIX)
        else:
            base = re.sub(r"[^\w\- ]", "", name).strip()[:40] or "new"
            stem, number = base, 2
            while (self.folder / f"{stem}.json").exists():
                stem, number = f"{base} {number}", number + 1
        saved = replace(item, id=OWN_PREFIX + stem, name=name)
        data = asdict(saved)
        del data["id"]
        try:
            write_json(self.folder / f"{stem}.json", data)
        except OSError as error:
            raise UserError(Text("error.save", reason=why(error))) from error
        with self._lock:
            self._own[saved.id] = saved
        return saved

    def delete(self, item: T) -> None:
        if not item.id.startswith(OWN_PREFIX):
            raise UserError(Text("error.builtin_stays"))
        try:
            (self.folder / f"{item.id.removeprefix(OWN_PREFIX)}.json").unlink(missing_ok=True)
        except OSError as error:
            raise UserError(Text("error.delete", reason=why(error))) from error
        with self._lock:
            self._own.pop(item.id, None)
