# The recipe for PyInstaller: a folder with VanishCam.exe and everything it needs, Python included.
# Run packaging/build.py, which also makes the icon, the licences and the installer.
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_dynamic_libs

ROOT = Path(SPECPATH).parent
WORK = Path(os.environ["VANISHCAM_BUILD"])

analysis = Analysis(
    [str(ROOT / "packaging" / "start.py")],
    pathex=[str(ROOT)],
    binaries=collect_dynamic_libs("mediapipe"),
    datas=[(str(ROOT / "vanishcam" / folder), f"vanishcam/{folder}")
           for folder in ("locales", "gui/qml", "gui/fonts", "gui/scene")],
    hiddenimports=["glcontext.wgl"],
    runtime_hooks=[str(ROOT / "packaging" / "no_matplotlib.py")],
    excludes=["matplotlib", "mpl_toolkits", "fontTools", "kiwisolver", "contourpy", "dateutil", "sympy", "mpmath",
              "tkinter", "unittest", "pydoc", "pytest", "PIL._avif", "PIL._webp", "PIL._imagingcms", "PIL.ImageCms"],
)

# Parts of the libraries that the app never loads: checked by the list of modules of the running app.
# "VanishCam.exe --check" opens every file of the interface, so it notices if too much is taken away.
UNUSED = (
    "opencv_videoio_ffmpeg",                     # Windows itself reads video files; webcams never needed it
    "onnxruntime/capi/onnxruntime.dll",          # for programs in C; Python has its own copy inside the .pyd
    "opengl32sw.dll",                            # a software OpenGL, too slow for the effects anyway
    "libcrypto-3-x64", "libssl-3-x64", "plugins/tls", "plugins/networkinformation",     # the app does not use Qt's network
    "portaudioarm64", "portaudio32bit", "-asio.dll",
    "plugins/platforms/qdirect2d", "plugins/platforms/qminimal", "plugins/generic", "plugins/qmltooling",
    "plugins/sqldrivers", "plugins/platforminputcontexts",
    *(f"plugins/imageformats/{kind}" for kind in ("qtiff", "qwebp", "qjpeg", "qgif", "qicns", "qtga", "qwbmp", "qpdf")),
    *(f"PySide6/qml/{folder}" for folder in ("QtTest", "Qt/labs/assetdownloader", "Qt/labs/animation", "Qt/labs/platform",
                                             "Qt/labs/qmlmodels", "Qt/labs/settings", "Qt/labs/sharedimage",
                                             "Qt/labs/StyleKit", "Qt/labs/wavefrontmesh", "QtNetwork")),
    *(f"PySide6/qml/QtQuick/{folder}" for folder in ("VirtualKeyboard", "Particles", "LocalStorage", "Timeline", "tooling",
                                                     "VectorImage", "Shapes/DesignHelpers", "NativeStyle", "Pdf", "Scene2D",
                                                     "Scene3D")),
    *(f"Controls/{style}" for style in ("Fusion", "Material", "Universal", "Imagine", "FluentWinUI3", "Windows", "designer")),
    *(f"Qt6QuickControls2{style}" for style in ("Fusion", "Material", "Universal", "Imagine", "FluentWinUI3", "Windows")),
    *(f"PySide6/Qt6{name}" for name in ("Test", "QuickTest", "Designer", "Sql", "LabsStyleKit", "LabsPlatform", "LabsAnimation",
                                        "LabsQmlModels", "LabsSettings", "LabsSharedImage", "LabsWavefrontMesh",
                                        "QuickParticles", "QuickTimeline", "QuickVectorImage", "QuickNativeStyle", "Pdf",
                                        "QuickShapesDesignHelpers", "QmlNetwork", "QmlLocalStorage", "QmlXmlListModel",
                                        "VirtualKeyboard", "QuickVirtualKeyboard")),
)


def used(entry) -> bool:
    name = entry[0].replace("\\", "/")
    if "PySide6/translations/" in name:
        return name.endswith(("_en.qm", "_uk.qm"))
    return not any(part in name for part in UNUSED)


analysis.binaries = [entry for entry in analysis.binaries if used(entry)]
analysis.datas = [entry for entry in analysis.datas if used(entry)]

exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name="VanishCam",
    console=False,
    icon=str(WORK / "VanishCam.ico"),
    version=str(WORK / "version.txt"),
    upx=False,                                   # packed files look suspicious to antiviruses
)
COLLECT(exe, analysis.binaries, analysis.datas, name="VanishCam", upx=False)
