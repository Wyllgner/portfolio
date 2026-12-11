from pathlib import Path

import pytest

from builder.build import I18N
from builder.i18n import load_i18n
from builder.load import ContentError


def test_repository_strings_match_in_both_languages() -> None:
    strings = load_i18n(I18N)
    assert strings["pt"].keys() == strings["en"].keys()


def write_pair(folder: Path, pt: str, en: str) -> Path:
    folder.mkdir()
    (folder / "pt.yaml").write_text(pt, encoding="utf-8")
    (folder / "en.yaml").write_text(en, encoding="utf-8")
    return folder


def test_missing_key_in_one_language_fails(tmp_path: Path) -> None:
    folder = write_pair(tmp_path / "i18n", "a: Um\nb: Dois\n", "a: One\n")
    with pytest.raises(ContentError, match=r"i18n/en.yaml › b: falta"):
        load_i18n(folder)


def test_empty_string_fails(tmp_path: Path) -> None:
    folder = write_pair(tmp_path / "i18n", "a:\n  b: ''\n", "a:\n  b: B\n")
    with pytest.raises(ContentError, match=r"pt.yaml › a.b: precisa ser um texto não vazio"):
        load_i18n(folder)
