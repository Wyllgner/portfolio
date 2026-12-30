import re
from pathlib import Path

import pytest
from blog_posts import add_posts
from conftest import edit
from project_samples import add_projects
from test_render import CVS, make_renderer


def home(content: Path, out: Path, lang: str = "pt", **options: object) -> str:
    renderer = make_renderer(content, out, **options)  # type: ignore[arg-type]
    route = next(r for r in renderer.routes if r.key == "home" and r.lang == lang)
    return renderer.page(route)


def test_top_comes_from_the_profile(content: Path, tmp_path: Path) -> None:
    page = home(content, tmp_path)
    assert "<title>Ana Teste · Cientista de dados</title>" in page
    assert '<h1 class="hero__name" id="home-name">Ana Teste</h1>' in page
    assert '<p class="hero__role">Cientista de dados · Recife</p>' in page
    assert '<p class="hero__headline">Pesquisa e indústria.</p>' in page
    assert re.search(r'<img src="[^"]+\.jpg"[^>]*alt="Retrato"[^>]*fetchpriority="high"', page)
    assert 'class="site-bar site-bar--cover"' in page


def test_proofs_count_and_stay_put_without_a_page(content: Path, tmp_path: Path) -> None:
    page = home(content, tmp_path)
    assert (
        '<p class="proof proof--pub"><strong class="proof__n num">1</strong>'
        '<span class="proof__label">artigo revisado por pares</span></p>'
    ) in page
    assert '<span class="proof__label">prêmio</span></p>' in page
    assert "popover" not in page.split("</main>")[0].split('class="hero')[1].split("</section>")[0]
    assert 'id="prova-artigos"' not in page


def test_proofs_open_lists_when_there_is_somewhere_to_go(content: Path, tmp_path: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, path]")
    edit(content, "profile.yaml", "links: {", 'links: { scholar: "https://scholar.google.com/x", ')
    edit(content, "awards.yaml", "year: 2025\n", "year: 2025\n  highlight: true\n")
    page = home(content, tmp_path)
    assert re.search(
        r'<a class="proof proof--pub" href="https://scholar.google.com/x" '
        r'data-behavior="popover sheet" data-popover="prova-artigos" '
        r'data-sheet="prova-artigos-folha">',
        page,
    )
    assert 'class="proof proof--award" href="/portfolio/trajetoria/#destaques"' in page
    popover = page.split('id="prova-artigos"')[1].split("</div>\n</div>")[0]
    assert '<span class="popover__count">1 em conferência</span>' in page
    assert 'href="https://doi.org/10.1234/evento.2025.1"' in page
    assert "Um Artigo" in popover and "Aceito" not in popover
    assert "Ver todas no Google Scholar" in page
    assert '<h2 class="sheet__title" id="prova-premios-folha-title">1 prêmio</h2>' in page
    assert "Desde 2025" in page


def test_now_strip_and_cv(content: Path, tmp_path: Path) -> None:
    page = home(content, tmp_path, cvs=CVS)
    assert '<time class="now__month" datetime="2026-12">dez. 2026</time>' in page
    assert 'class="now__live"' in page
    assert '<dd class="strip__value">4 anos</dd>' in page
    assert '<dd class="strip__value">Recife</dd><div' not in page
    assert '<dd class="strip__value">Português</dd>' in page
    assert page.count('href="/portfolio/cv/ana-teste-cv-pt.pdf" download') == 3
    assert "PDF · 2 páginas · atualizado em dez. 2026" in page


def test_path_section_only_when_published(content: Path, tmp_path: Path) -> None:
    assert "home-path-title" not in home(content, tmp_path / "a")
    edit(content, "site.yaml", "published: [home]", "published: [home, path]")
    page = home(content, tmp_path / "b", cvs=CVS)
    assert 'class="career-map__seg" href="/portfolio/trajetoria/#universidade"' in page
    assert "Os dois caminhos lado a lado, desde 2020." in page
    assert 'class="text-link" href="/portfolio/trajetoria/">Ver online' in page


