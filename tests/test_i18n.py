"""Tests for JA/EN translation table completeness."""

from scopelite.i18n import TRANSLATIONS, tr


def test_translation_keys_match_between_ja_and_en() -> None:
    ja_keys = set(TRANSLATIONS["ja"].keys())
    en_keys = set(TRANSLATIONS["en"].keys())
    assert ja_keys == en_keys


def test_tr_formatting_and_fallback() -> None:
    assert "静止画" in tr("ja", "snap")
    assert "Snap" in tr("en", "snap")
    assert "1280" in tr("ja", "status_connected", w=1280, h=720, fps=30.0)
    assert tr("unknown_lang", "snap") == tr("ja", "snap")
