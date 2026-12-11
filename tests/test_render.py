from datetime import date
from pathlib import Path

import pytest
from conftest import edit
from jinja2 import UndefinedError

from builder.build import I18N, TEMPLATES
from builder.derive import derive
from builder.i18n import load_i18n
from builder.load import load_site
from builder.render import Renderer
from builder.routes import site_routes


@pytest.fixture
def renderer(content: Path) -> Renderer:
    site = load_site(content)
    routes = site_routes(site)
    return Renderer(TEMPLATES, site, derive(site, date(2026, 12, 10)), load_i18n(I18N), routes)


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


def test_menu_lists_only_published_sections(content: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, publications]")
    site = load_site(content)
    routes = site_routes(site)
    renderer = Renderer(TEMPLATES, site, derive(site, date(2026, 12, 10)), load_i18n(I18N), routes)
    home_en = next(r for r in routes if r.key == "home" and r.lang == "en")
    publications = next(r for r in routes if r.key == "publications" and r.lang == "pt")
    assert [(i.label, i.href) for i in renderer.nav("menu", home_en)] == [
        ("Publications", "/portfolio/en/publications/")
    ]
    assert [i.current for i in renderer.nav("menu", publications)] == [True]
    assert [i.section for i in renderer.nav("tabbar", home_en)] == ["home", "publications"]


def test_head_points_to_both_languages(renderer: Renderer) -> None:
    home_pt = next(r for r in renderer.routes if r.key == "home" and r.lang == "pt")
    html = renderer.page(home_pt)
    assert '<link rel="canonical" href="https://exemplo.github.io/portfolio/">' in html
    assert 'hreflang="en" href="https://exemplo.github.io/portfolio/en/"' in html
    assert 'hreflang="x-default" href="https://exemplo.github.io/portfolio/"' in html
    assert '<a href="/portfolio/en/" lang="en" hreflang="en">English</a>' in html
