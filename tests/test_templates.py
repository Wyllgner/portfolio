import re

from builder.build import TEMPLATES

SAFE_ALLOWED: set[str] = set()
TEMPLATE_FILES = sorted(TEMPLATES.rglob("*.*"))


def test_safe_only_where_allowed() -> None:
    """O escape automático só pode ser desligado no HTML que o build gera a partir do Markdown."""
    found = {
        template.relative_to(TEMPLATES).as_posix()
        for template in TEMPLATE_FILES
        if re.search(
            r"\|\s*safe\b|Markup\(|autoescape\s+false", template.read_text(encoding="utf-8")
        )
    }
    assert found <= SAFE_ALLOWED


def test_colors_come_from_tokens() -> None:
    hex_colors = {
        template.name: re.findall(
            r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b", template.read_text(encoding="utf-8")
        )
        for template in TEMPLATE_FILES
    }
    assert not {name: found for name, found in hex_colors.items() if found}
