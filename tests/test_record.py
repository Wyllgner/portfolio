from pathlib import Path

from builder.load import load_site
from builder.record import is_owner, record


def test_owner_is_found_however_the_bib_writes_the_name() -> None:
    owner = "Wyllgner Amorim"
    assert is_owner("Wyllgner França de Amorim", owner)
    assert is_owner("W. F. Amorim", owner)
    assert is_owner("W. Amorim", owner)
    assert not is_owner("Jáder Gonçalves", owner)
    assert not is_owner("A. Amorim", owner)


def test_papers_by_year_and_awards_by_group(content: Path) -> None:
    awards = content / "awards.yaml"
    awards.write_text(
        awards.read_text()
        + "- { title: Ouro, event: Evento 2025, year: 2025, kind: competition }\n"
        + "- { title: Bolsa, event: CNPq, year: 2023 }\n"
    )
    site = load_site(content)
    r = record(site.publications, site.awards, site.profile.name)
    assert [(year, [p.key for p in pubs]) for year, pubs in r.years] == [
        (2026, ["teste2026"]),
        (2025, ["teste2025"]),
    ]
    groups = [(group, [e.anchor for e in entries]) for group, entries in r.awards]
    assert groups == [
        ("paper", ["a-evento-2025"]),
        ("competition", ["a-evento-2025-2"]),
        ("distinction", ["a-cnpq"]),
    ]
    assert [e.award.title.pt for e in r.won["teste2025"]] == ["Menção honrosa"]
    assert "teste2026" not in r.won
    assert [(a.name, a.owner) for a in r.authors["teste2025"]] == [
        ("Ana Teste", True),
        ("Bia Outra", False),
    ]
    assert r.highlights == ()


def test_highlights_come_from_publications_yaml(content: Path) -> None:
    (content / "publications.yaml").write_text("teste2025: { highlight: true }\n")
    site = load_site(content)
    assert [p.key for p in record(site.publications, site.awards, "Ana Teste").highlights] == [
        "teste2025"
    ]
