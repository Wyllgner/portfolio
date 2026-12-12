"""Mapa da carreira na Trajetória: os períodos de cada faixa sobre um eixo de tempo comum."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

from builder.models import CareerPath, Education, Experience, Lane, YearMonth

Item = Experience | Education
LANES: tuple[Lane, ...] = ("research", "industry")


@dataclass(frozen=True)
class Segment:
    anchor: str
    item: Item
    left: float
    width: float


@dataclass(frozen=True)
class Tick:
    year: int | None  # None é "hoje", na ponta direita
    left: float


@dataclass(frozen=True)
class CareerMap:
    experience: list[tuple[str, Experience]]
    education: list[tuple[str, Education]]
    lanes: dict[Lane, list[list[Segment]]]
    ticks: list[Tick]
    months: int


def slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower().replace(".", "")).strip("-")


def _anchors(items: list[Item]) -> list[str]:
    """Um id por item, tirado do rótulo curto e igual nos dois idiomas; repetido ganha -2, -3."""
    taken: set[str] = set()
    anchors = []
    for item in items:
        base = slug(item.short.pt) or "item"
        anchor, n = base, 1
        while anchor in taken:
            n += 1
            anchor = f"{base}-{n}"
        taken.add(anchor)
        anchors.append(anchor)
    return anchors


def _last_month(item: Item, now: int) -> int:
    return min(now, item.end.last_month) if item.end else now


def career_map(path: CareerPath, today: date) -> CareerMap:
    """O eixo vai de janeiro do primeiro ano até o mês de hoje.

    Na mesma faixa, períodos que se cruzam vão para sub-linhas; cada um ocupa a primeira livre.
    """
    items: list[Item] = [*path.experience, *path.education]
    anchors = _anchors(items)
    first_year = min(item.start.year for item in items)
    first = YearMonth(first_year).first_month
    now = YearMonth.of(today).first_month
    total = now - first + 1

    def pct(month: int) -> float:
        return round(100 * (month - first) / total, 3)

    lanes: dict[Lane, list[list[Segment]]] = {}
    for lane in LANES:
        spans = sorted(
            (
                (item.start.first_month, _last_month(item, now), anchor, item)
                for anchor, item in zip(anchors, items, strict=True)
                if item.lane == lane
            ),
            key=lambda span: (span[0], -span[1]),
        )
        rows: list[list[Segment]] = []
        ends: list[int] = []
        for start, end, anchor, item in spans:
            segment = Segment(anchor, item, pct(start), round(pct(end + 1) - pct(start), 3))
            row = next((i for i, last in enumerate(ends) if last < start), len(rows))
            if row == len(rows):
                rows.append([])
                ends.append(end)
            rows[row].append(segment)
            ends[row] = end
        lanes[lane] = rows

    step = 1 if today.year - first_year <= 8 else 2
    ticks = [
        Tick(year, left)
        for year in range(first_year, today.year + 1, step)
        if (left := pct(YearMonth(year).first_month)) <= 92
    ]
    count = len(path.experience)
    return CareerMap(
        experience=list(zip(anchors[:count], path.experience, strict=True)),
        education=list(zip(anchors[count:], path.education, strict=True)),
        lanes=lanes,
        ticks=[*ticks, Tick(None, 100)],
        months=total,
    )


def _pct(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".") + "%"


def map_css(career: CareerMap) -> str:
    """Posição de cada período e de cada marca do eixo. Vem do build porque a CSP proíbe style=."""
    rules = [f".career-map{{--map-months:{career.months}}}"]
    rules += [
        f'.career-map__seg[href$="#{s.anchor}"]{{left:{_pct(s.left)};width:{_pct(s.width)}}}'
        for rows in career.lanes.values()
        for row in rows
        for s in row
    ]
    rules += [
        f".career-map__ticks>:nth-child({n}){{left:{_pct(tick.left)}}}"
        for n, tick in enumerate(career.ticks, 1)
    ]
    return "@layer pages{\n" + "\n".join(rules) + "\n}\n"
