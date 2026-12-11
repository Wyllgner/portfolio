import re
from datetime import date
from pathlib import Path

import pytest
from conftest import edit, write
from jinja2 import UndefinedError

from builder.assets import Assets
from builder.build import I18N, STATIC, TEMPLATES
from builder.derive import derive
from builder.i18n import load_i18n
from builder.load import load_site
from builder.render import Renderer, initials
from builder.routes import site_routes


def make_renderer(content: Path, out: Path) -> Renderer:
    site = load_site(content)
    assets = Assets(STATIC, out, site.config.base_path)
    assets.build()
    stats = derive(site, date(2026, 12, 10))
    return Renderer(TEMPLATES, site, stats, load_i18n(I18N), site_routes(site), assets)


@pytest.fixture
def renderer(content: Path, tmp_path: Path) -> Renderer:
    return make_renderer(content, tmp_path / "dist")


def test_url_adds_base_path(renderer: Renderer) -> None:
    assert renderer.url("en/") == "/portfolio/en/"
    assert renderer.absolute("en/") == "https://exemplo.github.io/portfolio/en/"


@pytest.mark.parametrize("bad", ["/en/", "https://outro.com/"])
def test_url_refuses_root_and_external_paths(renderer: Renderer, bad: str) -> None:
    with pytest.raises(ValueError, match="relativo"):
        renderer.url(bad)


def test_links_only_to_published_sections(renderer: Renderer) -> None:
    assert renderer.link("home", "en") == "/portfolio/en/"
    assert renderer.link("blog", "pt") is None


def test_autoescape_and_strict_undefined(renderer: Renderer) -> None:
    template = renderer.env.from_string("{{ texto }}")
    assert template.render(texto="<b>&</b>") == "&lt;b&gt;&amp;&lt;/b&gt;"
    with pytest.raises(UndefinedError):
        renderer.env.from_string("{{ nao_existe }}").render()


def test_menu_lists_only_published_sections(content: Path, tmp_path: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, publications]")
    renderer = make_renderer(content, tmp_path / "dist")
    routes = renderer.routes
    home_en = next(r for r in routes if r.key == "home" and r.lang == "en")
    publications = next(r for r in routes if r.key == "publications" and r.lang == "pt")
    assert [(i.label, i.href) for i in renderer.nav("menu", home_en)] == [
        ("Publications", "/portfolio/en/publications/")
    ]
    assert [i.current for i in renderer.nav("menu", publications)] == ["page"]
    assert [i.section for i in renderer.nav("tabbar", home_en)] == ["home", "publications"]


def test_head_points_to_both_languages(renderer: Renderer) -> None:
    home_pt = next(r for r in renderer.routes if r.key == "home" and r.lang == "pt")
    html = renderer.page(home_pt)
    assert '<link rel="canonical" href="https://exemplo.github.io/portfolio/">' in html
    assert '<meta name="description" content="One sentence.">' not in html
    assert '<meta name="description" content="Uma frase.">' in html
    assert 'hreflang="en" href="https://exemplo.github.io/portfolio/en/"' in html
    assert 'hreflang="x-default" href="https://exemplo.github.io/portfolio/"' in html
    assert 'hreflang="en">EN<span class="sr-only"> English</span></a>' in html
    assert 'aria-current="true">PT<span class="sr-only"> Português</span></span>' in html


def test_picture_macro(renderer: Renderer, tmp_path: Path) -> None:
    from PIL import Image

    source = tmp_path / "foto.jpg"
    Image.new("RGB", (1200, 800)).save(source)
    template = renderer.env.from_string(
        '{% from "partials/picture.html" import picture %}{{ picture(img, "Um gráfico") }}'
    )
    html = template.render(img=renderer.assets.image(source))
    assert '<source type="image/webp" srcset="/portfolio/img/foto-480.' in html
    assert 'width="1200" height="800" alt="Um gráfico" loading="lazy"' in html


def test_icon_macro_uses_hashed_sprite(renderer: Renderer) -> None:
    template = renderer.env.from_string(
        '{% from "partials/icon.html" import icon %}{{ icon("i-mail") }}'
    )
    html = template.render()
    assert re.search(r'<use href="/portfolio/icons\.[0-9a-f]{10}\.svg#i-mail">', html)
    assert 'aria-hidden="true"' in html


def page_html(renderer: Renderer, key: str, lang: str = "pt", **extra: object) -> str:
    """A moldura de qualquer rota, mesmo das páginas que ainda não têm template."""
    route = next(r for r in renderer.routes if r.key == key and r.lang == lang)
    template = renderer.env.from_string('{% extends "base.html" %}')
    return template.render(renderer.context(route) | extra)


def test_frame_without_other_sections(renderer: Renderer) -> None:
    html = page_html(renderer, "home")
    assert '<a class="skip-link" href="#conteudo">Pular para o conteúdo</a>' in html
    assert '<main id="conteudo">' in html
    assert "tabbar" not in html
    assert "site-nav" not in html
    assert "Baixar CV" not in html


def test_frame_with_published_sections(content: Path, tmp_path: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, blog, path]")
    write(
        content,
        "posts/2026-03-14-nota/pt.md",
        "---\ntitle: T\nsummary: S\ndate: 2026-03-14\nkind: note\n---\n",
    )
    renderer = make_renderer(content, tmp_path / "dist")
    home = page_html(renderer, "home")
    assert '<body class="has-tabbar">' in home
    assert re.search(
        r'class="tabbar__tab" href="/portfolio/" aria-current="page">.*?Início', home, re.S
    )
    assert 'href="/portfolio/trajetoria/">Trajetória</a>' in home
    post = page_html(renderer, "post:2026-03-14-nota")
    assert 'href="/portfolio/blog/" aria-current="true">' in post
    assert 'hreflang="en">EN<span class="sr-only"> English</span></a>' in post


def test_cv_button_appears_when_there_is_a_cv(renderer: Renderer) -> None:
    html = page_html(renderer, "home", "en", cv="/portfolio/cv/cv-en.pdf")
    assert re.search(r'href="/portfolio/cv/cv-en.pdf" download>.*Download CV', html, re.S)


def test_footer_has_year_license_and_source(renderer: Renderer) -> None:
    html = page_html(renderer, "home", "en")
    assert "© 2026 Ana Teste" in html
    assert 'href="https://creativecommons.org/licenses/by/4.0/deed.en" rel="license"' in html
    assert "Source code" not in html


def test_monogram_initials() -> None:
    assert initials("Wyllgner França de Amorim") == "WA"
    assert initials("ana") == "A"
