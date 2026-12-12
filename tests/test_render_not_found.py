import re
from pathlib import Path

from conftest import edit
from test_render import make_renderer


def not_found(content: Path, out: Path) -> str:
    return make_renderer(content, out).not_found()


def test_one_file_with_both_languages(content: Path, tmp_path: Path) -> None:
    page = not_found(content, tmp_path)
    head, body = page.split("</head>")
    assert '<html lang="pt-BR">' in head
    assert "<title>Página não encontrada · Ana Teste</title>" in head
    assert '<meta name="robots" content="noindex">' in head
    assert "canonical" not in head and "hreflang" not in head
    english = body.split('<template data-lang="en" data-prefix="/portfolio/en/"')[1]
    assert english.startswith(' data-title="Page not found · Ana Teste">')
    assert body.count("<h1 ") == 2
    assert "Esta página ficou fora do intervalo." in body.split("<template")[0]
    assert "This page fell outside the interval." in english


def test_language_switch_goes_to_the_other_home(content: Path, tmp_path: Path) -> None:
    pt, en = not_found(content, tmp_path).split('<template data-lang="en"')
    assert 'class="lang-switch__item" href="/portfolio/en/" lang="en"' in pt
    assert 'class="lang-switch__item" href="/portfolio/" lang="pt-BR"' in en
    assert "site-bar--orphan" in pt and "site-bar--orphan" in en


def test_reads_the_address_from_routes(content: Path, tmp_path: Path) -> None:
    page = not_found(content, tmp_path)
    assert re.search(
        r'<div class="nf" data-behavior="not-found" data-routes="/portfolio/routes.json" '
        r'data-base="/portfolio/" data-lang="pt">',
        page,
    )
    assert 'data-lang="en">' in page.split("<template data-lang=")[1]
    for name in ("page", "item", "row", "tiles"):
        assert page.count(f'<template data-for="{name}">') == 2


def test_section_paths_are_the_published_ones(content: Path, tmp_path: Path) -> None:
    assert "nf-paths" not in not_found(content, tmp_path / "a")
    edit(content, "site.yaml", "published: [home]", "published: [home, path, recruiters]")
    pt = not_found(content, tmp_path / "b").split("<template data-lang=")[0]
    paths = pt.split('<nav class="nf-paths')[1].split("</nav>")[0]
    assert re.findall(r'<a [^>]*href="([^"]+)"', paths) == [
        "/portfolio/trajetoria/",
        "/portfolio/recrutadores/",
    ]
    assert "Pesquisa e indústria desde 2020, e o CV" in paths
    menu = pt.split('<nav class="site-nav')[1].split("</nav>")[0]
    assert "Trajetória" in menu and "aria-current" not in menu
