from datetime import date
from pathlib import Path

import pytest
from conftest import edit, write

from builder.derive import derive, months_covered, tool_years
from builder.load import ContentError, load_site
from builder.models import Tool, YearMonth

TODAY = date(2026, 12, 10)


def ym(text: str) -> YearMonth:
    year, _, month = text.partition("-")
    return YearMonth(int(year), int(month) if month else None)


@pytest.mark.parametrize(
    ("periods", "months"),
    [
        ([("2023-07", "2025-12"), ("2024-07", "2025-08")], 30),
        ([("2020-01", "2020-06"), ("2020-07", "2020-12")], 12),
        ([("2020", "2020"), ("2022-01", "2022-06")], 18),
        ([("2026-06", None)], 7),
        ([], 0),
    ],
)
def test_months_covered(periods: list[tuple[str, str | None]], months: int) -> None:
    spans = [(ym(start), ym(end) if end else None) for start, end in periods]
    assert months_covered(spans, TODAY) == months


def test_tool_years() -> None:
    assert (
        tool_years(Tool.model_validate({"name": "Python", "level": "basic", "since": 2022}), TODAY)
        == 4
    )


def test_derived_numbers(content: Path) -> None:
    write(content, "publications.yaml", "teste2025: { kind: workshop }\n")
    project = "---\ntitle: P\nsummary: S\ndate: 2026-01-01\narea: A\nlane: research\n"
    project += "code: https://github.com/x/y\n---\n"
    write(content, "projects/p/pt.md", project)
    stats = derive(load_site(content), TODAY)
    assert stats.experience_years == 4
    assert stats.lane_years == {"research": 3, "industry": 1}
    assert stats.since == 2020
    assert (stats.awards, stats.awards_since) == (1, 2025)
    assert (stats.peer_reviewed, stats.accepted) == (1, 1)
    assert stats.peer_reviewed_by_kind == {"workshop": 1}
    assert stats.publications_by_year == {2025: 1, 2026: 1}
    assert stats.open_source_projects == 1


def test_future_dates_are_rejected(content: Path) -> None:
    edit(content, "tools.yaml", "since: 2020", "since: 2030")
    with pytest.raises(ContentError, match="since 2030 está no futuro"):
        derive(load_site(content), TODAY)
