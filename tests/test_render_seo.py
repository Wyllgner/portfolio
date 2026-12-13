import json
import re
from pathlib import Path

import pytest
from blog_posts import add_posts
from conftest import edit
from project_samples import add_projects
from test_render import make_renderer

from builder.render import Renderer


def render(renderer: Renderer, page: str, lang: str = "pt") -> str:
    route = next(r for r in renderer.routes if r.page == page and r.lang == lang)
    return renderer.page(route)


def meta(html: str, prop: str) -> str:
    found = re.search(rf'<meta property="{prop}" content="([^"]*)">', html)
    assert found, prop
    return found[1]


def structured(html: str) -> dict:
    found = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    assert len(found) == 1
    return json.loads(found[0])


@pytest.fixture
def full(content: Path) -> Path:
    add_posts(content)
    add_projects(content, "teste2025")
    edit(content, "site.yaml", "published: [", "published: [publications, path, recruiters, ")
    return content


def test_each_page_has_its_own_card(full: Path, tmp_path: Path) -> None:
    out = tmp_path / "dist"
    renderer = make_renderer(full, out)
    cards = {}
    for route in renderer.routes:
        html = renderer.page(route)
        image = meta(html, "og:image")
        assert image.startswith("https://exemplo.github.io/portfolio/img/og/")
        assert (out / image.removeprefix("https://exemplo.github.io/portfolio/")).is_file()
        cards[route.lang, route.path] = image
    assert len(set(cards.values())) == len(cards)


def test_card_alt_names_the_headline_or_the_title(full: Path, tmp_path: Path) -> None:
    renderer = make_renderer(full, tmp_path / "dist")
    home = meta(render(renderer, "home"), "og:image:alt")
    assert (
        home == "Retrato de Ana Teste ao lado do nome, do cargo e da frase “Pesquisa e indústria.”"
    )
    pubs = meta(render(renderer, "publications", "en"), "og:image:alt")
    assert pubs.endswith("the role and the title “Publications and awards”")


def test_404_shares_the_home_card(full: Path, tmp_path: Path) -> None:
    renderer = make_renderer(full, tmp_path / "dist")
    home = render(renderer, "home")
    route = next(r for r in renderer.routes if r.page == "home" and r.lang == "pt")
    assert renderer.share_image(route).url == meta(home, "og:image")
    assert len(renderer._cards) == 1


def test_post_and_project_cards_say_what_they_are(full: Path, tmp_path: Path) -> None:
    renderer = make_renderer(full, tmp_path / "dist")
    posts = [r for r in renderer.routes if r.page == "post" and r.lang == "pt"]
    post = renderer.share_card(next(r for r in posts if r.path.endswith("/intervalos/")))
    assert (post.kind, post.title) == ("entry", "Por que o intervalo de previsão mente")
    assert post.eyebrow == "Ensaio · 14 mar. 2026"
    project = next(r for r in renderer.routes if r.page == "project" and r.lang == "pt")
    card = renderer.share_card(project)
    assert card.kind == "entry"
    assert card.eyebrow.startswith("Projeto · ")


def test_home_describes_the_person(full: Path, tmp_path: Path) -> None:
    renderer = make_renderer(full, tmp_path / "dist")
    html = render(renderer, "home", "en")
    data = structured(html)
    assert data["@type"] == "ProfilePage"
    assert data["url"] == "https://exemplo.github.io/portfolio/en/"
    person = data["mainEntity"]
    assert person["@id"] == "https://exemplo.github.io/portfolio/#person"
    assert person["name"] == "Ana Teste"
    assert person["jobTitle"] == "Data scientist"
    assert person["sameAs"] == ["https://github.com/exemplo"]
    assert person["worksFor"] == [{"@type": "Organization", "name": "Universidade"}]
    assert person["alumniOf"] == [{"@type": "EducationalOrganization", "name": "Universidade"}]
    assert person["image"].startswith("https://exemplo.github.io/portfolio/img/retrato-")
    assert meta(html, "og:type") == "website"


def test_post_is_a_blog_posting(full: Path, tmp_path: Path) -> None:
    renderer = make_renderer(full, tmp_path / "dist")
    route = next(r for r in renderer.routes if r.page == "post" and r.path.endswith("/intervalos/"))
    html = renderer.page(route)
    data = structured(html)
    assert data["@type"] == "BlogPosting"
    assert data["headline"] == "Por que o intervalo de previsão mente"
    assert data["datePublished"] == "2026-03-14"
    assert data["inLanguage"] == "pt-BR"
    assert data["keywords"] == "incerteza, calibração, conformal prediction"
    assert data["image"] == meta(html, "og:image")
    assert data["author"]["@id"] == "https://exemplo.github.io/portfolio/#person"
    assert meta(html, "og:type") == "article"
    assert meta(html, "article:published_time") == "2026-03-14"


def test_project_is_an_article(full: Path, tmp_path: Path) -> None:
    renderer = make_renderer(full, tmp_path / "dist")
    route = next(r for r in renderer.routes if r.page == "project")
    data = structured(renderer.page(route))
    assert data["@type"] == "Article"
    assert "keywords" not in data


def test_sections_have_no_structured_data(full: Path, tmp_path: Path) -> None:
    renderer = make_renderer(full, tmp_path / "dist")
    assert "application/ld+json" not in render(renderer, "publications")


def test_json_ld_cannot_close_the_script(full: Path, tmp_path: Path) -> None:
    edit(full, "profile.yaml", "name: Ana Teste", 'name: "Ana </script><b>Teste"')
    html = render(make_renderer(full, tmp_path / "dist"), "home")
    block = html.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0]
    assert "<" not in block
    assert structured(html)["mainEntity"]["name"] == "Ana </script><b>Teste"
