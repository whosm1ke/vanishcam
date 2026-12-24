import json

import numpy as np

from vanishcam import gestures
from vanishcam.gestures import Combo, ComboMachine, Hand, Profile, StepRecorder, hand_shape, make_pose, shape_distance
from vanishcam.i18n import t

V = Combo("v", "", (("Victory",),), "ash", 0.5)
TWO = Combo("two-v", "", (("Victory", "Victory"),), "beam", 0.5)
SNAP = Combo("snap", "", (("Closed_Fist",), ("Open_Palm",)), "fire", 0.3)


def play(machine: ComboMachine, *scenes: tuple[float, list[str]], start: float = 100.0) -> list[tuple[str, float]]:
    """Shows the poses at 10 checks per second. Returns what fired and when."""
    fired, now = [], start
    for seconds, shown in scenes:
        for _ in range(round(seconds * 10)):
            if combo := machine.update(shown, now):
                fired.append((combo.id, round(now - start, 1)))
            now += 0.1
    return fired


def test_gesture_fires_once_after_the_hold():
    assert play(ComboMachine([V]), (4.0, ["Victory"])) == [("v", 0.5)]


def test_short_gesture_does_nothing():
    assert play(ComboMachine([V]), (0.4, ["Victory"]), (2.0, [])) == []


def test_fires_again_only_after_the_hand_was_removed():
    fired = play(ComboMachine([V]), (3.0, ["Victory"]), (1.0, []), (1.0, ["Victory"]))
    assert [name for name, _ in fired] == ["v", "v"]
    assert fired[1][1] > 4.0


def test_losing_the_hand_for_one_check_does_not_reset_the_hold():
    assert play(ComboMachine([V]), (0.3, ["Victory"]), (0.1, []), (0.4, ["Victory"]))


def test_two_hands_win_over_one():
    assert [name for name, _ in play(ComboMachine([V, TWO]), (1.5, ["Victory", "Victory"]))] == ["two-v"]


def test_sequence_needs_the_right_order():
    fist, palm = (0.5, ["Closed_Fist"]), (0.5, ["Open_Palm"])
    assert [name for name, _ in play(ComboMachine([SNAP]), fist, palm)] == ["snap"]
    assert play(ComboMachine([SNAP]), palm, fist) == []


def test_sequence_with_a_long_pause_starts_over():
    assert play(ComboMachine([SNAP]), (0.5, ["Closed_Fist"]), (3.0, []), (0.5, ["Open_Palm"])) == []


def test_disabled_combination_is_ignored():
    off = Combo("v", "", (("Victory",),), "ash", 0.5, enabled=False)
    assert play(ComboMachine([off]), (2.0, ["Victory"])) == []


def test_recorder_turns_held_gestures_into_steps():
    recorder, now = StepRecorder(), 0.0
    for seconds, shown in ((0.6, ["Closed_Fist"]), (0.5, []), (0.6, ["Victory", "Open_Palm"])):
        for _ in range(round(seconds * 10)):
            recorder.update(shown, now)
            now += 0.1
    assert recorder.steps == [("Closed_Fist",), ("Open_Palm", "Victory")]


def random_hand(seed: int = 1) -> np.ndarray:
    return np.random.default_rng(seed).normal(size=(21, 3))


def test_hand_shape_ignores_position_size_and_rotation():
    points = random_hand()
    turn = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    np.testing.assert_allclose(hand_shape(points, False), hand_shape(points @ turn * 3.0 + 5.0, False), atol=1e-9)


def test_left_and_right_hand_have_the_same_shape():
    points = random_hand()
    np.testing.assert_allclose(hand_shape(points, False), hand_shape(points * [-1.0, 1.0, 1.0], True), atol=1e-9)


def hand(shape: np.ndarray) -> Hand:
    return Hand(None, 0.0, None, 0.0, np.zeros((21, 2)), shape, 10.0)


def test_recorded_pose_recognises_itself_and_not_another():
    rng = np.random.default_rng(3)
    base, other = hand_shape(random_hand(1), False), hand_shape(random_hand(2), False)
    pose = make_pose("Mine", [hand(base + rng.normal(scale=0.01, size=base.shape)) for _ in range(15)])
    assert shape_distance(base, pose.samples) < pose.tolerance < shape_distance(other, pose.samples)


def test_profile_is_saved_and_read_back(tmp_path):
    first = Profile(tmp_path / "profile.json")
    first.poses = [make_pose("Mine", [hand(hand_shape(random_hand(), False))] * 6)]
    first.combos = [V, Combo("abc", "My own", ((first.poses[0].id,),), "fire", 0.7, enabled=False)]
    first.default_effect = "ice"
    first.save()
    second = Profile(tmp_path / "profile.json")
    assert second.load() is None
    assert second.combos == first.combos
    assert second.default_effect == "ice"
    np.testing.assert_allclose(second.poses[0].samples, first.poses[0].samples, atol=1e-3)


def test_damaged_profile_is_kept_aside(tmp_path):
    path = tmp_path / "profile.json"
    path.write_text("not json", encoding="utf-8")
    profile = Profile(path)
    assert "damaged" in str(profile.load())
    assert profile.combos == list(gestures.DEFAULT_COMBOS)
    assert next(tmp_path.glob("profile.broken-*.json")).read_text(encoding="utf-8") == "not json"


def test_default_names_follow_the_language_even_from_old_files(tmp_path):
    """Before the translations the Ukrainian names were stored in the file."""
    path = tmp_path / "profile.json"
    path.write_text(json.dumps({"version": 2, "combos": [
        {"id": "v", "name": "Знак V", "steps": [["Victory"]], "effect": "ash"},
        {"id": "ily", "name": "Rock", "steps": [["ILoveYou"]], "effect": "ash"}]}), encoding="utf-8")
    profile = Profile(path)
    assert profile.load() is None
    assert [combo.label for combo in profile.combos] == ["V sign", "Rock"]
    t.language = "uk"
    assert [combo.label for combo in profile.combos] == ["Знак V", "Rock"]


def test_newcomer_has_one_gesture_and_others_keep_their_habits(tmp_path):
    """Seven gestures at once fired by themselves in an ordinary talk."""
    fresh = Profile(tmp_path / "profile.json")
    assert [combo.id for combo in fresh.combos if combo.enabled] == ["v"]
    assert fresh.combos[0].effect == gestures.MAIN
    fresh.keep_old_habits()                      # the app was used before, but the gestures were never changed: no file
    assert all(combo.enabled for combo in fresh.combos)


def test_old_v_follows_the_main_effect_only_if_they_were_the_same(tmp_path):
    for main, expected in (("ash", gestures.MAIN), ("fire", "ash")):
        profile = Profile(tmp_path / f"{main}.json", combos=[V, TWO], default_effect=main)
        profile.save()
        again = Profile(profile.path)
        assert again.load() is None
        again.keep_old_habits()
        assert [combo.effect for combo in again.combos] == [expected, "beam"]
        assert [combo.enabled for combo in again.combos] == [True, True]
