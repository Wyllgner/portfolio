import re
from pathlib import Path

import pytest
from conftest import edit
from test_render import make_renderer


@pytest.fixture
def pub_content(content: Path) -> Path:
    edit(content, "site.yaml", "published: [home]", "published: [home, publications]")
    return content


def pub_page(content: Path, out: Path, lang: str = "pt") -> str:
    renderer = make_renderer(content, out)
    route = next(r for r in renderer.routes if r.key == "publications" and r.lang == lang)
    return renderer.page(route)


def section(page: str, anchor: str) -> str:
    return page.split(f'id="{anchor}"', 1)[1].split("</section>", 1)[0]


def test_papers_by_year_with_their_awards(pub_content: Path, tmp_path: Path) -> None:
    page = pub_page(pub_content, tmp_path)
    assert "<title>Publicações e prêmios · Ana Teste</title>" in page
    assert "1 artigo revisado por pares e 1 prêmio. <span>Confiabilidade.</span>" in page
    index = re.findall(r'class="record-index__link" href="#([^"]+)"', page)
    assert index == ["y2026", "y2025", "premios"]
    paper = section(page, "y2025").split('id="teste2025"', 1)[1].split("</li>", 1)[0]
    assert '<p class="paper__authors"><b>Ana Teste</b>, Bia Outra</p>' in paper
    assert 'href="#a-evento-2025" data-land>Menção honrosa</a>' in paper
    assert "Anais do Evento<small>Conferência</small>" in paper
    doi = 'href="https://doi.org/10.1234/evento.2025.1" aria-label="DOI · Um Artigo">DOI</a>'
    assert doi in paper
    accepted = section(page, "y2026")
    assert "<small>Conferência · a publicar</small>" in accepted
    assert "DOI" not in accepted.split('class="paper__open"')[0]
    assert 'href="#teste2026" data-behavior="sheet" data-sheet="folha-teste2026"' in accepted


def test_awards_point_back_to_their_paper(pub_content: Path, tmp_path: Path) -> None:
    page = pub_page(pub_content, tmp_path)
    awards = section(page, "premios")
    assert '<p class="record-awards__sub">1 prêmio em 2025</p>' in awards
    assert '<h3 class="award-group__title">Por artigos</h3>' in awards
    assert "Em competições" not in awards
    assert '<li class="award" id="a-evento-2025" tabindex="-1">' in awards
    see = 'href="#teste2025" data-land data-behavior="sheet" data-sheet="folha-teste2025"'
    assert see in awards
    sheet = page.split('<dialog class="sheet" id="folha-teste2025"', 1)[1].split("</dialog>")[0]
    assert "Anais do Evento · Conferência" in sheet
    assert 'href="#a-evento-2025" data-land>' in sheet
    assert "Ver na lista de prêmios" in sheet


def test_highlights_pdf_and_english(pub_content: Path, tmp_path: Path) -> None:
    (pub_content / "publications.yaml").write_text(
        "teste2025:\n  highlight: true\n  pdf: https://exemplo.org/artigo.pdf\n"
        "  why: { pt: Por que importa., en: Why it matters. }\n"
        "  venue: { pt: EVT 2025, en: EVT 2025 }\n"
    )
    page = pub_page(pub_content, tmp_path, "en")
    assert "<title>Publications and awards · Ana Teste</title>" in page
    feat = section(page, "highlights")
    assert '<span class="tag tag--pub">EVT 2025</span>' in feat
    assert '<p class="paper__why">Why it matters.</p>' in feat
    assert 'href="https://exemplo.org/artigo.pdf" aria-label="PDF · Um Artigo">PDF</a>' in feat
    assert 'href="#highlights" aria-label="Highlights"' in page
    assert re.findall(r'class="record-index__link" href="#([^"]+)"', page)[0] == "highlights"
    assert "Open PDF</a>" in page
    assert '<h3 class="award-group__title">For papers</h3>' in page
