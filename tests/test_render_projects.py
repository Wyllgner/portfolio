import re
from pathlib import Path

import pytest
from conftest import edit
from project_samples import add_projects
from test_render import make_renderer


@pytest.fixture
def projects_content(content: Path) -> Path:
    add_projects(content, "teste2025")
    return content


def render(content: Path, out: Path, page: str, lang: str = "pt", slug: str = "") -> str:
    renderer = make_renderer(content, out)
    route = next(
        r
        for r in renderer.routes
        if r.page == page and r.lang == lang and (not slug or r.path.endswith(f"/{slug}/"))
    )
    return renderer.page(route)


def test_index_filters_by_area_and_says_so(projects_content: Path, tmp_path: Path) -> None:
    page = render(projects_content, tmp_path, "projects")
    assert "<title>Projetos · Ana Teste</title>" in page
    lede = '<span id="projetos-conta" aria-live="polite">2 projetos, todos com código aberto.'
    assert lede in page
    filters = re.findall(r'data-filter="(\w*)"(?: data-hash="(\w+)")?', page)
    assert filters == [("", ""), ("linguagem", "linguagem"), ("energia", "energia")]
    assert 'data-status="1 projeto em Energia, com código aberto."' in page
    rows = re.findall(r'<article class="proj[^"]*" id="([^"]+)" data-kind="(\w+)"', page)
    assert rows == [("classificacao", "linguagem"), ("carga", "energia")]


def test_only_a_project_with_text_links_its_title(projects_content: Path, tmp_path: Path) -> None:
    page = render(projects_content, tmp_path, "projects")
    case = 'href="/portfolio/projetos/carga/" aria-label="Estudo de caso: '
    case += 'Carga elétrica com incerteza"'
    assert case in page
    titles = re.findall(r'<h2 class="proj__title" id="[^"]+">(<a )?', page)
    assert titles == ["", "<a "]
    doi = '<a class="proj__paper" href="https://doi.org/10.1234/evento.2025.1">'
    assert doi in page
    edit(
        projects_content,
        "site.yaml",
        "published: [projects, ",
        "published: [projects, publications, ",
    )
    linked = render(projects_content, tmp_path / "2", "projects")
    assert '<a class="proj__paper" href="/portfolio/publicacoes/#teste2025">' in linked


def test_case_study_has_its_notebook_index_and_run_card(
    projects_content: Path, tmp_path: Path
) -> None:
    page = render(projects_content, tmp_path, "project", slug="carga")
    toc = page.split('class="case-toc"', 1)[1].split("</nav>", 1)[0]
    assert re.findall(r'href="#([^"]+)"', toc) == [
        "resultado",
        "o-problema",
        "validacao",
        "notas",
        "rodar",
    ]
    assert 'href="#rodar" data-land data-index-skip>Rode você mesmo</a>' in toc
    assert "Leitura de 1 min · set. 2023" in toc
    assert (
        '<pre class="run__cmd" id="rodar-cmd" tabindex="0"><code>git clone https://github.com/exemplo/carga</code></pre>'
        in page
    )
    body = 'class="case-body article article--case t-prose"'
    assert body + ' data-behavior="notes code-copy code-reveal"' in page
    assert 'aria-controls="fig-1-src"' in page and 'id="folha-codigo"' in page
    assert 'id="nota" popover="manual"' in page
    assert '<a class="case-next__link" href="/portfolio/projetos/">' in page
    assert "case-next__link--next" not in page


def test_unpublished_projects_have_no_pages(content: Path, tmp_path: Path) -> None:
    renderer = make_renderer(content, tmp_path)
    assert not [r for r in renderer.routes if r.page in ("projects", "project")]


def test_case_study_links_the_paper_pdf(projects_content: Path, tmp_path: Path) -> None:
    case = "code: https://github.com/exemplo/carga\n"
    edit(projects_content, "projects/carga/pt.md", case, case + "paper: teste2025\n")
    assert "PDF do artigo" not in render(projects_content, tmp_path, "project", slug="carga")
    (projects_content / "publications.yaml").write_text(
        "teste2025:\n  pdf: https://anais.exemplo.org/artigo/1\n", encoding="utf-8"
    )
    page = render(projects_content, tmp_path / "2", "project", slug="carga")
    row = '<a class="case-links__row" href="https://anais.exemplo.org/artigo/1">'
    assert row in page
    assert "<b>PDF do artigo</b><small>anais.exemplo.org</small>" in page
