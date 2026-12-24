import json

import pytest

from vanishcam.base import UserError
from vanishcam.i18n import t
from vanishcam.options import BUILTIN_PRESETS, OPTIONS, Options, away_caption, opt, preset_label


def test_defaults_are_allowed_values():
    for option in OPTIONS.values():
        assert option.clean(option.default) == option.default, option.key


def test_values_are_kept_in_range():
    slider = OPTIONS["guard.strength"]
    assert slider.clean(99) == slider.high
    assert slider.clean(-99) == slider.low
    assert OPTIONS["guard.margin"].clean(10.4) == 10


@pytest.mark.parametrize(("key", "value"), [
    ("guard.strength", "much"), ("guard.strength", True), ("guard.strength", float("nan")), ("guard.on", 1),
    ("guard.hide", "nobody"), ("guard.away_text", 5)])
def test_wrong_values_are_refused(key, value):
    with pytest.raises(ValueError):
        OPTIONS[key].clean(value)


def test_saves_only_what_differs_and_reads_it_back(tmp_path):
    path = tmp_path / "config.json"
    first = Options()
    first.set("guard.on", True)
    first.set("guard.margin", 30)
    first.set_extra("zones", [[0.1, 0.1, 0.2, 0.2]])
    first.save(path)
    assert json.loads(path.read_text(encoding="utf-8"))["options"] == {"guard.on": True, "guard.margin": 30}
    second = Options()
    assert second.load(path) is None
    assert second["guard.margin"] == 30
    assert second.extra("zones") == [[0.1, 0.1, 0.2, 0.2]]


def test_damaged_file_gives_an_explanation_and_the_defaults(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{", encoding="utf-8")
    options = Options()
    assert "damaged" in str(options.load(path))
    assert options.changed() == {}
    options.save(path)
    assert next(tmp_path.glob("config.broken-*.json")).read_text(encoding="utf-8") == "{", "not overwritten by the next save"


def test_one_wrong_value_does_not_spoil_the_rest(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"options": {"guard.on": "yes", "guard.margin": 30, "old.option": 1}}', encoding="utf-8")
    options = Options()
    assert "guard.on" in str(options.load(path))
    assert options["guard.margin"] == 30


def test_builtin_presets_hold_allowed_values():
    for name, values in BUILTIN_PRESETS.items():
        assert Options().apply(values) == [], name
        assert set(values) <= set(OPTIONS), name


def test_own_preset_restores_everything_except_the_system_section():
    options = Options()
    options.set("picture.zoom", 1.5)
    options.save_preset("Mine")
    options.set("picture.zoom", 2.0)
    options.set("guard.on", True)
    options.set("system.countdown", 9)
    options.load_preset("Mine")
    assert (options["picture.zoom"], options["guard.on"], options["system.countdown"]) == (1.5, False, 9)
    assert options.presets()["Mine"] is True
    options.delete_preset("Mine")
    assert "Mine" not in options.presets()


@pytest.mark.parametrize("name", ["", "  ", "noir", "Noir", "Нуар"])
def test_preset_cannot_take_a_builtin_or_empty_name(name):
    with pytest.raises(UserError):
        Options().save_preset(name)


def test_preset_names_follow_the_language():
    assert preset_label("noir") == "Noir"
    t.language = "uk"
    assert preset_label("noir") == "Нуар"
    assert preset_label("Mine") == "Mine"


def test_default_caption_follows_the_language_and_an_own_one_does_not():
    assert away_caption() == "", "the call must not see a caption nobody asked for"
    opt.set("guard.away_text", "Be right back")
    assert away_caption() == "Be right back"
    t.language = "uk"
    assert away_caption() == "Зараз повернуся"
    opt.set("guard.away_text", "Coffee")
    assert away_caption() == "Coffee"
    opt.set("guard.away_text", "")
    assert away_caption() == ""


def test_next_preset_takes_away_what_the_previous_one_brought():
    """After Noir and Stream the call had cinema bars and noise that Stream says nothing about."""
    opt.set("picture.tint", 0.4)                 # set by the person, not by a preset
    opt.load_preset("noir")
    opt.load_preset("stream")
    assert (opt["picture.bars"], opt["picture.grain"]) == (0.0, 0.0)
    assert opt["picture.tint"] == 0.4 and opt["guard.on"] and opt.matches("stream")
    opt.set_extra("preset", "")
