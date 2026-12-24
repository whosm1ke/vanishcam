"""The locale files match each other and the code: no missing, extra or forgotten texts."""

import json
import re
from collections import Counter

from vanishcam import effects, gestures, light
from vanishcam.app import HOTKEYS
from vanishcam.gui.editors import LOOK_LINES
from vanishcam.gui.prefs import CHOICES
from vanishcam.i18n import LANGUAGES, LOCALES
from vanishcam.options import BUILTIN_PRESETS, OPTIONS, SECTIONS

CODE = LOCALES.parent
FORMS = {"en": {"one", "other"}, "uk": {"one", "few", "many", "other"}}
VARIABLE = re.compile(r"\{(\w+)\}")
TEXTS = {code: json.loads((LOCALES / f"{code}.json").read_text(encoding="utf-8")) for code in LANGUAGES}
SOURCES = {path: path.read_text(encoding="utf-8") for path in [*CODE.rglob("*.py"), *CODE.rglob("*.qml")]}


def forms(text):
    return list(text.values()) if isinstance(text, dict) else [text]


def built_keys() -> set[str]:
    """Keys the code puts together from ids."""
    keys = {f"section.{section}" for section in SECTIONS}
    keys |= {f"group.{section}.{group}" for section, groups in SECTIONS.items() for group in groups}
    for option in OPTIONS.values():
        keys.add(option.label)
        keys |= {option.hint} - {""}
        if not option.key.startswith("system.key_"):         # letters are shown as they are
            keys |= {option.choice_label(value) for value in option.choices}
    keys |= {f"effect.{effect.id}" for effect in effects.EffectLibrary(CODE)._builtin.values()}
    keys |= {f"light.{look.id}" for look in light.LightLibrary(CODE)._builtin.values()}
    keys |= {f"effect_group.{group}" for group in effects.SLIDERS}
    keys |= {f"effect_param.{slider.key}" for sliders in effects.SLIDERS.values() for slider in sliders}
    keys |= {f"light_param.{slider.key}" for slider in light.LOOK_SLIDERS}
    keys |= {f"lamp_param.{slider.key}" for slider in light.LAMP_SLIDERS}
    for kind, values in (("front", effects.FRONTS), ("shape", effects.SHAPES), ("sound", effects.SOUNDS),
                         ("lamp_kind", light.KINDS), ("lamp_place", light.PLACES), ("pose", gestures.BUILTIN_POSES)):
        keys |= {f"{kind}.{value}" for value in values}
    keys |= {f"action.{action.removeprefix('do/')}" for action in gestures.ACTIONS}
    keys |= {f"combo.{combo.id}" for combo in gestures.DEFAULT_COMBOS}
    keys |= {f"{kind}.{name}" for name in BUILTIN_PRESETS for kind in ("preset", "preset_note")}
    keys |= {f"search.{line}" for line in LOOK_LINES}
    keys |= {f"pref.{name}.{value}" for name, values in CHOICES.items() for value in values}
    keys |= {f"option.system.key_{name}" for name in HOTKEYS}
    keys |= {f"depth.{state}" for state in ("off", "detailed", "late", "fast", "too_slow", "no_directml")}
    keys |= {f"reason.{name}" for name in ("timeout", "offline", "unreachable", "certificate", "refused", "disk_full")}
    keys |= {f"error.{kind}_exists" for kind in ("effect", "light")}
    keys |= {f"guard.{who}_{others}" for who in ("you", "away") for others in ("alone", "and_others")}
    keys |= {f"band.status_{state}" for state in ("playing", "paused")}
    keys |= {f"check.{name}" for name in ("cameras", "output", "models", "call_sound", "gestures", "effects", "lights", "depth",
                                          "settings", "window")}
    return keys


def called_keys() -> set[str]:
    """Keys in the direct calls t("..."), Text("...") and Theme.t("...")."""
    return {key for source in SOURCES.values() for key in re.findall(r'(?:\bt|\bText)\(\s*"([^"]+)"', source)}


def written_keys() -> set[str]:
    """Also the keys in lists and conditions. Options have keys of the same shape, they do not count."""
    spaces = {key.split(".")[0] for key in TEXTS["en"]}
    found = {key for source in SOURCES.values() for key in re.findall(r'"([a-z_]+(?:\.[\w-]+)+)"', source)}
    return called_keys() | {key for key in found if key.split(".")[0] in spaces and key not in OPTIONS} - {"light.look"}


def test_same_keys():
    assert set(TEXTS["en"]) == set(TEXTS["uk"])


def test_same_variables():
    """In both languages and in every plural form."""
    different = []
    for key, text in TEXTS["en"].items():
        variables = {frozenset(VARIABLE.findall(form)) for form in [*forms(text), *forms(TEXTS["uk"][key])]}
        if len(variables) != 1:
            different.append(key)
    assert different == []


def test_no_empty_texts():
    texts = [(key, form) for texts in TEXTS.values() for key, text in texts.items() for form in forms(text)]
    assert [key for key, form in texts if not form.strip()] == []


def test_plural_forms_are_complete():
    plural = {key for texts in TEXTS.values() for key, text in texts.items() if isinstance(text, dict)}
    assert plural
    for key in plural:
        for code, texts in TEXTS.items():
            assert isinstance(texts[key], dict), key
            assert set(texts[key]) == FORMS[code], key
            assert all("{n}" in form for form in texts[key].values()), key


def test_all_keys_exist_and_none_is_forgotten():
    used = built_keys() | written_keys()
    assert used - set(TEXTS["en"]) == set(), "the code uses keys without texts"
    assert set(TEXTS["en"]) - used == set(), "texts nobody shows"


def test_variables_given_by_the_code():
    """A call with a literal key names exactly the variables of its text."""
    problems = []
    for path, source in SOURCES.items():
        if path.suffix != ".py":
            continue
        for key, rest in re.findall(r'(?:\bt|\bText)\("([\w.-]+)"((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\)', source):
            given = set(re.findall(r"(?:^|,)\s*(\w+)=", rest))
            wanted = set(VARIABLE.findall(forms(TEXTS["en"][key])[0]))
            if given != wanted:
                problems.append((path.name, key, given, wanted))
    assert problems == []


def test_no_texts_for_people_in_the_code():
    cyrillic = re.compile(r"[а-яіїєґ]", re.IGNORECASE)
    found = {path.name for path, source in SOURCES.items() if cyrillic.search(source)}
    assert found == {"i18n.py"}, "only the name of the language and the plural examples"
    names = {"OBS Virtual Camera", "VanishCam", "VanishCam: ", "Ctrl", "Alt", "Ctrl + Alt + ",
             "winget install OBSProject.OBSStudio"}
    shown = re.compile(r'(?:text|title|note|hint|headline|placeholderText|label): "([^"]*[A-Za-z]{2}[^"]*)"')
    written = {text for path, source in SOURCES.items() if path.suffix == ".qml" for text in shown.findall(source)}
    assert written - names - set(TEXTS["en"]) == set()


def test_no_accidental_duplicates():
    """json keeps the last of equal keys silently, so compare the number of lines with the number of keys."""
    for code in LANGUAGES:
        keys = re.findall(r'^  "([^"]+)":', (LOCALES / f"{code}.json").read_text(encoding="utf-8"), re.MULTILINE)
        assert [key for key, count in Counter(keys).items() if count > 1] == []
