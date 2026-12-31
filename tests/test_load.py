from pathlib import Path

import pytest
from conftest import edit, write

from builder.build import CONTENT
from builder.load import ContentError, load_site


def problems(root: Path) -> str:
    with pytest.raises(ContentError) as error:
        load_site(root)
    return "\n".join(error.value.problems)


def test_valid_content_loads(content: Path) -> None:
    site = load_site(content)
    assert site.profile.city.pt == site.profile.city.en == "Recife"
    assert [p.key for p in site.publications] == ["teste2026", "teste2025"]


def test_repository_content_is_valid() -> None:
    site = load_site(CONTENT)
    assert site.profile.name


def test_typo_is_reported_with_file_and_field(content: Path) -> None:
    edit(content, "profile.yaml", "reply_days:", "reply_dayz:")
    found = problems(content)
    assert "content/profile.yaml › reply_dayz: campo desconhecido" in found
    assert "content/profile.yaml › reply_days: campo obrigatório" in found


def test_all_files_are_reported_at_once(content: Path) -> None:
    edit(content, "tools.yaml", "level: advanced", "level: expert")
    edit(content, "path.yaml", "lane: industry", "lane: market")
    found = problems(content)
    assert "content/tools.yaml › tools › item 1 › level: use um destes valores" in found
    assert "content/path.yaml › experience › item 2 › lane: use um destes valores" in found


def test_empty_text_is_rejected(content: Path) -> None:
    edit(content, "profile.yaml", "lede: { pt: Uma frase., en: One sentence. }", 'lede: ""')
    assert "profile.yaml › lede: não pode ficar vazio" in problems(content)


def test_missing_translation_is_rejected(content: Path) -> None:
    edit(content, "profile.yaml", "en: One sentence.", 'en: ""')
    assert "profile.yaml › lede › en: não pode ficar vazio" in problems(content)


def test_html_is_rejected(content: Path) -> None:
    edit(content, "profile.yaml", "pt: Uma frase.", "pt: Uma <b>frase</b>.")
    assert "HTML não é permitido" in problems(content)


def test_link_must_be_https(content: Path) -> None:
    edit(content, "profile.yaml", "https://github.com/exemplo", "http://github.com/exemplo")
    assert "links › github: precisa ser um endereço completo começando com https://" in (
        problems(content)
    )


def test_duplicate_yaml_key_is_rejected(content: Path) -> None:
    edit(content, "profile.yaml", "notice_days: 30", "notice_days: 30\nnotice_days: 60")
    assert "chave repetida: notice_days" in problems(content)


def test_broken_yaml_points_to_line(content: Path) -> None:
    write(content, "tools.yaml", "tools:\n  - name: [Python\n")
    assert "content/tools.yaml: YAML inválido" in problems(content)


@pytest.mark.parametrize("value", ["03/2022", "2022-13", "março"])
def test_bad_year_month(content: Path, value: str) -> None:
    edit(content, "path.yaml", "start: 2023-07", f'start: "{value}"')
    assert "experience › item 1 › start:" in problems(content)


def test_end_before_start(content: Path) -> None:
    edit(content, "path.yaml", "end: 2022-12", "end: 2021-12")
    assert "experience › item 2: end vem antes de start" in problems(content)


def test_award_must_point_to_existing_publication(content: Path) -> None:
    edit(content, "awards.yaml", "publication: teste2025", "publication: nao2025")
    assert "awards.yaml › item 1 › publication: a chave nao2025 não existe" in problems(content)


def test_award_group_comes_from_the_paper_or_the_kind(content: Path) -> None:
    extra = (
        "- { title: Ouro, event: Maratona 2024, year: 2024, kind: competition }\n"
        "- { title: Bolsa, event: CNPq 2023, year: 2023 }\n"
    )
    awards = content / "awards.yaml"
    awards.write_text(awards.read_text() + extra)
    assert [a.group for a in load_site(content).awards] == ["paper", "competition", "distinction"]
    edit(content, "awards.yaml", "kind: competition", "kind: medalha")
    assert "awards.yaml › item 2 › kind" in problems(content)


def test_publication_extras_must_use_existing_keys(content: Path) -> None:
    write(
        content, "publications.yaml", "teste2025: { kind: workshop }\nfantasma: { kind: journal }\n"
    )
    assert "publications.yaml › fantasma: a chave fantasma não existe" in problems(content)


def test_duplicate_bib_key_is_rejected(content: Path) -> None:
    bib = content / "publications.bib"
    bib.write_text(bib.read_text() + "\n@article{teste2025, title={X}, year={2025}}\n")
    assert "publications.bib: BibTeX inválido" in problems(content)


def test_bib_entry_without_year(content: Path) -> None:
    edit(content, "publications.bib", "  year = {2026},\n", "")
    assert "publications.bib › teste2026: faltam year" in problems(content)


def test_bib_url_must_be_https(content: Path) -> None:
    edit(
        content,
        "publications.bib",
        "  year = {2026},\n",
        "  year = {2026},\n  url = {javascript:x},\n",
    )
    assert "publications.bib › teste2026 › url: precisa ser um endereço completo" in (
        problems(content)
    )


