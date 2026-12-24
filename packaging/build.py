"""Makes VanishCam.exe and its installer.

    python -m pip install -c constraints.txt ".[pack]"
    python -m pip uninstall -y opencv-contrib-python
    python -m pip install --no-deps opencv-python==5.1.0.95
    python packaging/build.py                          # dist/VanishCam/VanishCam.exe
    python packaging/build.py --installer ISCC.exe     # and dist/VanishCam-<version>-setup.exe

MediaPipe asks pip for the extended build of OpenCV, but the app needs only the plain one, and it is much smaller.
Use a separate environment for this. ISCC.exe is the compiler of Inno Setup 6 or 7: https://jrsoftware.org/isdl.php
"""

from __future__ import annotations

import argparse
import os
import shutil
import struct
import subprocess
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "build"
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT))

# Libraries that travel inside the app. Their licences ask to be delivered together with them.
LIBRARIES = ("absl-py", "cffi", "cv2_enumerate_cameras", "flatbuffers", "glcontext", "mediapipe", "moderngl", "numpy",
             "onnxruntime-directml", "opencv-python", "packaging", "pillow", "protobuf", "pycparser",
             "PySide6_Essentials", "shiboken6", "sounddevice")

VERSION = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),
  kids=[
    StringFileInfo([StringTable("040904B0", [
      StringStruct("CompanyName", "Michael Chernysh"),
      StringStruct("FileDescription", "VanishCam"),
      StringStruct("FileVersion", "{version}"),
      StringStruct("InternalName", "VanishCam"),
      StringStruct("LegalCopyright", "Copyright (c) 2026 Michael Chernysh. MIT licence."),
      StringStruct("OriginalFilename", "VanishCam.exe"),
      StringStruct("ProductName", "VanishCam"),
      StringStruct("ProductVersion", "{version}")])]),
    VarFileInfo([VarStruct("Translation", [1033, 1200])]),
  ])
"""


def make_icon(path: Path) -> None:
    """An .ico with a picture for every size Windows asks for. Each one is drawn anew, not shrunk."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtWidgets import QApplication

    from vanishcam.gui.icons import app_pixmap

    keep = QApplication.instance() or QApplication([])
    sizes, pictures = (16, 20, 24, 32, 40, 48, 64, 128, 256), []
    for size in sizes:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        app_pixmap(size).toImage().scaled(size, size).save(buffer, "PNG")
        pictures.append(bytes(buffer.data()))
    start = 6 + 16 * len(sizes)
    with path.open("wb") as file:
        file.write(struct.pack("<3H", 0, 1, len(sizes)))
        for size, picture in zip(sizes, pictures, strict=True):
            file.write(struct.pack("<4B2H2I", size % 256, size % 256, 0, 0, 1, 32, len(picture), start))
            start += len(picture)
        file.writelines(pictures)
    del keep


def gather_licences(folder: Path) -> None:
    """The licence of the app and of everything inside it."""
    folder.mkdir()
    shutil.copy(ROOT / "LICENSE", folder / "VanishCam.txt")
    shutil.copy(ROOT / "THIRD_PARTY_LICENSES.md", folder / "Third-party licences.md")
    shutil.copy(ROOT / "vanishcam" / "gui" / "fonts" / "OFL.txt", folder / "Geologica font.txt")
    shutil.copytree(ROOT / "packaging" / "licences", folder, dirs_exist_ok=True)
    python = Path(sys.base_prefix) / "LICENSE.txt"
    shutil.copy(python, folder / "Python.txt")
    for library in LIBRARIES:
        found = metadata.distribution(library)
        texts = [file for file in found.files or ()
                 if any(word in file.name.lower() for word in ("license", "licence", "notice", "copying"))
                 and file.suffix.lower() in ("", ".txt", ".md", ".rst")]
        for number, file in enumerate(texts):
            source = Path(str(found.locate_file(file)))
            if source.is_file():
                target = folder / library / (file.name if number == 0 else f"{number}-{file.name}")
                target.parent.mkdir(exist_ok=True)
                shutil.copy(source, target)
        if not texts:
            licence = found.metadata.get("License-Expression") or found.metadata.get("License")
            (folder / f"{library}.txt").write_text(f"{library} {found.version}\nLicence: {licence}\n", encoding="utf-8")


def main() -> None:
    from vanishcam import __version__

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--installer", type=Path, metavar="ISCC", help="also make the installer with this ISCC.exe")
    options = parser.parse_args()

    import cv2

    if hasattr(cv2, "ximgproc"):
        parser.error("this environment has the extended build of OpenCV. See the commands in --help")
    WORK.mkdir(exist_ok=True)
    shutil.rmtree(DIST / "VanishCam", ignore_errors=True)
    make_icon(WORK / "VanishCam.ico")
    numbers = (*(int(part) for part in __version__.split(".")), 0)
    (WORK / "version.txt").write_text(VERSION.format(numbers=numbers, version=__version__), encoding="utf-8")

    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN", "--distpath", str(DIST),
                    "--workpath", str(WORK), str(ROOT / "packaging" / "vanishcam.spec")],
                   check=True, env=os.environ | {"VANISHCAM_BUILD": str(WORK)})
    gather_licences(DIST / "VanishCam" / "licences")
    size = sum(file.stat().st_size for file in (DIST / "VanishCam").rglob("*") if file.is_file())
    print(f"dist/VanishCam: {size / 1e6:.0f} MB")

    if options.installer:
        subprocess.run([str(options.installer), "/Qp", f"/DVersion={__version__}", str(ROOT / "packaging" / "installer.iss")],
                       check=True)
        setup = DIST / f"VanishCam-{__version__}-setup.exe"
        print(f"{setup.relative_to(ROOT)}: {setup.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
