"""Runs in VanishCam.exe before anything else.

MediaPipe imports matplotlib only for its debug plots, which the app never draws. An empty stand-in makes the
installed app about 40 MB smaller and its start faster.
"""

import sys
from types import ModuleType

plots = ModuleType("matplotlib")
plots.pyplot = sys.modules["matplotlib.pyplot"] = ModuleType("matplotlib.pyplot")
sys.modules["matplotlib"] = plots