@pytest.mark.parametrize("lang", ["pt", "en"])
def test_contact(content: Path, tmp_path: Path, lang: str) -> None:
    page = home(content, tmp_path, lang)
    assert "mailto:" not in page
    assert '<a class="home-contact__link" href="https://github.com/exemplo">GitHub' in page
    edit(content, "profile.yaml", 'email: ""', "email: ana@exemplo.com")
    page = home(content, tmp_path / "email", lang)
    assert 'href="mailto:ana@exemplo.com">ana@exemplo.com</a>' in page
    assert 'data-copy="ana@exemplo.com" data-copy-select="#home-email"' in page
    reply = {"pt": "Respondo em até 2 dias úteis.", "en": "I reply within 2 business days."}
    assert reply[lang] in page


def test_recruiter_entries_only_when_the_page_exists(content: Path, tmp_path: Path) -> None:
    page = home(content, tmp_path / "a")
    assert 'class="ribbon' not in page and "capsule" not in page and "hero__rec" not in page
    edit(content, "site.yaml", "published: [home]", "published: [home, recruiters]")
    page = home(content, tmp_path / "b")
    assert re.search(
        r'<aside class="ribbon only-desktop" aria-label="Para recrutadores">'
        r'<a class="ribbon__link" href="/portfolio/recrutadores/">',
        page,
    )
    assert '<a class="capsule" href="/portfolio/recrutadores/">Versão rápida' in page
    assert (
        'class="button button--lg button--soft hero__rec-button" href="/portfolio/recrutadores/"'
        in page
    )
    renderer = make_renderer(content, tmp_path / "c")
    route = next(r for r in renderer.routes if r.key == "recruiters" and r.lang == "pt")
    assert 'class="ribbon' not in renderer.page(route)


def test_cv_sheet(content: Path, tmp_path: Path) -> None:
    assert 'id="folha-cv"' not in home(content, tmp_path / "a")
    edit(content, "site.yaml", "published: [home]", "published: [home, path, recruiters]")
    page = home(content, tmp_path / "b", "en", cvs=CVS)
    assert '<dialog class="sheet" id="folha-cv"' in page
    assert 'class="button site-bar__cv" href="/portfolio/cv/ana-teste-cv-en.pdf" download ' in page
    assert 'data-sheet="folha-cv"' in page.split('class="button site-bar__cv"')[1].split(">")[0]
    sheet = page.split('id="folha-cv"')[1].split("</dialog>")[0]
    assert '<input type="radio" name="cv-lang" value="en" checked>English' in sheet
    assert '<input type="radio" name="cv-lang" value="pt">Português' in sheet
    downloads = re.findall(
        r'data-cv-lang="(\w+)" href="([^"]+)" hreflang="([\w-]+)" download', sheet
    )
    assert downloads == [
        ("pt", "/portfolio/cv/ana-teste-cv-pt.pdf", "pt-BR"),
        ("en", "/portfolio/cv/ana-teste-cv-en.pdf", "en"),
    ]
    rows = re.findall(r'<a class="group__row" href="([^"]+)">', sheet)
    assert rows[:2] == ["/portfolio/en/recruiters/", "/portfolio/en/path/"]
    assert rows[2] == (
        "mailto:?subject=Ana%20Teste%20%E2%80%93%20CV"
        "&amp;body=https%3A//exemplo.github.io/portfolio/cv/ana-teste-cv-en.pdf"
    )


def test_bar_cv_downloads_directly_elsewhere(content: Path, tmp_path: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, recruiters]")
    renderer = make_renderer(content, tmp_path, cvs=CVS)
    route = next(r for r in renderer.routes if r.key == "recruiters" and r.lang == "pt")
    bar = renderer.page(route).split('class="button site-bar__cv"')[1].split("</a>")[0]
    assert "data-sheet" not in bar


def test_sections_wait_for_their_pages(content: Path, tmp_path: Path) -> None:
    page = home(content, tmp_path)
    for section in ("home-work-title", "home-pubs-title", "home-blog-title"):
        assert section not in page
    rail = page.split('class="rail"', 1)[1].split("</nav>", 1)[0]
    assert re.findall(r'href="#([^"]+)"', rail) == ["topo", "contato"]


