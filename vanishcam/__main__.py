"""Start the app: python -m vanishcam. See --help for the options."""

import argparse
import ctypes
import io
import os
import sys

os.environ.setdefault("GLOG_minloglevel", "2")   # keeps MediaPipe's internal messages out of the console


def find_console() -> io.StringIO | None:
    """The installed app has no console. The answer goes to the terminal it was typed in, or is returned for a message."""
    if sys.stdout is not None:
        return None
    if ctypes.windll.kernel32.AttachConsole(-1):
        sys.stdout = sys.stderr = open("CONOUT$", "w", encoding="utf-8")
        print()
        return None
    sys.stdout = sys.stderr = answer = io.StringIO()
    return answer


def run() -> int:
    if not {"--check", "--help", "-h", "--version"} & set(sys.argv[1:]):
        return start()
    answer = find_console()
    try:
        return start()
    finally:
        if answer is not None:
            from .base import system_message

            sys.stdout = sys.stderr = None
            system_message(answer.getvalue().strip(), error=False)


def start() -> int:
    from . import __version__
    from .base import PACKED, system_message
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
        url = "https://aka.ms/vs/17/release/vc_redist.x64.exe"
        system_message(t("error.library_packed", error=error, url=url) if PACKED else
                       t("error.library", error=error, command=f'"{sys.executable}" -m pip install .', url=url))
        return 1
    return main(problem, tray=options.tray, check=options.check, simulated=simulation.configure(options))


if __name__ == "__main__":
    sys.exit(run())
