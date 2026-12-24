"""Theme.t in QML and t in Python are two implementations of one thing: they must agree on every text."""

import json
import re

from PySide6.QtCore import QCoreApplication
from PySide6.QtQml import QJSEngine

from vanishcam.i18n import LOCALES, Translator


def test_qml_translates_exactly_like_python():
    translator = Translator()
    theme = (LOCALES.parent / "gui" / "qml" / "Theme.qml").read_text(encoding="utf-8")
    functions = re.search(r"    function form\(.*?\n    }\n    function t\(.*?\n    }\n", theme, re.DOTALL)[0]
    del translator.texts["uk"]["common.save"]                # also check the way back to English
    qt = QCoreApplication.instance() or QCoreApplication([])
    engine = QJSEngine(qt)
    script = f"var S = {{language: 'en'}}; var texts = {json.dumps(translator.texts)};\n{functions}"
    assert not engine.evaluate(script).isError()
    for language in ("en", "uk"):
        translator.language = language
        assert engine.evaluate(f"S.language = '{language}'").toString() == language
        for key, text in translator.texts["en"].items():
            for n in (0, 1, 2, 5, 11, 21, 22, 112, 1.5) if isinstance(text, dict) else (3,):
                shown = engine.evaluate(f"t({json.dumps(key)}, {{n: {n}, name: 'X'}})")
                assert shown.toString() == translator(key, n=n, name="X")
