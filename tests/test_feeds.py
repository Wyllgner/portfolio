from datetime import date
from pathlib import Path
from xml.etree import ElementTree

from blog_posts import add_posts
from conftest import edit
from project_samples import add_projects

from builder.blog import posts
from builder.build import I18N
from builder.derive import derive
from builder.feeds import robots_txt, routes_json, rss_xml, sitemap_xml
from builder.i18n import load_i18n
from builder.load import load_site
from builder.routes import site_routes

NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9", "xhtml": "http://www.w3.org/1999/xhtml"}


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


def test_publications_bring_their_papers(content: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, publications]")
    inside = [item for item in known(content)["en"] if item.get("in") == "publications"]
    assert [item["title"] for item in inside] == ["Aceito", "Um Artigo"]
    assert inside[1]["url"] == "/portfolio/en/publications/#teste2025"
    assert inside[1]["words"] == "Um Artigo Anais do Evento"


def test_sitemap_lists_each_page_with_its_languages(content: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, path]")
    routes = site_routes(load_site(content))
    xml = sitemap_xml(routes, "https://exemplo.github.io/portfolio/")
    root = ElementTree.fromstring(xml)
    urls = root.findall("sm:url", NS)
    assert [u.findtext("sm:loc", namespaces=NS) for u in urls] == [
        "https://exemplo.github.io/portfolio/",
        "https://exemplo.github.io/portfolio/en/",
        "https://exemplo.github.io/portfolio/trajetoria/",
        "https://exemplo.github.io/portfolio/en/path/",
    ]
    links = {link.get("hreflang"): link.get("href") for link in urls[3].findall("xhtml:link", NS)}
    assert links == {
        "pt-BR": "https://exemplo.github.io/portfolio/trajetoria/",
        "en": "https://exemplo.github.io/portfolio/en/path/",
        "x-default": "https://exemplo.github.io/portfolio/trajetoria/",
    }


def test_robots_points_to_the_sitemap() -> None:
    assert robots_txt("https://exemplo.com.br/") == (
        "User-agent: *\nAllow: /\n\nSitemap: https://exemplo.com.br/sitemap.xml\n"
    )


def test_posts_are_suggested_in_their_language(content: Path) -> None:
    add_posts(content)
    pages = known(content)
    titles = [item["title"] for item in pages["pt"] if item.get("in") == "blog"]
    assert titles == [
        "Por que o intervalo de previsão mente",
        "Cinco linhas de conformal prediction",
        "Do artigo ao código",
    ]
    english = [item for item in pages["en"] if item.get("in") == "blog"]
    assert [item["url"] for item in english] == ["/portfolio/en/blog/intervalos/"]
    assert "calibração" in pages["pt"][-3]["words"]


def test_rss_lists_each_post_with_its_date(content: Path) -> None:
    add_posts(content)
    site = load_site(content)
    feed = ElementTree.fromstring(rss_xml(site, posts(site, "pt"), load_i18n(I18N), "pt"))
    channel = feed.find("channel")
    assert channel is not None
    assert channel.findtext("title") == "Blog de Ana Teste"
    assert channel.findtext("language") == "pt-BR"
    assert channel.findtext("lastBuildDate") == "Sat, 14 Mar 2026 00:00:00 +0000"
    atom = channel.find("{http://www.w3.org/2005/Atom}link")
    assert (
        atom is not None and atom.get("href") == "https://exemplo.github.io/portfolio/blog/rss.xml"
    )
    items = channel.findall("item")
    assert [i.findtext("link") for i in items] == [
        "https://exemplo.github.io/portfolio/blog/intervalos/",
        "https://exemplo.github.io/portfolio/blog/cinco-linhas/",
        "https://exemplo.github.io/portfolio/blog/artigo-ao-codigo/",
    ]
    note = items[1]
    assert note.findtext("category") == "Nota"
    assert note.findtext("pubDate") == "Mon, 02 Feb 2026 00:00:00 +0000"
    assert note.findtext("description") == "O truque que quase ninguém explica, numa nota curta."


def test_projects_lead_to_their_case_or_their_row(content: Path) -> None:
    add_projects(content, "teste2025")
    inside = [item for item in known(content)["pt"] if item.get("in") == "projects"]
    assert [item["url"] for item in inside] == [
        "/portfolio/projetos/#classificacao",
        "/portfolio/projetos/carga/",
    ]
    assert "Energia" in inside[1]["words"]
