import html
import re
from datetime import date
from pathlib import Path

import pytest
from conftest import edit
from test_render import CVS, make_renderer

from builder.render import day_month_year


@pytest.fixture
def rec_content(content: Path) -> Path:
    edit(content, "site.yaml", "published: [home]", "published: [home, recruiters]")
    return content


def rec_page(content: Path, out: Path, lang: str = "pt", **options: object) -> str:
    renderer = make_renderer(content, out, **options)  # type: ignore[arg-type]
    route = next(r for r in renderer.routes if r.key == "recruiters" and r.lang == lang)
    return renderer.page(route)


def summary_text(page: str) -> str:
    match = re.search(r'class="copy rec-card__copy" data-behavior="copy" data-copy="([^"]*)"', page)
    assert match
    return html.unescape(match.group(1))


def test_summary_comes_from_the_data(rec_content: Path, tmp_path: Path) -> None:
    page = rec_page(rec_content, tmp_path)
    assert '<h1 class="t-page-title">Ana Teste em 30 segundos.</h1>' in page
    assert "<b>Cientista de dados, 4 anos de experiência.</b>" in page
    summary = page.split('<dl class="spec" id="resumo">')[1].split("</dl>")[0]
    terms = re.findall(r'<dt class="spec__term">([^<]+)</dt>', summary)
    assert terms == ["Busco", "Onde", "Regime", "Disponível", "Experiência", "Idiomas"]
    assert '<p>Remoto.</p><p class="spec__more">Base em Recife.</p>' in summary
    assert "<p>30 dias depois da proposta.</p>" in summary
    assert "4 anos de experiência, pesquisa e indústria lado a lado desde 2020." in summary
    assert "<p>Português (nativo).</p>" in summary
    assert '<td class="num">6 anos</td>' in page
    assert "1 artigo revisado por pares e 1 prêmio. Mais 1 aceito para publicação." in page
    assert "Trajetória completa" not in page
    assert 'class="site-bar__back only-phone" href="/portfolio/"' in page
    assert '<span class="sr-only">Voltar para </span>Início' in page


def test_only_the_actions_that_exist(rec_content: Path, tmp_path: Path) -> None:
    page = rec_page(rec_content, tmp_path)
    assert "Marcar" not in page
    assert "mailto:" not in page
    assert "rec-card__cv" not in page
    assert "Atualizado em" not in page
    assert summary_text(page).endswith(
        "\n\nPágina: https://exemplo.github.io/portfolio/recrutadores/"
    )


def test_booking_email_and_cv(rec_content: Path, tmp_path: Path) -> None:
    content = rec_content
    edit(content, "profile.yaml", 'url: ""', 'url: "https://cal.com/ana/20"')
    edit(content, "profile.yaml", 'email: ""', "email: ana@exemplo.com")
    page = rec_page(content, tmp_path, cvs=CVS, updated=date(2026, 12, 10))
    assert re.search(
        r'href="https://cal.com/ana/20" target="_blank" rel="noopener">.*Marcar 20 minutos',
        page,
        re.S,
    )
    assert "20 minutos por vídeo, na agenda on-line." in page
    assert 'class="button button--md button--white rec-card__cv"' in page
    assert 'data-copy="ana@exemplo.com" data-copy-select="#rec-email-card"' in page
    assert "Atualizado em 10 dez. 2026" in page
    assert summary_text(page).endswith(
        "E-mail: ana@exemplo.com\n"
        "CV: https://exemplo.github.io/portfolio/cv/ana-teste-cv-pt.pdf\n"
        "Página: https://exemplo.github.io/portfolio/recrutadores/"
    )


def test_cv_is_the_ink_action_without_booking(rec_content: Path, tmp_path: Path) -> None:
    page = rec_page(rec_content, tmp_path, cvs=CVS)
    assert 'class="button button--md rec-card__cv"' in page


@pytest.mark.parametrize(
    ("old", "new", "text"),
    [
        ("notice_days: 30", "notice_days: 1", "1 dia depois da proposta."),
        ("notice_days: 30", "notice_days: 0", "Imediatamente."),
        ("open_to_work: true", "open_to_work: false", "Não estou buscando vaga agora."),
        ("reply_days: 2", "reply_days: 1", "Respondo em até 1 dia útil."),
    ],
)
def test_counts_and_availability(
    rec_content: Path, tmp_path: Path, old: str, new: str, text: str
) -> None:
    edit(rec_content, "profile.yaml", old, new)
    assert text in rec_page(rec_content, tmp_path)


def test_english_and_links(rec_content: Path, tmp_path: Path) -> None:
    edit(
        rec_content,
        "site.yaml",
        "published: [home, recruiters]",
        "published: [home, path, recruiters]",
    )
    page = rec_page(rec_content, tmp_path, "en")
    assert "Ana Teste in 30 seconds." in page
    assert "<p>Portuguese (native).</p>" in page
    assert '<span class="sr-only">Back to </span>Home' in page
    assert re.search(r'class="rec-more" href="/portfolio/en/path/">Full path', page)


def test_day_month_year() -> None:
    assert day_month_year(date(2026, 12, 10), ["jan."] * 11 + ["dez."]) == "10 dez. 2026"