@pytest.mark.parametrize(
    ("pdf", "message"),
    [
        ("javascript://%0aalert(1)", "precisa ser um endereço completo começando com https://"),
        ("../../segredo.pdf", "use https://… ou um .pdf de static/"),
        ("/etc/artigo.pdf", "use https://… ou um .pdf de static/"),
        ("pdf/artigo.html", "use https://… ou um .pdf de static/"),
    ],
)
def test_publication_pdf_is_https_or_a_pdf_in_static(content: Path, pdf: str, message: str) -> None:
    write(content, "publications.yaml", f'teste2025: {{ pdf: "{pdf}" }}\n')
    assert f"publications.yaml › teste2025 › pdf: {message}" in problems(content)


@pytest.mark.parametrize("pdf", ["pdf/artigo.pdf", "https://exemplo.org/artigo.pdf"])
def test_publication_pdf_accepted(content: Path, pdf: str) -> None:
    write(content, "publications.yaml", f"teste2025: {{ pdf: {pdf} }}\n")
    (pub,) = (p for p in load_site(content).publications if p.key == "teste2025")
    assert pub.pdf == pdf


def test_publication_kind_and_review(content: Path) -> None:
    write(content, "publications.yaml", "teste2025: { kind: abstract }\n")
    site = load_site(content)
    abstract = next(p for p in site.publications if p.key == "teste2025")
    accepted = next(p for p in site.publications if p.key == "teste2026")
    assert (abstract.kind, abstract.peer_reviewed) == ("abstract", False)
    assert (accepted.kind, accepted.accepted) == ("conference", True)
    assert abstract.title == "Um Artigo"
    assert abstract.authors == ("Ana Teste", "Bia Outra")


POST = """\
---
title: Um post
summary: Resumo.
date: 2026-03-14
kind: essay
---
Texto.
"""


def test_post_in_one_language(content: Path) -> None:
    write(content, "posts/2026-03-14-um-post/pt.md", POST)
    (post,) = load_site(content).posts
    assert list(post.versions) == ["pt"]
    assert post.versions["pt"].slug == "um-post"
    assert post.versions["pt"].body == "Texto.\n"


def test_post_date_must_match_folder(content: Path) -> None:
    write(content, "posts/2026-03-15-um-post/pt.md", POST)
    assert "a data 2026-03-14 não bate com a pasta (2026-03-15)" in problems(content)


def test_activity_facts_go_only_with_the_activity(content: Path) -> None:
    source = "posts/2026-03-14-um-post/pt.md"
    write(content, source, POST.replace("kind: essay", "kind: activity"))
    assert "uma atividade precisa de event" in problems(content)
    write(content, source, POST.replace("kind: essay", "kind: note\nhours: 4"))
    assert "só kind: activity aceita hours" in problems(content)


def test_cover_needs_alt_text_and_file(content: Path) -> None:
    write(
        content, "posts/2026-03-14-um-post/pt.md", POST.replace("kind:", "cover: capa.jpg\nkind:")
    )
    assert "cover precisa de cover_alt" in problems(content)
    write(
        content,
        "posts/2026-03-14-um-post/pt.md",
        POST.replace("kind:", "cover: capa.jpg\ncover_alt: Um gráfico\nkind:"),
    )
    assert "a imagem capa.jpg não está na pasta" in problems(content)


@pytest.mark.parametrize("cover", ["../../profile.yaml", "/etc/capa.jpg", "https://x.org/c.jpg"])
def test_cover_stays_in_the_folder(content: Path, cover: str) -> None:
    text = POST.replace("kind:", f"cover: {cover}\ncover_alt: Um gráfico\nkind:")
    write(content, "posts/2026-03-14-um-post/pt.md", text)
    assert "› cover: use um arquivo da pasta do texto" in problems(content)


def test_slugs_must_be_unique_per_language(content: Path) -> None:
    project = "---\ntitle: P\nsummary: S\ndate: 2026-01-01\narea: A\nlane: research\n"
    project += "slug: igual\n---\n"
    write(content, "projects/a/pt.md", project)
    write(content, "projects/b/pt.md", project)
    assert "o slug igual (pt) se repete em a e b" in problems(content)


def test_project_needs_an_area(content: Path) -> None:
    write(
        content,
        "projects/p/pt.md",
        "---\ntitle: P\nsummary: S\ndate: 2026-01-01\nlane: research\n---\n",
    )
    assert "projects/p/pt.md › area: campo obrigatório" in problems(content)


def test_project_paper_must_exist(content: Path) -> None:
    project = "---\ntitle: P\nsummary: S\ndate: 2026-01-01\narea: A\nlane: research\n"
    project += "paper: nada\n---\n"
    write(content, "projects/p/en.md", project)
    assert "projects/p/en.md › paper: a chave nada não existe" in problems(content)


def test_folder_without_markdown(content: Path) -> None:
    write(content, "projects/vazio/notas.txt", "x")
    assert "projects/vazio: precisa de pt.md, en.md ou os dois" in problems(content)


def test_tabbar_only_takes_sections_with_icons(content: Path) -> None:
    edit(
        content, "site.yaml", "tabbar: [home, projects, publications, blog]", "tabbar: [home, path]"
    )
    assert "site.yaml › tabbar: sem ícone de aba: path" in problems(content)


def test_photo_is_an_image_in_img(content: Path) -> None:
    edit(content, "profile.yaml", "file: img/retrato.jpg", "file: ../retrato.jpg")
    assert "photo › file" in problems(content)
