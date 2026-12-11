"""Página de amostras /_kit/: só no make dev, nunca no site publicado."""

import re
from dataclasses import dataclass
from pathlib import Path

from builder.routes import Route

ROUTE = Route("_kit", "pt", "_kit/", "_kit")
TOKEN = re.compile(r"^\s*--([\w-]+):\s*([^;]+);", re.M)
GROUPS = {
    "colors": "background: var(--{name});",
    "sizes": "font-size: var(--{name});",
    "radii": "border-radius: var(--{name});",
    "spaces": "width: var(--{name});",
    "shadows": "box-shadow: var(--{name});",
}
TYPES = (
    "display",
    "headline",
    "page-title",
    "name",
    "numeral",
    "title-lg",
    "title",
    "lede",
    "lede-page",
    "prose",
    "list-title",
    "caption",
    "label",
    "info-label",
    "code",
    "data",
)


@dataclass(frozen=True)
class Token:
    name: str
    value: str


def _group(name: str, value: str) -> str | None:
    prefixes = {"fs-": "sizes", "r-": "radii", "space-": "spaces", "shadow-": "shadows"}
    for prefix, group in prefixes.items():
        if name.startswith(prefix):
            return group
    if value.startswith(("#", "rgb")):
        return "colors"
    if name.startswith(("dur-", "ease-")):
        return "motion"
    return None


def read_tokens(tokens_css: Path) -> dict[str, list[Token]]:
    root = tokens_css.read_text(encoding="utf-8").split("@media", 1)[0]
    groups: dict[str, list[Token]] = {}
    for name, value in TOKEN.findall(root):
        value = " ".join(value.split())
        if group := _group(name, value):
            groups.setdefault(group, []).append(Token(name, value))
    return groups


def kit_css(static: Path, tokens: dict[str, list[Token]]) -> str:
    rules = [
        f".kit--{token.name} {{ {GROUPS[group].format(name=token.name)} }}"
        for group in GROUPS
        for token in tokens.get(group, [])
    ]
    return (static / "dev" / "kit.css").read_text(encoding="utf-8") + "\n" + "\n".join(rules) + "\n"


def prototype_pages(folder: Path | None) -> list[str]:
    if not folder or not folder.is_dir():
        return []
    pages = sorted(p.name for p in folder.glob("*.html") if p.name != "index.html")
    return sorted(pages, key=lambda name: not name.startswith("home-mobile"))
