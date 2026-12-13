import re
from datetime import date
from pathlib import Path

import pytest
from conftest import edit, write
from jinja2 import UndefinedError

from builder.assets import Assets
from builder.build import I18N, STATIC, TEMPLATES
from builder.cv import Cv
from builder.derive import derive
from builder.i18n import load_i18n
from builder.load import load_site
from builder.models import YearMonth
from builder.render import Renderer, initials, year_month
from builder.routes import not_found_route, site_routes

CVS = {
    lang: Cv(lang, f"cv/ana-teste-cv-{lang}.pdf", b"", 2, YearMonth(2026, 12))
    for lang in ("pt", "en")
}


def make_renderer(
    content: Path, out: Path, cvs: dict | None = None, updated: date | None = None
) -> Renderer:
    site = load_site(content)
    assets = Assets(STATIC, out, site.config.base_path)
    assets.build()
    stats = derive(site, date(2026, 12, 10))
    strings = load_i18n(I18N)
    return Renderer(TEMPLATES, site, stats, strings, site_routes(site), assets, cvs, updated)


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


def test_each_page_loads_only_its_own_css(renderer: Renderer) -> None:
    for page, sheet in (("home", "home"), ("404", "not-found")):
        route = next(r for r in [*renderer.routes, not_found_route("pt")] if r.page == page)
        sheets = re.findall(r'<link rel="stylesheet" href="([^"]+)">', renderer.page(route))
        assert [s.rsplit("/css/", 1)[1] for s in sheets[:2]] == ["site.css", f"pages/{sheet}.css"]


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


def test_cv_button_appears_when_there_is_a_cv(content: Path, tmp_path: Path) -> None:
    assert "site-bar__cv" not in page_html(make_renderer(content, tmp_path / "a"), "home", "en")
    renderer = make_renderer(content, tmp_path / "b", CVS)
    html = page_html(renderer, "home", "en")
    assert re.search(r'href="/portfolio/cv/ana-teste-cv-en.pdf" download>.*Download CV', html, re.S)


def test_footer_has_year_license_and_source(renderer: Renderer) -> None:
    html = page_html(renderer, "home", "en")
    assert "© 2026 Ana Teste" in html
    assert 'href="https://creativecommons.org/licenses/by/4.0/deed.en" rel="license"' in html
    assert "Source code" not in html


def test_monogram_initials() -> None:
    assert initials("Wyllgner França de Amorim") == "WA"
    assert initials("ana") == "A"


@pytest.fixture
def path_content(content: Path) -> Path:
    edit(content, "site.yaml", "published: [home]", "published: [home, path]")
    return content


def path_page(content: Path, tmp_path: Path, lang: str = "pt", cvs: dict | None = None) -> str:
    renderer = make_renderer(content, tmp_path / "dist", cvs)
    return renderer.page(next(r for r in renderer.routes if r.key == "path" and r.lang == lang))


def test_year_month() -> None:
    strings = load_i18n(I18N)
    pt, en = (strings[lang]["date.months"].split() for lang in ("pt", "en"))
    assert len(pt) == len(en) == 12
    assert year_month(YearMonth(2025, 8), pt) == "ago. 2025"
    assert year_month(YearMonth(2025, 5), en) == "May 2025"
    assert year_month(YearMonth(2026), pt) == "2026"


def test_path_links_every_period_to_its_entry(path_content: Path, tmp_path: Path) -> None:
    content = path_content
    html = path_page(content, tmp_path)
    periods = re.findall(r'class="career-map__seg" href="#([\w-]+)"', html)
    entries = re.findall(r'class="cv-entry cv-entry--\w+" id="([\w-]+)" tabindex="-1"', html)
    assert sorted(periods) == sorted(entries) == ["empresa", "universidade", "universidade-2"]
    assert re.search(r'href="/portfolio/css/career-map\.\w+\.css"', html)
    assert '<time datetime="2023-07">jul. 2023</time> – hoje' in html
    assert '<time datetime="2020">2020</time> – <time datetime="2024">2024</time>' in html
    assert re.search(r'site-bar__title only-phone" aria-hidden="true">Trajetória<', html)


def test_path_in_english(path_content: Path, tmp_path: Path) -> None:
    content = path_content
    html = path_page(content, tmp_path, "en")
    assert 'id="experience"' in html
    assert '<time datetime="2023-07">Jul 2023</time> – present' in html
    assert "<title>Path · Ana Teste</title>" in html


def test_path_highlights_follow_the_data(path_content: Path, tmp_path: Path) -> None:
    content = path_content
    html = path_page(content, tmp_path)
    assert 'id="destaques"' not in html
    assert 'href="#destaques"' not in html

    edit(content, "awards.yaml", "  year: 2025\n", "  year: 2025\n  highlight: true\n")
    html = path_page(content, tmp_path / "2")
    assert 'href="#destaques"' in html
    assert "Os prêmios que melhor resumem a pesquisa." in html
    assert "Um Artigo" not in html

    write(content, "publications.yaml", "teste2025:\n  highlight: true\n")
    html = path_page(content, tmp_path / "3")
    assert "As publicações e os prêmios que melhor resumem a pesquisa." in html
    assert re.search(r"Um Artigo</a></p>.*tag--award\">Menção honrosa<", html, re.S)
    assert '<a href="https://doi.org/10.1234/evento.2025.1">Um Artigo</a>' in html
    assert '<p class="highlights__name">Menção honrosa</p>' in html

    edit(content, "site.yaml", "published: [home, path]", "published: [home, path, publications]")
    html = path_page(content, tmp_path / "4")
    assert '<a href="/portfolio/publicacoes/#teste2025">Um Artigo</a>' in html
    assert '<a href="/portfolio/publicacoes/#a-evento-2025">Menção honrosa</a>' in html


def test_path_contact(path_content: Path, tmp_path: Path) -> None:
    content = path_content
    html = path_page(content, tmp_path)
    assert "mailto:" not in html
    assert '<a href="https://github.com/exemplo" rel="me">Código e repositórios' in html
    assert "LinkedIn" not in html

    edit(content, "profile.yaml", 'email: ""', "email: ana@exemplo.com")
    html = path_page(content, tmp_path / "2")
    assert 'href="mailto:ana@exemplo.com"' in html
    assert 'data-copy="ana@exemplo.com" data-copy-select="#contact-email"' in html


def test_path_download_block(path_content: Path, tmp_path: Path) -> None:
    content = path_content
    assert "cv-download" not in path_page(content, tmp_path)

    html = path_page(content, tmp_path / "2", cvs=CVS)
    assert re.search(
        r'class="button button--md" href="/portfolio/cv/ana-teste-cv-pt.pdf" download>', html
    )
    english = '<a href="/portfolio/cv/ana-teste-cv-en.pdf" hreflang="en" download>versão em inglês'
    assert f"2 páginas · atualizado em dez. 2026 · {english}</a>" in html
    assert '<b class="group__title">Versão em inglês</b>' in html

    html = path_page(content, tmp_path / "3", "en", {"en": CVS["en"]})
    assert "2 pages · updated Dec 2026</p>" in html
    assert "Portuguese version" not in html
