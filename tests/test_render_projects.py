import re
from pathlib import Path

import pytest
from conftest import edit
from project_samples import add_projects
from test_render import make_renderer

from builder.build import TEMPLATES
from builder.load import ContentError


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


def test_index_has_a_card_per_project(projects_content: Path, tmp_path: Path) -> None:
    page = render(projects_content, tmp_path, "projects")
    assert "<title>Projetos · Ana Teste</title>" in page
    assert "2 projetos, todos com código aberto.</p>" in page
    assert re.findall(r'<li class="proj[^"]*" id="([^"]+)"', page) == ["classificacao", "carga"]
    assert '<p class="proj__result">Separa textos curtos por assunto.</p>' in page
    assert '<p class="proj__result">Intervalos de 90% que cobrem 89% das horas.</p>' in page
    assert page.count('<div class="proj__cover">') == 1, "só um dos dois tem capa"
    assert 'aria-label="Código de Carga elétrica com incerteza no GitHub"' in page


def test_card_name_stops_at_the_colon(projects_content: Path, tmp_path: Path) -> None:
    title = "title: Carga elétrica com incerteza"
    edit(projects_content, "projects/carga/pt.md", title, 'title: "Carga: com incerteza"')
    page = render(projects_content, tmp_path, "projects")
    assert '<a href="/portfolio/projetos/carga/">Carga</a></h2>' in page


def test_card_without_art_shows_the_figure(projects_content: Path, tmp_path: Path) -> None:
    edit(projects_content, "projects/classificacao/pt.md", "art: capa.png\n", "")
    page = render(projects_content, tmp_path, "projects")
    assert "proj__cover--figure" in page and 'alt="F1 por número de rótulos"' in page


def test_card_of_an_awarded_paper_wears_the_medal(projects_content: Path, tmp_path: Path) -> None:
    page = render(projects_content, tmp_path, "projects")
    awarded, plain = page.split('<li class="proj')[1:]
    assert 'class="rosette"' in awarded
    assert '<p class="proj__award"><b>Menção honrosa</b> <span>Evento 2025</span></p>' in awarded
    assert "rosette" not in plain and "proj__award" not in plain


SCENES = sorted(p.stem for p in (TEMPLATES / "scenes").glob("[!_]*.html"))


@pytest.mark.parametrize("scene", SCENES)
def test_card_draws_its_scene(projects_content: Path, tmp_path: Path, scene: str) -> None:
    edit(projects_content, "projects/classificacao/pt.md", "art: capa.png", f"scene: {scene}")
    page = render(projects_content, tmp_path, "projects")
    drawing = page.split(f'<svg class="scene scene--{scene}"', 1)[1].split("</svg>", 1)[0]
    assert 'aria-hidden="true"' in drawing and "scene__badge" in drawing
    assert "style=" not in drawing, "a política de segurança recusa estilo no HTML"


@pytest.mark.parametrize("scene", ["nao-existe", "../pages/home"])
def test_unknown_scene_is_a_content_error(
    projects_content: Path, tmp_path: Path, scene: str
) -> None:
    edit(projects_content, "projects/classificacao/pt.md", "art: capa.png", f"scene: {scene}")
    with pytest.raises(ContentError, match="scene"):
        render(projects_content, tmp_path, "projects")


def test_only_a_project_with_text_links_its_title(projects_content: Path, tmp_path: Path) -> None:
    page = render(projects_content, tmp_path, "projects")
    assert '<a href="/portfolio/projetos/carga/">' in page
    titles = re.findall(r'<h2 class="proj__title">(<a )?', page)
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
        "resumo",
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
