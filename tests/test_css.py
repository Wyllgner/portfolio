"""Regras da seção 3.7 do plano que dá para checar lendo o CSS."""

import re
from pathlib import Path

import pytest

from builder.build import STATIC

TOKENS = STATIC / "css" / "tokens.css"
SHEETS = sorted([*(STATIC / "css").rglob("*.css"), *(STATIC / "dev").rglob("*.css")])
OTHERS = [p for p in SHEETS if p != TOKENS]
DEFINED = set(re.findall(r"--([\w-]+)\s*:", TOKENS.read_text(encoding="utf-8")))


def name(path: Path) -> str:
    return path.relative_to(STATIC).as_posix()


def without_comments(path: Path) -> str:
    return re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)


@pytest.mark.parametrize("sheet", OTHERS, ids=name)
def test_colors_only_in_tokens(sheet: Path) -> None:
    css = without_comments(sheet)
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b", css)
    assert not re.findall(r"\b(?:rgba?|hsla?|oklch|lab)\(", css)


@pytest.mark.parametrize("sheet", OTHERS, ids=name)
def test_text_sizes_are_not_in_px(sheet: Path) -> None:
    sizes = re.findall(r"font-size:\s*([^;]+);", without_comments(sheet))
    assert [s for s in sizes if "px" in s] == []


@pytest.mark.parametrize("sheet", SHEETS, ids=name)
def test_every_variable_is_defined(sheet: Path) -> None:
    css = without_comments(sheet)
    local = set(re.findall(r"--([\w-]+)\s*:", css))
    used = set(re.findall(r"var\(--([\w-]+)", css))
    assert used - DEFINED - local == set()


def test_reduced_transparency_turns_glass_solid() -> None:
    css = TOKENS.read_text(encoding="utf-8")
    block = css[css.index("prefers-reduced-transparency") :]
    block = block[: block.index("}\n}") + 3]
    glass = {v for v in DEFINED if v.startswith("glass-")}
    assert glass <= set(re.findall(r"--([\w-]+)\s*:", block))
