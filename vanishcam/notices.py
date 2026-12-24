"""Short messages in the window: one at a time, none is lost because another one came right after it."""

from __future__ import annotations

from collections import deque

from .i18n import Text

SHORT, LONG = 2.5, 5.0           # s; how long a notice stays when another one is waiting, and when none is


class NoticeQueue:
    def __init__(self) -> None:
        self.current: Text | None = None
        self._since = 0.0
        self._waiting: deque[Text] = deque(maxlen=6)

    def add(self, text: Text, now: float) -> None:
        """The same kind of notice replaces the shown one: switching lights quickly shows the last of them."""
        if self.current is None or text.key == self.current.key or not self._waiting and now - self._since >= SHORT:
            self.current, self._since = text, now
        elif all(str(text) != str(other) for other in self._waiting):
            self._waiting.append(text)

    def tick(self, now: float) -> None:
        age = now - self._since
        if self._waiting and age >= SHORT:
            self.current, self._since = self._waiting.popleft(), now
        elif self.current is not None and age >= LONG:
            self.current = None
