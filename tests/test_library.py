from dataclasses import replace

import pytest

from vanishcam.base import UserError
from vanishcam.effects import EffectLibrary, effect_from_dict, random_effect
from vanishcam.i18n import t
from vanishcam.library import RANDOM
from vanishcam.light import LightLibrary, look_from_dict, move_lamp


def test_effect_file_is_cleaned():
    effect = effect_from_dict({"seconds": 999, "front": "up", "unknown": 1, "name": "Big"}, "own/big", "big")
    assert effect.name == "Big"
    assert effect.front == "up"
    assert effect.seconds < 20
    assert effect.roughness == effect_from_dict({}, "x", "x").roughness


@pytest.mark.parametrize("data", [[], {"seconds": "long"}, {"front": "sideways"}, {"glow1": [1, 2]}, {"glow1": "red"}])
def test_wrong_effect_file_is_refused(data):
    with pytest.raises((ValueError, TypeError)):
        effect_from_dict(data, "own/x", "x")


def test_random_effects_are_valid():
    for _ in range(50):
        effect = random_effect()
        values = {name: getattr(effect, name) for name in ("seconds", "front", "shape", "sound_vanish")}
        assert effect_from_dict(values, "", "").seconds == pytest.approx(effect.seconds)


def test_save_read_and_delete(tmp_path):
    library = EffectLibrary(tmp_path)
    saved = library.save(replace(library.get("ash"), id="", name="Slow ash", seconds=4.0))
    assert saved.is_own
    again = EffectLibrary(tmp_path)
    assert again.load() == []
    assert again.get(saved.id).seconds == 4.0
    assert again.label(again.get(saved.id)) == "Slow ash"
    again.delete(saved)
    assert not again.exists(saved.id)
    assert again.get(saved.id).id == "ash"


@pytest.mark.parametrize("name", ["", "Ash", "ash", "Попіл"])
def test_builtin_names_are_protected_in_both_languages(tmp_path, name):
    library = EffectLibrary(tmp_path)
    with pytest.raises(UserError):
        library.save(replace(library.get("ash"), id="", name=name))


def test_same_name_twice_is_refused(tmp_path):
    library = EffectLibrary(tmp_path)
    library.save(replace(library.get("ash"), id="", name="Mine"))
    with pytest.raises(UserError, match="already exists"):
        library.save(replace(library.get("fire"), id="", name="mine"))


def test_builtin_cannot_be_deleted(tmp_path):
    library = EffectLibrary(tmp_path)
    with pytest.raises(UserError):
        library.delete(library.get("ash"))


def test_damaged_file_is_skipped_with_an_explanation(tmp_path):
    (tmp_path / "bad.json").write_text("{", encoding="utf-8")
    (tmp_path / "good.json").write_text('{"seconds": 3}', encoding="utf-8")
    library = EffectLibrary(tmp_path)
    problems = library.load()
    assert len(problems) == 1
    assert "bad.json" in str(problems[0])
    assert library.get("own/good").name == "good"


def test_random_choice_never_repeats_in_a_row(tmp_path):
    library = EffectLibrary(tmp_path)
    chosen = [library.get(RANDOM).id for _ in range(100)]
    assert all(first != second for first, second in zip(chosen, chosen[1:], strict=False))


def test_builtin_names_follow_the_language(tmp_path):
    library = EffectLibrary(tmp_path)
    assert library.label(library.get("ash")) == "Ash"
    t.language = "uk"
    assert library.label(library.get("ash")) == "Попіл"


def test_light_never_flashes_faster_than_is_safe():
    look = look_from_dict({"lamps": [{"strobe": 50}]}, "own/x", "x")
    assert look.lamps[0].strobe <= 3


def test_lamp_is_moved_by_the_mouse(tmp_path):
    look = LightLibrary(tmp_path).get("studio")
    moved = move_lamp(look, 0, 0.25, 0.75)
    assert (moved.lamps[0].x, moved.lamps[0].y) == (0.25, 0.75)
    assert moved.lamps[1:] == look.lamps[1:]
