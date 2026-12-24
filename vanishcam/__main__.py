"""Start the app: python -m vanishcam [--tray] [--check].

--tray   start hidden in the system tray
--check  check the setup without turning the webcam on
"""

import os
import sys

os.environ.setdefault("GLOG_minloglevel", "2")   # keeps MediaPipe's internal messages out of the console


def run() -> int:
    from .base import system_message
    from .gui.prefs import Prefs
    from .i18n import t

    t.language = Prefs()["language"]
    try:
        from .options import load_and_apply

        problem = load_and_apply()               # the other modules need the frame size and the keys at import
        from .app import main
    except ImportError as error:
        system_message(t("error.library", error=error, command=f'"{sys.executable}" -m pip install .',
                         url="https://aka.ms/vs/17/release/vc_redist.x64.exe"))
        return 1
    return main(problem)


if __name__ == "__main__":
    sys.exit(run())
