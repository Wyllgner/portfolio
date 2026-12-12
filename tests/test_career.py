from datetime import date
from pathlib import Path

import pytest
from conftest import edit

from builder.career import career_map, map_css, slug
from builder.load import load_site
from builder.models import CareerPath

TODAY = date(2026, 12, 10)


def path(experience: list[dict], education: list[dict] | None = None) -> CareerPath:
    degree = {"degree": "BSc", "lane": "research", "institution": "U", "short": "U"}
    return CareerPath.model_validate(
        {
            "experience": [
                {"role": "R", "org": "O", "highlights": ["h"], "lane": "industry"} | e
                for e in experience
            ],
            "education": education or [degree | {"start": 2025, "end": 2025}],
        }
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("N.A.V.E. Tech · Samsung", "nave-tech-samsung"),
        ("UFPR · IA Aplicada", "ufpr-ia-aplicada"),
        ("ICMC/USP", "icmc-usp"),
        ("UNIR · Computação", "unir-computacao"),
    ],
)
def test_slug(text: str, expected: str) -> None:
    assert slug(text) == expected


def test_axis_runs_from_january_of_the_first_year_to_today() -> None:
    career = career_map(path([{"short": "A", "start": "2022-01", "end": "2022-12"}]), TODAY)
    assert career.months == 60
    [[segment]] = career.lanes["industry"]
    assert (segment.left, segment.width) == (0, 20)
    assert [(t.year, t.left) for t in career.ticks] == [
        (2022, 0),
        (2023, 20),
        (2024, 40),
        (2025, 60),
        (2026, 80),
        (None, 100),
    ]


def test_ongoing_and_future_ends_stop_today() -> None:
    career = career_map(
        path([{"short": "A", "start": "2026-01"}, {"short": "B", "start": "2025-07", "end": 2026}]),
        date(2026, 6, 1),
    )
    assert career.months == 18
    ends = {s.anchor: round(s.left + s.width, 3) for row in career.lanes["industry"] for s in row}
    assert ends == {"a": 100, "b": 100}


def test_overlapping_periods_take_the_first_free_row() -> None:
    career = career_map(
        path(
            [
                {"short": "Longo", "start": "2022-09", "end": "2025-12"},
                {"short": "Meio", "start": "2023-07", "end": "2025-12"},
                {"short": "Curto", "start": "2024-07", "end": "2025-08"},
                {"short": "Depois", "start": "2026-01"},
            ]
        ),
        TODAY,
    )
    rows = [[s.anchor for s in row] for row in career.lanes["industry"]]
    assert rows == [["longo", "depois"], ["meio"], ["curto"]]


def test_far_last_year_tick_and_long_careers() -> None:
    career = career_map(path([{"short": "A", "start": 2014}]), date(2026, 1, 15))
    years = [t.year for t in career.ticks]
    assert years == [2014, 2016, 2018, 2020, 2022, 2024, None]


def test_repeated_short_labels_get_distinct_anchors(content: Path) -> None:
    career = career_map(load_site(content).path, TODAY)
    assert [a for a, _ in career.experience] == ["universidade", "empresa"]
    assert [a for a, _ in career.education] == ["universidade-2"]


def test_map_css_places_every_period_and_tick(content: Path) -> None:
    edit(content, "path.yaml", "short: Empresa", "short: Empresa X")
    css = map_css(career_map(load_site(content).path, TODAY))
    assert css.startswith("@layer pages{\n.career-map{--map-months:84}")
    assert '.career-map__seg[href$="#empresa-x"]{left:28.571%;width:14.286%}' in css
    assert ".career-map__ticks>:nth-child(8){left:100%}" in css
