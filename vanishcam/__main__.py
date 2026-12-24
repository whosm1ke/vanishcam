"""Start the app: python -m vanishcam. See --help for the options."""

import argparse
import os
import sys

os.environ.setdefault("GLOG_minloglevel", "2")   # keeps MediaPipe's internal messages out of the console


def run() -> int:
    from . import __version__
    from .base import system_message
    from .gui.prefs import Prefs
    from .i18n import t

    parser = argparse.ArgumentParser(prog="vanishcam", description="A vanishing effect for your webcam in video calls.")
    parser.add_argument("--tray", action="store_true", help="start hidden in the system tray")
    parser.add_argument("--check", action="store_true", help="check the setup without turning the webcam on")
    parser.add_argument("--version", action="version", version=__version__)

    t.language = Prefs()["language"]
    try:
        from . import simulation

        simulation.add_arguments(parser)
        options = parser.parse_args()
        from .options import load_and_apply

        problem = load_and_apply()               # the other modules need the frame size and the keys at import
        from .app import main
    except ImportError as error:
        system_message(t("error.library", error=error, command=f'"{sys.executable}" -m pip install .',
                         url="https://aka.ms/vs/17/release/vc_redist.x64.exe"))
        return 1
    return main(problem, tray=options.tray, check=options.check, simulated=simulation.configure(options))


if __name__ == "__main__":
    sys.exit(run())
