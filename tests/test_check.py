import os
from pathlib import Path

import pytest
from conftest import edit

from builder.build import build
from builder.check import check_site
from builder.load import ContentError

URL = "https://exemplo.github.io/portfolio/"


def page(dist: Path, name: str, body: str, head: str = "") -> None:
    path = dist / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"<!doctype html><html><head>{head}</head><body>{body}</body></html>")


def test_clean_site_has_no_problems(tmp_path: Path) -> None:
    page(
        tmp_path,
        "index.html",
        '<a href="/portfolio/en/#topo">EN</a><a href="#x">x</a><b id="x"></b>',
    )
    page(
        tmp_path,
        "en/index.html",
        '<h1 id="topo">Oi</h1><a href="https://exemplo.com/">fora</a>',
        '<link rel="canonical" href="https://exemplo.github.io/portfolio/en/">',
    )
    assert check_site(tmp_path, URL) == []


def test_broken_links_anchors_and_base(tmp_path: Path) -> None:
    page(
        tmp_path,
        "index.html",
        '<a href="/portfolio/blog/">a</a><a href="#nada">b</a><a href="/outro/">c</a>'
        '<img src="/portfolio/img/x.jpg" alt=""><a href="/portfolio/en/#fim">d</a>',
    )
    page(
        tmp_path,
        "en/index.html",
        "<p>sem âncora</p>",
        '<link rel="alternate" hreflang="pt" href="https://exemplo.github.io/portfolio/pt/">',
    )
    assert check_site(tmp_path, URL) == [
        "en/index.html: link quebrado /portfolio/pt/",
        "index.html: link quebrado /portfolio/blog/",
        "index.html: a âncora #nada não existe na página",
        "index.html: /outro/ não começa com /portfolio/",
        "index.html: link quebrado /portfolio/img/x.jpg",
        "index.html: a âncora #fim não existe em /portfolio/en/",
    ]


def test_budget_counts_css_and_the_behaviors_a_page_uses(tmp_path: Path) -> None:
    (tmp_path / "a/1/css").mkdir(parents=True)
    (tmp_path / "a/1/js/behaviors").mkdir(parents=True)
    (tmp_path / "a/1/css/site.css").write_bytes(os.urandom(31 * 1024))
    (tmp_path / "a/1/js/main.js").write_text("x")
    (tmp_path / "a/1/js/behaviors/sheet.js").write_bytes(os.urandom(16 * 1024))
    head = (
        '<link rel="stylesheet" href="/portfolio/a/1/css/site.css">'
        '<script type="module" src="/portfolio/a/1/js/main.js"></script>'
    )
    page(tmp_path, "index.html", "<p>leve</p>", head)
    page(tmp_path, "blog/index.html", '<div data-behavior="sheet"></div>', head)
    problems = check_site(tmp_path, URL)
    assert sum("CSS com 31 KB" in p for p in problems) == 2
    assert [p for p in problems if "JS com" in p] == [
        "blog/index.html: JS com 16 KB (gzip), acima de 15 KB"
    ]


def test_hero_image_budget(tmp_path: Path) -> None:
    (tmp_path / "img").mkdir()
    (tmp_path / "img/capa.jpg").write_bytes(b"0" * 210 * 1024)
    (tmp_path / "img/outra.jpg").write_bytes(b"0" * 210 * 1024)
    page(
        tmp_path,
        "index.html",
        '<img src="/portfolio/img/capa.jpg" fetchpriority="high" alt="">'
        '<img src="/portfolio/img/outra.jpg" alt="">',
    )
    assert check_site(tmp_path, URL) == [
        "index.html: imagem principal capa.jpg com 210 KB, acima de 200 KB"
    ]


def test_sample_data_never_reaches_the_site(content: Path, tmp_path: Path) -> None:
    edit(content, "profile.yaml", "name: Ana Teste", "name: Alex Moura")
    with pytest.raises(ContentError, match=r"index.html: dado de exemplo 'Alex Moura'"):
        build(tmp_path / "dist", content)
    assert not (tmp_path / "dist").exists()
