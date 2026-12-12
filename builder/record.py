"""A página de publicações: os artigos por ano, os prêmios por grupo e as âncoras entre eles."""

from dataclasses import dataclass

from builder.career import slug
from builder.models import Award, AwardGroup, Publication

GROUPS: tuple[AwardGroup, ...] = ("paper", "competition", "distinction")


@dataclass(frozen=True)
class Author:
    name: str
    owner: bool


@dataclass(frozen=True)
class AwardEntry:
    anchor: str
    award: Award


@dataclass(frozen=True)
class Record:
    highlights: tuple[Publication, ...]
    years: tuple[tuple[int, tuple[Publication, ...]], ...]
    awards: tuple[tuple[AwardGroup, tuple[AwardEntry, ...]], ...]
    won: dict[str, tuple[AwardEntry, ...]]
    authors: dict[str, tuple[Author, ...]]


def is_owner(author: str, owner: str) -> bool:
    """O dono aparece de vários jeitos no BibTeX: mesmo sobrenome e mesma inicial bastam."""
    mine, theirs = owner.split(), author.replace(".", " ").split()
    return bool(theirs) and theirs[-1] == mine[-1] and theirs[0][0] == mine[0][0]


def _anchors(awards: list[Award]) -> list[str]:
    """Um id por prêmio, tirado do evento; repetido ganha -2, -3."""
    taken: set[str] = set()
    anchors = []
    for award in awards:
        base = "a-" + (slug(award.event.pt) or "premio")
        anchor, n = base, 1
        while anchor in taken:
            n += 1
            anchor = f"{base}-{n}"
        taken.add(anchor)
        anchors.append(anchor)
    return anchors


def record(publications: tuple[Publication, ...], awards: tuple[Award, ...], owner: str) -> Record:
    newest = sorted(publications, key=lambda p: p.year, reverse=True)
    years: dict[int, list[Publication]] = {}
    for pub in newest:
        years.setdefault(pub.year, []).append(pub)
    ordered = sorted(awards, key=lambda a: a.year, reverse=True)
    entries = [AwardEntry(a, w) for a, w in zip(_anchors(ordered), ordered, strict=True)]
    won: dict[str, tuple[AwardEntry, ...]] = {}
    for entry in entries:
        if entry.award.publication:
            won[entry.award.publication] = (*won.get(entry.award.publication, ()), entry)
    return Record(
        highlights=tuple(p for p in newest if p.highlight),
        years=tuple((year, tuple(pubs)) for year, pubs in years.items()),
        awards=tuple(
            (group, items)
            for group in GROUPS
            if (items := tuple(e for e in entries if e.award.group == group))
        ),
        won=won,
        authors={
            p.key: tuple(Author(name, is_owner(name, owner)) for name in p.authors)
            for p in publications
        },
    )
