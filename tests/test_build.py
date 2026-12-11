import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from conftest import edit

from builder.build import ROOT, UnsafeOutputDirError, build


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.found += [v for k, v in attrs if k in ("href", "src") and v]


def internal_links(html: str) -> list[str]:
    parser = _Links()
    parser.feed(html)
    return [link for link in parser.found if "://" not in link and not link.startswith("mailto:")]


@pytest.fixture
def site(tmp_path: Path) -> Path:
    out = tmp_path / "dist"
    build(out)
    return out


def test_both_languages_are_built(site: Path) -> None:
    assert (site / "index.html").is_file()
    assert (site / "en" / "index.html").is_file()


def test_build_replaces_old_output(tmp_path: Path) -> None:
    out = tmp_path / "dist"
    out.mkdir()
    (out / "velho.html").write_text("x", encoding="utf-8")
    build(out)
    assert not (out / "velho.html").exists()


@pytest.mark.parametrize(("page", "lang"), [("index.html", "pt-BR"), ("en/index.html", "en")])
def test_page_has_language_and_csp(site: Path, page: str, lang: str) -> None:
    html = (site / page).read_text(encoding="utf-8")
    assert f'<html lang="{lang}">' in html
    assert "script-src 'self'" in html
    assert "object-src 'none'" in html


def test_nothing_inline(site: Path) -> None:
    """A CSP proíbe script, estilo e eventos inline; o HTML não pode depender deles."""
    for page in site.rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        assert not re.search(r"<script(?![^>]*\bsrc=)", html), page
        assert "<style" not in html, page
        assert not re.search(r"\sstyle=", html), page
        assert not re.search(r"\son[a-z]+=", html), page


@pytest.mark.parametrize(
    ("url", "base"),
    [("https://exemplo.github.io/portfolio/", "/portfolio/"), ("https://exemplo.com.br/", "/")],
)
def test_internal_links_work_with_any_base_path(
    content: Path, tmp_path: Path, url: str, base: str
) -> None:
    edit(content, "site.yaml", "https://exemplo.github.io/portfolio/", url)
    out = tmp_path / "dist"
    build(out, content)
    checked = 0
    for page in out.rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        for link in internal_links(html):
            if link.startswith("#"):
                assert f'id="{link[1:]}"' in html, f"{page}: âncora {link} não existe"
                continue
            assert link.startswith(base), f"{page}: {link} fora do base_path {base}"
            target = out / link.removeprefix(base).split("#")[0]
            assert (target / "index.html" if link.endswith("/") else target).is_file(), link
            checked += 1
    assert checked >= 2


def test_templates_never_write_root_paths() -> None:
    for template in (ROOT / "templates").rglob("*.html"):
        text = template.read_text(encoding="utf-8")
        assert not re.search(r"""(href|src|action)=["']/""", text), template


@pytest.mark.parametrize("target", [ROOT, ROOT.parent, Path.home()])
def test_refuses_to_delete_outside_output(target: Path) -> None:
    with pytest.raises(UnsafeOutputDirError):
        build(target)
