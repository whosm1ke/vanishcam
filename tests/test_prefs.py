import json
import sys
import winreg

import pytest

from vanishcam import base
from vanishcam.base import CACHE_DIR, DATA_DIR, write_json
from vanishcam.gui import prefs as prefs_module
from vanishcam.gui.prefs import Prefs, autostart, renew_autostart, set_autostart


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


@pytest.fixture
def run_key(monkeypatch):
    path = r"Software\VanishCamTests"
    monkeypatch.setattr(prefs_module, "_RUN_KEY", path)
    yield path
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)


def entry(path):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
        return winreg.QueryValueEx(key, "VanishCam")[0]


def test_starting_with_windows_is_switched_on_and_off(run_key):
    set_autostart(True)
    assert autostart()
    assert entry(run_key).endswith("-m vanishcam --tray")
    set_autostart(False)
    assert not autostart()


def test_installed_app_takes_over_the_startup_entry(run_key, monkeypatch):
    set_autostart(True)
    monkeypatch.setattr(base, "PACKED", True)
    monkeypatch.setattr(prefs_module, "PACKED", True)
    monkeypatch.setattr(sys, "executable", r"C:\My apps\VanishCam\VanishCam.exe")
    renew_autostart()
    assert entry(run_key) == r'"C:\My apps\VanishCam\VanishCam.exe" --tray'


def test_installed_app_does_not_switch_startup_on_by_itself(run_key, monkeypatch):
    set_autostart(False)
    monkeypatch.setattr(prefs_module, "PACKED", True)
    renew_autostart()
    assert not autostart()


def test_value_of_a_wrong_type_is_ignored(tmp_path):
    (tmp_path / "ui.json").write_text('{"told": 5, "section": ["x"], "edition": 1}', encoding="utf-8")
    prefs = Prefs(tmp_path / "ui.json")
    assert (prefs["told"], prefs["section"], prefs["edition"]) == ({}, "look", 1)
