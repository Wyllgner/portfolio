from pathlib import Path

from builder.build import STATIC, build
from builder.kit import kit_css, prototype_pages, read_tokens
from builder.serve import local_path


def test_kit_exists_only_in_dev(tmp_path: Path) -> None:
    build(tmp_path / "site")
    assert not (tmp_path / "site" / "_kit").exists()
    assert not list((tmp_path / "site").rglob("kit*.css"))
    build(tmp_path / "dev", dev=True)
    html = (tmp_path / "dev" / "_kit" / "index.html").read_text(encoding="utf-8")
    assert '<meta name="robots" content="noindex">' in html
    assert 'class="kit__swatch kit--ink"' in html


def test_tokens_are_grouped_for_the_kit() -> None:
    tokens = read_tokens(STATIC / "css" / "tokens.css")
    names = {group: [t.name for t in items] for group, items in tokens.items()}
    assert "ink" in names["colors"]
    assert "glass-bar-filter" not in names["colors"]
    assert "r-card" in names["radii"]
    assert "space-section" in names["spaces"]
    assert "dur-press" in names["motion"]
    assert ".kit--pub { background: var(--pub); }" in kit_css(STATIC, tokens)


def test_prototype_list_starts_with_home_mobile(tmp_path: Path) -> None:
    for page in ("index.html", "blog-desktop.html", "home-mobile.html", "home-desktop.html"):
        (tmp_path / page).write_text("x")
    assert prototype_pages(tmp_path) == [
        "home-mobile.html",
        "blog-desktop.html",
        "home-desktop.html",
    ]
    assert prototype_pages(None) == []


def test_local_path_stays_inside_its_folder(tmp_path: Path) -> None:
    out, protos = tmp_path / "dist", tmp_path / "design"
    assert local_path("/portfolio/en/", "/portfolio/", out, protos) == out / "en"
    assert local_path("/portfolio/_prototipos/home.html?x=1", "/portfolio/", out, protos) == (
        protos / "home.html"
    )
    assert local_path("/portfolio/_prototipos/../../PLANO.md", "/portfolio/", out, protos) == (
        protos / "PLANO.md"
    )
    assert local_path("/portfolio/%2e%2e/%2e%2e/etc/passwd", "/portfolio/", out, None) == (
        out / "etc" / "passwd"
    )
    assert local_path("/portfolio/_prototipos/a.html", "/portfolio/", out, None) == (
        out / "_prototipos" / "a.html"
    )
