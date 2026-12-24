"""The app icon and the tray icons. Open is a circle, closed is a plate: the shapes differ, not only the colour."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_TRAY = {
    "open": '<circle cx="8" cy="8" r="6.25" stroke="{c}" stroke-width="1.5" fill="none"/><circle cx="8" cy="8" r="2.5" fill="{c}"/>',
    "closed": '<path d="M3 2h10a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zM4 5v6h1.5V5zM7.25 5v6h1.5V5z'
              'M10.5 5v6H12V5z" fill="{c}" fill-rule="evenodd"/>',
    "moving": '<path d="M8 1.75a6.25 6.25 0 0 0 0 12.5" stroke="{c}" stroke-width="1.5" fill="none"/>'
              '<path d="M8 5.5a2.5 2.5 0 0 0 0 5z" fill="{c}"/><rect x="8" y="2" width="7" height="12" rx="1.5" fill="{c}"/>',
    "problem": '<path d="M9.5 13.9A6.25 6.25 0 1 1 14.2 8" stroke="{c}" stroke-width="1.5" fill="none"/>'
               '<path d="M12.5 9.5v3M12.5 14.4v.1" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
               '<circle cx="8" cy="8" r="2" fill="{c}"/>',
}
_SMALL = ('<rect x="3" y="3" width="58" height="58" rx="13" fill="#DCE0D9" stroke="#6F796D" stroke-width="4"/>'
          '<circle cx="31" cy="32" r="22" fill="#1B2620"/><circle cx="31" cy="32" r="8" fill="#DCE0D9"/>'
          '<rect x="32" y="6" width="26" height="52" rx="6" fill="#2F5744"/>')
_MIDDLE = ('<rect x="2" y="3" width="60" height="59" rx="13" fill="#A9B1A6"/><rect x="2" y="2" width="60" height="57" rx="13" fill="#DCE0D9"/>'
           '<rect x="3" y="3" width="58" height="58" rx="12" fill="none" stroke="#7C867A" stroke-width="2.4"/>'
           '<circle cx="30" cy="31" r="22" fill="#9A7433"/><circle cx="30" cy="31" r="19" fill="#1B2620"/>'
           '<circle cx="30" cy="31" r="8" fill="#3E6A54"/><rect x="32" y="6" width="26" height="50" rx="6" fill="#22392E"/>'
           '<path d="M41 18v26M49 18v26" stroke="#7D9A8A" stroke-width="4" stroke-linecap="round"/>')
_LARGE = ('<rect x="2" y="4" width="60" height="58" rx="13" fill="#A9B1A6"/><rect x="2" y="2" width="60" height="58" rx="13" fill="#DCE0D9"/>'
          '<rect x="2.6" y="2.6" width="58.8" height="58.8" rx="12.4" fill="none" stroke="#7C867A" stroke-width="1.2"/>'
          '<rect x="6" y="6" width="52" height="50" rx="9.5" fill="#BEC5BB"/>'
          '<circle cx="29" cy="31" r="20" fill="#9A7433"/><circle cx="29" cy="31" r="18" fill="#1B2620"/>'
          '<circle cx="29" cy="31" r="12.5" fill="#0F1613" stroke="#3B4A41" stroke-width=".8"/>'
          '<circle cx="29" cy="31" r="7.5" fill="#2C4A3B"/><circle cx="29" cy="31" r="3.5" fill="#0A0F0D"/>'
          '<path d="M17.5 25a13 13 0 0 1 6.5-6.5" stroke="#EEF0EB" stroke-width="1.7" stroke-linecap="round" fill="none"/>'
          '<rect x="31" y="9" width="25" height="46" rx="6.5" fill="#101C16" opacity=".35"/>'
          '<rect x="31" y="8" width="25" height="46" rx="6.5" fill="#22392E"/>'
          '<path d="M38 19v24M43.5 19v24M49 19v24" stroke="#5F7A6B" stroke-width="1.8" stroke-linecap="round"/>')


# Line icons of the window on a grid of 16.
_LINES = {
    "back": "M10 3L5 8l5 5",
    "next": "M6 3l5 5-5 5",
    "down": "M4 6l4 4 4-4",
    "ok": "M3 8.5l3.3 3.3L13 5",
    "no": "M4 4l8 8M12 4l-8 8",
    "warn": "M8 2.2L14.6 13.5H1.4zM8 6.5v3.2M8 11.6v.1",
    "play": "M5 3l8 5-8 5z",
    "stop": "M4 4h8v8H4z",
    "plus": "M8 3v10M3 8h10",
    "search": "M7 2.5a4.5 4.5 0 1 1 0 9 4.5 4.5 0 0 1 0-9zM10.5 10.5L14 14",
    "small": "M9.5 2v4.5H14M14 2L9.5 6.5M6.5 14V9.5H2M2 14l4.5-4.5",
    "big": "M9.5 2H14v4.5M14 2L9.5 6.5M6.5 14H2V9.5M2 14l4.5-4.5",
    "wait": "M8 2a6 6 0 1 1-6 6",
    "lock": "M3.5 7.5h9v6h-9zM5.5 7.5V5a2.5 2.5 0 0 1 5 0v2.5",
    "camera": "M2 5h8.5v7H2zM10.5 8l3.5-2.3v5.6L10.5 9",
    "download": "M8 2v7.5M5 6.5l3 3 3-3M3 11v2.5h10V11",
    "bin": "M3.5 4.5h9M6.5 4.5V3h3v1.5M4.5 4.5l.6 8.5h5.8l.6-8.5",
}
_FILLED = ("play", "stop")
_LENS = ('<circle cx="54" cy="54" r="53" fill="{rim}"/><circle cx="54" cy="54" r="48" fill="#1B2620"/>'
         '<circle cx="54" cy="54" r="34" fill="#0F1613" stroke="#3B4A41" stroke-width="2"/><circle cx="54" cy="54" r="20" fill="#2C4A3B"/>'
         '<circle cx="54" cy="54" r="9" fill="#0A0F0D"/><path d="M34 40a24 24 0 0 1 14-11" stroke="#DCE0D9" stroke-width="4" '
         'stroke-linecap="round" fill="none"/>')


def line_image(name: str, color: str, stroke: str, size: int) -> QImage:
    fill = color if name in _FILLED else "none"
    return _draw(f'<path d="{_LINES[name]}" fill="{fill}" stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" '
                 'stroke-linejoin="round"/>', 16, size).toImage()


def lens_image(rim: str, cross: str, size: int) -> QImage:
    """The lens. cross: colour of the "no picture" line, or empty."""
    line = f'<path d="M14 14l80 80" stroke="{cross}" stroke-width="9" stroke-linecap="round"/>' if cross else ""
    return _draw(_LENS.replace("{rim}", rim) + line, 108, size).toImage()


def _draw(body: str, box: int, size: int) -> QPixmap:
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {box} {box}">{body}</svg>'.encode())).render(
        painter, QRectF(0, 0, size, size))
    painter.end()
    return QPixmap.fromImage(image)


def app_pixmap(size: int) -> QPixmap:
    return _draw(_SMALL if size <= 20 else _MIDDLE if size <= 40 else _LARGE, 64, size)


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        icon.addPixmap(app_pixmap(size))
    return icon


def tray_icon(state: str, dark_taskbar: bool) -> QIcon:
    icon = QIcon()
    color = "#EDF1F2" if dark_taskbar else "#1C2224"
    for size in (16, 20, 24, 32, 40, 48):
        icon.addPixmap(_draw(_TRAY[state].replace("{c}", color), 16, size))
    return icon
