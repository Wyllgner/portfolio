from datetime import date
from pathlib import Path

from conftest import edit

from builder.build import I18N
from builder.derive import derive
from builder.feeds import routes_json
from builder.i18n import load_i18n
from builder.load import load_site


def known(content: Path) -> dict:
    site = load_site(content)
    return routes_json(site, derive(site, date(2026, 12, 10)), load_i18n(I18N), "/portfolio/")


def test_only_published_pages(content: Path) -> None:
    pages = known(content)
    assert [item["page"] for item in pages["pt"]] == ["home"]
    home = pages["en"][0]
    assert home["title"] == "Home"
    assert home["url"] == "/portfolio/en/"
    assert "Ana Teste" in home["words"] and "Início" in home["words"]


def test_path_brings_its_entries(content: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, path]")
    pages = known(content)
    path = next(item for item in pages["pt"] if item.get("page") == "path")
    assert path["url"] == "/portfolio/trajetoria/"
    assert "curriculo" in path["words"] and "en/path/" in path["words"]
    inside = [item for item in pages["en"] if item.get("in") == "path"]
    assert [item["title"] for item in inside] == ["Universidade", "Empresa", "Universidade"]
    assert inside[0]["url"].startswith("/portfolio/en/path/#")
    assert inside[0]["words"] == "Pesquisadora Researcher Universidade"
    assert inside[2]["words"] == "Bacharelado BSc Universidade"
