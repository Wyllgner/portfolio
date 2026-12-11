import re
from pathlib import Path

import pytest

from builder.build import ROOT, UnsafeOutputDirError, build


@pytest.fixture
def site(tmp_path: Path) -> Path:
    out = tmp_path / "dist"
    build(out)
    return out


def test_build_writes_index(site: Path) -> None:
    assert (site / "index.html").is_file()


def test_build_replaces_old_output(tmp_path: Path) -> None:
    out = tmp_path / "dist"
    out.mkdir()
    (out / "velho.html").write_text("x", encoding="utf-8")
    build(out)
    assert not (out / "velho.html").exists()


def test_page_has_language_and_csp(site: Path) -> None:
    html = (site / "index.html").read_text(encoding="utf-8")
    assert '<html lang="pt-BR">' in html
    assert 'http-equiv="Content-Security-Policy"' in html
    assert "script-src 'self'" in html
    assert "object-src 'none'" in html


def test_nothing_inline(site: Path) -> None:
    """A CSP proíbe script, estilo e eventos inline; o HTML não pode depender deles."""
    html = (site / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*\bsrc=)", html)
    assert "<style" not in html
    assert not re.search(r"\sstyle=", html)
    assert not re.search(r"\son[a-z]+=", html)


@pytest.mark.parametrize("target", [ROOT, ROOT.parent, Path.home()])
def test_refuses_to_delete_outside_output(target: Path) -> None:
    with pytest.raises(UnsafeOutputDirError):
        build(target)
