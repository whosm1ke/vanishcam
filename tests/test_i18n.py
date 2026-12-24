import pytest

from vanishcam.base import UserError
from vanishcam.i18n import DEFAULT, LANGUAGES, Text, Translator, english, plural_form, t


def test_english_is_the_default_whatever_windows_says():
    assert DEFAULT == "en"
    assert Translator().language == "en"


@pytest.mark.parametrize(("n", "form"), [
    (0, "many"), (1, "one"), (2, "few"), (4, "few"), (5, "many"), (11, "many"), (12, "many"), (14, "many"), (21, "one"),
    (22, "few"), (25, "many"), (100, "many"), (101, "one"), (111, "many"), (112, "many"), (122, "few"), (1.5, "other")])
def test_ukrainian_plural_forms(n, form):
    assert plural_form("uk", n) == form


@pytest.mark.parametrize(("n", "form"), [(0, "other"), (1, "one"), (2, "other"), (21, "other"), (1.5, "other")])
def test_english_plural_forms(n, form):
    assert plural_form("en", n) == form


@pytest.mark.parametrize(("n", "text"), [(1, "1 камера: A"), (2, "2 камери: A"), (5, "5 камер: A"), (21, "21 камера: A")])
def test_plural_in_a_sentence(n, text):
    t.language = "uk"
    assert t("check.cameras_found", n=n, names="A") == text


def test_missing_translation_falls_back_to_english():
    translator = Translator()
    translator.language = "uk"
    del translator.texts["uk"]["common.save"]
    translator.texts["uk"]["common.close"] = ""
    assert translator("common.save") == "Save"
    assert translator("common.close") == "Close"


def test_language_changes_at_once_and_text_is_lazy():
    text = Text("notice.gesture", name="V")
    assert str(text) == "Gesture: V"
    t.language = "uk"
    assert str(text) == "Жест: V"


def test_log_gets_english_even_when_the_app_speaks_ukrainian():
    t.language = "uk"
    error = UserError(Text("notice.file_skipped", file="a.json", reason=Text("reason.damaged_file")))
    assert str(error) == "Пропустив файл a.json: файл пошкоджено."
    assert english(error) == "Skipped the file a.json: the file is damaged."


def test_values_are_inserted_as_they_are():
    assert t("notice.gesture", name="{file} 100%") == "Gesture: {file} 100%"
    assert t("notice.gesture") == "Gesture: {name}"


def test_every_returns_all_languages():
    assert set(t.every("common.save")) == {"Save", "Зберегти"}
    assert set(LANGUAGES) == {"en", "uk"}
