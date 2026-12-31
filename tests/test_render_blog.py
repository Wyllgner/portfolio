import re
from pathlib import Path

import pytest
from blog_posts import ACTIVITY, add_activity, add_posts, publish
from test_render import make_renderer


@pytest.fixture
def blog_content(content: Path) -> Path:
    add_posts(content)
    return content


def render(content: Path, out: Path, page: str, lang: str = "pt", slug: str = "") -> str:
    renderer = make_renderer(content, out)
    route = next(
        r
        for r in renderer.routes
        if r.page == page and r.lang == lang and (not slug or r.path.endswith(f"/{slug}/"))
    )
    return renderer.page(route)


def test_index_leads_with_the_newest_essay(blog_content: Path, tmp_path: Path) -> None:
    page = render(blog_content, tmp_path, "blog")
    assert "<title>Blog · Ana Teste</title>" in page
    feed = 'href="/portfolio/blog/rss.xml"'
    assert (
        f'<link rel="alternate" type="application/rss+xml" title="Blog de Ana Teste" {feed}>'
        in page
    )
    cover = page.split('class="blog-cover"', 1)[1].split("</article>", 1)[0]
    assert (
        '<a href="/portfolio/blog/intervalos/">Por que o intervalo de previsão mente</a>' in cover
    )
    assert "<img" in cover
    years = re.findall(r'<h2 class="blog-year__title" id="blog-y(\d+)">', page)
    assert years == ["2026", "2025"]
    rows = re.findall(r'<li class="blog-row" data-kind="(\w+)">', page)
    assert rows == ["essay", "note", "essay"]
    filters = re.findall(r'data-filter="(\w*)"(?: data-hash="(\w+)")?', page)
    assert filters == [("", ""), ("essay", "ensaios"), ("note", "notas")]
    assert 'Notas <span class="filter__count num">1</span>' in page


def test_index_without_notes_has_no_filter(blog_content: Path, tmp_path: Path) -> None:
    page = render(blog_content, tmp_path, "blog", "en")
    assert 'data-behavior="filter"' not in page
    assert re.findall(r'<li class="blog-row" data-kind="(\w+)">', page) == ["essay"]
    assert 'href="/portfolio/en/blog/rss.xml"' in page


def test_essay_has_contents_abstract_notes_and_citation(blog_content: Path, tmp_path: Path) -> None:
    page = render(blog_content, tmp_path, "post", slug="intervalos")
    assert "<title>Por que o intervalo de previsão mente · Ana Teste</title>" in page
    toc = page.split('class="post-toc"', 1)[1].split("</nav>", 1)[0]
    assert re.findall(r'href="#([^"]+)"', toc) == [
        "resumo",
        "o-que-um-intervalo-promete",
        "como-medir-a-cobertura",
        "o-que-ainda-falha",
        "notas",
        "citar",
    ]
    assert '<span class="sec-num num">2</span><span>Como medir a cobertura</span>' in toc
    assert "<b>Palavras-chave</b> incerteza · calibração · conformal prediction" in page
    assert 'class="post-body article article--numbered t-prose"' in page
    assert '<li id="ref-1" tabindex="-1">' in page
    assert 'id="nota" popover="manual"' in page and 'id="folha-nota"' in page
    assert "TESTE, Ana. Por que o intervalo de previsão mente. <i>Blog de Ana Teste</i>, " in page
    related = page.split('class="post-related"', 1)[1].split("</nav>", 1)[0]
    links = re.findall(r'class="post-related__row" href="([^"]+)"', related)
    assert links == ["/portfolio/blog/cinco-linhas/", "/portfolio/blog/artigo-ao-codigo/"]


def test_note_is_one_column_without_abstract(blog_content: Path, tmp_path: Path) -> None:
    page = render(blog_content, tmp_path, "post", slug="cinco-linhas")
    assert 'class="post-grid post-grid--single"' in page
    assert 'id="sumario"' not in page and 'id="resumo"' not in page
    assert 'id="nota"' not in page and 'id="notas"' not in page
    assert '<span class="tag">' in page and "tag--blog" not in page.split("post-meta", 1)[1][:200]


def test_activity_joins_the_filter_but_not_the_cover(blog_content: Path, tmp_path: Path) -> None:
    add_activity(blog_content)
    page = render(blog_content, tmp_path, "blog")
    filters = re.findall(r'data-filter="(\w*)"(?: data-hash="(\w+)")?', page)
    assert filters == [
        ("", ""),
        ("essay", "ensaios"),
        ("note", "notas"),
        ("activity", "atividades"),
    ]
    assert 'Atividades <span class="filter__count num">1</span>' in page
    assert '<span class="tag tag--ink">Atividade</span>' in page


def test_blog_with_only_activities_has_no_cover_or_filter(content: Path, tmp_path: Path) -> None:
    add_activity(content)
    publish(content, "blog")
    page = render(content, tmp_path, "blog")
    assert 'data-behavior="filter"' not in page and "blog-cover" not in page
    assert "blog-list--notes" not in page


def test_activity_shows_its_facts(blog_content: Path, tmp_path: Path) -> None:
    add_activity(blog_content)
    page = render(blog_content, tmp_path, "post", slug="minicurso")
    facts = page.split('class="post-facts"', 1)[1].split("</section>", 1)[0]
    assert re.findall(r"<dt>([^<]+)</dt>", facts) == ["Evento", "Local", "Data", "Carga horária"]
    assert "Semana de Testes da Computação" in facts
    assert '<time datetime="2025-10-18">18 out. 2025</time>' in facts
    assert "4 horas" in facts
    assert 'href="https://exemplo.org/slides.pdf"' in facts
    assert 'id="resumo"' not in page


def test_activity_hides_the_facts_it_lacks(content: Path, tmp_path: Path) -> None:
    drop = re.compile(r"^(place|held|hours|slides): .*\n", re.M)
    add_activity(content, drop.sub("", ACTIVITY))
    publish(content, "blog")
    page = render(content, tmp_path, "post", slug="minicurso")
    facts = page.split('class="post-facts"', 1)[1].split("</section>", 1)[0]
    assert re.findall(r"<dt>([^<]+)</dt>", facts) == ["Evento"]
    assert "<a " not in facts


def test_english_post_has_apa_and_no_related(blog_content: Path, tmp_path: Path) -> None:
    page = render(blog_content, tmp_path, "post", "en", "intervalos")
    apa = "Teste, A. (2026, March 14). Why your prediction interval lies. "
    assert apa + "<i>Ana Teste\u2019s blog</i>." in page
    assert 'class="post-related"' not in page


def test_unpublished_blog_has_no_feed_link(content: Path, tmp_path: Path) -> None:
    page = render(content, tmp_path, "home")
    assert "application/rss+xml" not in page
