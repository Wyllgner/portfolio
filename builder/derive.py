"""Números do site calculados a partir dos dados, nunca digitados."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from builder.career import CareerMap, career_map
from builder.load import ContentError, Site
from builder.models import Lane, PubKind, Tool, YearMonth
from builder.record import Record, record


@dataclass(frozen=True)
class Stats:
    year: int
    experience_years: int
    lane_years: dict[Lane, int]
    since: int
    awards: int
    awards_since: int | None
    peer_reviewed: int
    accepted: int
    peer_reviewed_by_kind: dict[PubKind, int]
    publications_by_year: dict[int, int]
    open_source_projects: int
    career: CareerMap
    record: Record


def months_covered(periods: Iterable[tuple[YearMonth, YearMonth | None]], today: date) -> int:
    """Meses cobertos por pelo menos um período; períodos sobrepostos contam uma vez."""
    now = YearMonth.of(today).first_month
    spans = sorted(
        (start.first_month, now if end is None else end.last_month) for start, end in periods
    )
    total, current_start, current_end = 0, None, None
    for start, end in spans:
        if current_end is None or start > current_end + 1:
            if current_end is not None:
                total += current_end - current_start + 1
            current_start, current_end = start, end
        else:
            current_end = max(current_end, end)
    if current_end is not None:
        total += current_end - current_start + 1
    return total


def tool_years(tool: Tool, today: date) -> int:
    return today.year - tool.since


def derive(site: Site, today: date) -> Stats:
    problems = [
        f"content/tools.yaml › {tool.name.pt}: since {tool.since} está no futuro"
        for tool in site.tools.tools
        if tool.since > today.year
    ] + [
        f"content/path.yaml › {item.short.pt}: start {item.start.year} está no futuro"
        for item in (*site.path.experience, *site.path.education)
        if item.start.first_month > YearMonth.of(today).first_month
    ]
    if problems:
        raise ContentError(problems)

    experience = site.path.experience
    published = [p for p in site.publications if not p.accepted]
    peer_reviewed = [p for p in published if p.peer_reviewed]
    award_years = [a.year for a in site.awards]
    return Stats(
        year=today.year,
        experience_years=months_covered(((e.start, e.end) for e in experience), today) // 12,
        lane_years={
            lane: months_covered(((e.start, e.end) for e in experience if e.lane == lane), today)
            // 12
            for lane in ("research", "industry")
        },
        since=min(i.start.year for i in (*experience, *site.path.education)),
        awards=len(site.awards),
        awards_since=min(award_years) if award_years else None,
        peer_reviewed=len(peer_reviewed),
        accepted=sum(p.accepted for p in site.publications),
        peer_reviewed_by_kind=dict(Counter(p.kind for p in peer_reviewed)),
        publications_by_year=dict(sorted(Counter(p.year for p in site.publications).items())),
        open_source_projects=sum(
            any(getattr(d.meta, "code", None) for d in project.versions.values())
            for project in site.projects
        ),
        career=career_map(site.path, today),
        record=record(site.publications, site.awards, site.profile.name),
    )
