"""What only Windows itself can do: hotkeys, the taskbar theme, a window that screen sharing does not show."""

from __future__ import annotations

import ctypes
import threading
import winreg
from collections.abc import Callable
from ctypes import wintypes

from ..base import log

_PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"


def taskbar_is_dark() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _PERSONALIZE) as key:
            return winreg.QueryValueEx(key, "SystemUsesLightTheme")[0] == 0
    except OSError:
        return True


def animations_enabled() -> bool:
    """"Animation effects" in Windows Settings (Accessibility → Visual effects)."""
    value = wintypes.BOOL(True)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(value), 0)     # SPI_GETCLIENTAREAANIMATION
    return bool(value.value)


def letter_of(scan_code: int) -> str:
    """The letter A-Z of a key by its place on the keyboard, whatever language it types in now; "" for other keys."""
    if not scan_code:
        return ""
    key = ctypes.windll.user32.MapVirtualKeyW(scan_code, 1)          # MAPVK_VSC_TO_VK
    return chr(key) if 65 <= key <= 90 else ""


def hide_from_capture(window_id: int) -> bool:
    """Only the owner sees the window: it is not in screen sharing or screenshots. Needs Windows 10 2004 or newer."""
    return bool(ctypes.windll.user32.SetWindowDisplayAffinity(wintypes.HWND(window_id), 0x11))


def keep_window_manners(window_id: int) -> None:
    """We draw the window buttons ourselves, but Windows must know that the window can be minimised and maximised.

    Without these style bits snapping to the edges, Win + arrows and the window menu do not work.
    """
    user32 = ctypes.windll.user32
    window = wintypes.HWND(window_id)
    style = user32.GetWindowLongW(window, -16)                       # GWL_STYLE
    wanted = style | 0x00010000 | 0x00020000 | 0x00080000 | 0x00040000    # MAXIMIZEBOX, MINIMIZEBOX, SYSMENU, THICKFRAME
    if wanted != style:
        user32.SetWindowLongW(window, -16, ctypes.c_long(wanted))
        user32.SetWindowPos(window, None, 0, 0, 0, 0, 0x0037)        # only read the frame again, without moving or focusing


class HotkeyThread(threading.Thread):
    """RegisterHotKey works over any window and does not watch the rest of the keyboard."""

    _MODIFIERS = 0x0001 | 0x0002 | 0x4000        # Alt + Ctrl, no auto-repeat
    _WM_HOTKEY, _WM_QUIT = 0x0312, 0x0012

    def __init__(self, actions: dict[str, tuple[str, Callable[[], None]]], on_ready: Callable[[list[str]], None]) -> None:
        """actions: name -> (letter, action). on_ready gets the names whose shortcuts are already taken."""
        super().__init__(name="hotkeys", daemon=True)
        self._actions = list(actions.items())
        self._on_ready = on_ready
        self._thread_id = 0
        self._ready = threading.Event()

    def run(self) -> None:
        user32 = ctypes.windll.user32
        self._thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
        message = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)  # creates the message queue of the thread
        self._ready.set()
        self._on_ready([key for number, (key, (letter, _action)) in enumerate(self._actions, start=1)
                        if letter and not user32.RegisterHotKey(None, number, self._MODIFIERS, ord(letter.upper()))])
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == self._WM_HOTKEY:
                try:
                    self._actions[message.wParam - 1][1][1]()
                except Exception:
                    log.exception("Hotkey failed")
        for number in range(1, len(self._actions) + 1):
            user32.UnregisterHotKey(None, number)

    def stop(self) -> None:
        if self._ready.wait(1.0):
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, self._WM_QUIT, 0, 0)
            self.join(1.0)