def test_publications_section_lands_on_the_record(content: Path, tmp_path: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, publications]")
    page = home(content, tmp_path)
    desktop = page.split('id="home-pubs-title"', 1)[1].split("</section>", 1)[0]
    assert '<a href="/portfolio/publicacoes/#teste2025">Um Artigo</a>' in desktop
    assert "<b>Ana Teste</b>, Bia Outra" in desktop
    assert "Anais do Evento 2025 · Conferência" in desktop
    assert '<span class="tag tag--award">Menção honrosa</span>' in desktop
    assert 'href="https://doi.org/10.1234/evento.2025.1" aria-label="DOI · Um Artigo"' in desktop
    assert ">Ver as 2 publicações" in desktop
    assert 'href="/portfolio/publicacoes/#premios">Ver o prêmio' in desktop
    phone = page.split('id="home-pubs-phone-title"', 1)[1].split("</section>", 1)[0]
    assert 'class="group__row" href="/portfolio/publicacoes/#teste2025"' in phone
    assert "Mais " not in phone

    popover = page.split('id="prova-artigos"', 1)[1].split("</ul>", 1)[0]
    assert 'href="/portfolio/publicacoes/#teste2025"' in popover
    awards = page.split('id="prova-premios"', 1)[1].split("</div>\n</div>", 1)[0]
    assert 'href="/portfolio/publicacoes/#a-evento-2025"' in awards
    assert 'href="/portfolio/publicacoes/#premios">Ver todos os prêmios' in awards
    rail = page.split('class="rail"', 1)[1].split("</nav>", 1)[0]
    assert re.findall(r'href="#([^"]+)"', rail) == ["topo", "publicacoes", "contato"]


def test_work_and_blog_sections(content: Path, tmp_path: Path) -> None:
    add_projects(content, "teste2025")
    add_posts(content)
    page = home(content, tmp_path)
    work = page.split('id="home-work-title"', 1)[1].split("</section>", 1)[0]
    cards = re.findall(r'<h3 class="work-card__title"><a href="([^"]+)">([^<]+)</a>', work)
    assert cards == [
        ("/portfolio/projetos/#classificacao", "Classificação de textos curtos"),
        ("/portfolio/projetos/carga/", "Carga elétrica com incerteza"),
    ]
    assert 'class="work work--2"' in work
    assert (
        'class="tag tag--pub work-card__paper" href="https://doi.org/10.1234/evento.2025.1"' in work
    )
    assert ">Estudo de caso<" not in work
    assert 'href="/portfolio/projetos/"' in work

    blog = page.split('id="home-blog-title"', 1)[1].split("</section>", 1)[0]
    posts = re.findall(r'<a class="home-post" href="([^"]+)"', blog)
    assert posts[0] == "/portfolio/blog/intervalos/" and len(posts) == 3
    assert '<span class="tag tag--blog">Ensaio</span>' in blog
    rail = page.split('class="rail"', 1)[1].split("</nav>", 1)[0]
    assert re.findall(r'href="#([^"]+)"', rail) == ["topo", "trabalho", "blog", "contato"]


def test_project_shows_its_scene_and_award(content: Path, tmp_path: Path) -> None:
    add_projects(content, "teste2025")
    assert "motion-toggle" not in home(content, tmp_path)
    edit(content, "projects/classificacao/pt.md", "art: capa.png", "scene: tokenaudit")
    page = home(content, tmp_path / "2")
    lead = page.split('class="work-card work-card--lead"', 1)[1].split("</article>", 1)[0]
    assert '<svg class="scene"' in lead and "work-card__proof" not in lead
    assert "<b>Menção honrosa</b> <small>Evento 2025</small>" in lead
    assert '<p class="work-card__finding">Separa textos curtos por assunto.</p>' in lead
    assert "motion-toggle" in page


def test_lead_project_opens_its_case_study(content: Path, tmp_path: Path) -> None:
    add_projects(content, "teste2025")
    edit(content, "projects/carga/pt.md", "date: 2023-09-01", "date: 2025-09-01")
    page = home(content, tmp_path, "pt")
    lead = page.split('class="work-card work-card--lead"', 1)[1].split("</article>", 1)[0]
    assert 'href="/portfolio/projetos/carga/"><span>' not in lead
    assert '<a class="text-link" href="/portfolio/projetos/carga/">Estudo de caso' in lead
    assert '<a class="text-link" href="https://github.com/exemplo/carga">Código no GitHub' in lead
