from pathlib import Path

import pytest
from blog_posts import add_posts

from builder.blog import citation, posts, reading_minutes
from builder.build import I18N
from builder.i18n import load_i18n
from builder.load import load_site

MONTHS = load_i18n(I18N)["pt"]["date.months"].split()
URL = "https://exemplo.github.io/portfolio/blog/intervalos/"


@pytest.fixture
def blog_content(content: Path) -> Path:
    add_posts(content)
    return content


def test_reading_time_counts_words_at_200_a_minute() -> None:
    assert reading_minutes("") == 1
    assert reading_minutes("palavra " * 450) == 2
    assert reading_minutes("palavra " * 1000) == 5


def test_posts_of_each_language_newest_first(blog_content: Path) -> None:
    site = load_site(blog_content)
    assert [p.doc.slug for p in posts(site, "pt")] == [
        "intervalos",
        "cinco-linhas",
        "artigo-ao-codigo",
    ]
    assert [p.doc.slug for p in posts(site, "en")] == ["intervalos"]
    assert [p.kind for p in posts(site, "pt")] == ["essay", "note", "essay"]


def test_citation_in_abnt_apa_and_bibtex(blog_content: Path) -> None:
    site = load_site(blog_content)
    pt = citation(posts(site, "pt")[0], "Ana Teste", "Blog de Ana Teste", URL, MONTHS)
    assert pt.text == (
        "TESTE, Ana. Por que o intervalo de previsão mente. Blog de Ana Teste, "
        f"14 mar. 2026. Disponível em: {URL}."
    )
    assert pt.source == "Blog de Ana Teste"
    assert pt.bibtex.startswith("@misc{teste2026intervalos,\n  author = {Ana Teste},")
    assert f"  url    = {{{URL}}}\n}}" in pt.bibtex
    en = citation(posts(site, "en")[0], "Ana Maria Teste", "Ana's blog", URL, MONTHS)
    assert en.text == (
        "Teste, A. M. (2026, March 14). Why your prediction interval lies. Ana's blog. " + URL
    )
