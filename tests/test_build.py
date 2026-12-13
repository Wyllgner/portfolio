import re
from html import escape, unescape
from pathlib import Path

import pytest
from blog_posts import add_posts
from conftest import edit
from PIL import Image
from project_samples import add_projects

from builder.build import ROOT, UnsafeOutputDirError, build
from builder.check import check_site
from builder.load import ContentError


@pytest.fixture
def site(tmp_path: Path) -> Path:
    out = tmp_path / "dist"
    build(out)
    return out


def test_both_languages_are_built(site: Path) -> None:
    assert (site / "index.html").is_file()
    assert (site / "en" / "index.html").is_file()


def test_not_found_page_and_its_routes_are_built(site: Path) -> None:
    assert '<meta name="robots" content="noindex">' in (site / "404.html").read_text("utf-8")
    assert (site / "routes.json").read_text("utf-8").startswith('{"pt":[{"page":"home"')


def test_each_page_has_its_own_title_description_and_card(site: Path) -> None:
    seen: dict[str, set[str]] = {"title": set(), "description": set()}
    for page in sorted(site.rglob("index.html")):
        html = page.read_text(encoding="utf-8")
        title = unescape(re.search(r"<title>(.+?)</title>", html)[1])  # type: ignore[index]
        description = unescape(re.search(r'<meta name="description" content="([^"]+)"', html)[1])  # type: ignore[index]
        assert 15 <= len(title) <= 70, (page, title)
        assert 50 <= len(description) <= 160, (page, description)
        assert title not in seen["title"] and description not in seen["description"], page
        seen["title"].add(title)
        seen["description"].add(description)
        assert f'<meta property="og:title" content="{escape(title)}">' in html, page
        image = re.search(
            r'<meta property="og:image" content="https://[^/]+/portfolio/([^"]+)"', html
        )
        assert image, page
        with Image.open(site / image[1]) as card:
            assert card.size == (1200, 630)


def test_sitemap_and_robots_are_built(site: Path) -> None:
    sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
    assert sitemap.count("<url>") == len(list(site.rglob("index.html")))
    assert "Sitemap: https://" in (site / "robots.txt").read_text(encoding="utf-8")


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
    """A CSP proíbe script, estilo e eventos inline; o HTML não pode depender deles. O JSON-LD
    é dado, não código: o navegador não o executa."""
    for page in site.rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        assert not re.search(r'<script(?![^>]*\b(src=|type="application/ld\+json"))', html), page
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
    assert check_site(out, url) == []
    assert f'href="{base}en/"' in (out / "index.html").read_text(encoding="utf-8")


def test_blog_has_its_posts_and_a_feed_per_language(content: Path, tmp_path: Path) -> None:
    add_posts(content)
    out = tmp_path / "dist"
    build(out, content)
    assert check_site(out, "https://exemplo.github.io/portfolio/") == []
    for folder in ("blog", "en/blog"):
        assert (out / folder / "rss.xml").read_text("utf-8").startswith("<?xml")
        assert (out / folder / "intervalos" / "index.html").is_file()
    assert not (out / "en/blog/cinco-linhas").exists()


def test_projects_build_with_working_links(content: Path, tmp_path: Path) -> None:
    add_projects(content, "teste2025")
    out = tmp_path / "dist"
    build(out, content)
    assert check_site(out, "https://exemplo.github.io/portfolio/") == []
    assert (out / "projetos" / "carga" / "index.html").is_file()
    assert not (out / "projetos" / "classificacao").exists()


def test_unpublished_blog_has_no_feed(site: Path) -> None:
    assert not (site / "blog").exists()
    assert "rss" not in (site / "index.html").read_text("utf-8")


def test_templates_never_write_root_paths() -> None:
    for template in (ROOT / "templates").rglob("*.html"):
        text = template.read_text(encoding="utf-8")
        assert not re.search(r"""(href|src|action)=["']/""", text), template


@pytest.mark.parametrize("target", [ROOT, ROOT.parent, Path.home()])
def test_refuses_to_delete_outside_output(target: Path) -> None:
    with pytest.raises(UnsafeOutputDirError):
        build(target)


def test_favicon_uses_the_initials(site: Path) -> None:
    html = (site / "index.html").read_text(encoding="utf-8")
    href = re.search(r'<link rel="icon" href="/portfolio/(favicon\.[0-9a-f]{10}\.svg)"', html)
    assert href
    svg = (site / href.group(1)).read_text(encoding="utf-8")
    assert ">WA</text>" in svg
    assert re.search(r'stop-color="#[0-9a-f]{6}"', svg)


def test_photo_must_exist(content: Path, tmp_path: Path) -> None:
    edit(content, "profile.yaml", "img/retrato.jpg", "img/nao-existe.jpg")
    with pytest.raises(ContentError) as error:
        build(tmp_path / "dist", content)
    assert error.value.problems == [
        "content/profile.yaml › photo.file: static/img/nao-existe.jpg não existe"
    ]
