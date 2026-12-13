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
