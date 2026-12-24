import json

from vanishcam.base import CACHE_DIR, DATA_DIR, write_json
from vanishcam.gui.prefs import Prefs


def test_first_run_is_in_english(tmp_path):
    assert Prefs(tmp_path / "ui.json")["language"] == "en"


def test_language_is_remembered(tmp_path):
    Prefs(tmp_path / "ui.json")["language"] = "uk"
    assert Prefs(tmp_path / "ui.json")["language"] == "uk"


def test_unknown_values_are_ignored(tmp_path):
    (tmp_path / "ui.json").write_text('{"language": "xx", "theme": "dark", "old": 1}', encoding="utf-8")
    prefs = Prefs(tmp_path / "ui.json")
    assert (prefs["language"], prefs["theme"]) == ("en", "dark")


def test_damaged_file_gives_the_defaults(tmp_path):
    (tmp_path / "ui.json").write_text("[1", encoding="utf-8")
    assert Prefs(tmp_path / "ui.json")["theme"] == "system"


def test_file_is_written_whole_and_without_leftovers(tmp_path):
    path = tmp_path / "folder" / "a.json"
    write_json(path, {"text": "Привіт"})
    write_json(path, {"text": "Hi"})
    assert json.loads(path.read_text(encoding="utf-8")) == {"text": "Hi"}
    assert list(path.parent.iterdir()) == [path]


def test_tests_do_not_touch_the_real_folders():
    assert "vanishcam-tests-" in str(DATA_DIR)
    assert "vanishcam-tests-" in str(CACHE_DIR)
