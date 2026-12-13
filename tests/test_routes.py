from pathlib import Path

from conftest import edit, write

from builder.load import load_site
from builder.routes import SECTION_PATHS, alternates, not_found_route, site_routes

POST = "---\ntitle: T\nsummary: S\ndate: 2026-03-14\nkind: note\n{extra}---\n"
PROJECT = (
    "---\ntitle: T\nsummary: S\ndate: 2026-01-01\narea: A\nlane: research\n{extra}---\nTexto.\n"
)


def paths(content: Path) -> dict[str, str]:
    return {f"{r.key}:{r.lang}": r.path for r in site_routes(load_site(content))}


def test_routes_follow_the_plan() -> None:
    assert SECTION_PATHS["path"] == {"pt": "trajetoria/", "en": "en/path/"}
    assert SECTION_PATHS["recruiters"] == {"pt": "recrutadores/", "en": "en/recruiters/"}
    assert SECTION_PATHS["publications"] == {"pt": "publicacoes/", "en": "en/publications/"}


def test_only_published_sections_get_pages(content: Path) -> None:
    write(content, "projects/demanda/pt.md", PROJECT.format(extra=""))
    assert paths(content) == {"home:pt": "", "home:en": "en/"}


def test_project_and_post_routes_use_each_language_slug(content: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, projects, blog]")
    write(content, "projects/demanda/pt.md", PROJECT.format(extra=""))
    write(content, "projects/demanda/en.md", PROJECT.format(extra="slug: demand\n"))
    write(content, "posts/2026-03-14-nota/pt.md", POST.format(extra=""))
    found = paths(content)
    assert found["project:demanda:pt"] == "projetos/demanda/"
    assert found["project:demanda:en"] == "en/projects/demand/"
    assert found["post:2026-03-14-nota:pt"] == "blog/nota/"
    assert "post:2026-03-14-nota:en" not in found


def test_project_without_text_stays_in_the_index(content: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, projects]")
    write(content, "projects/demanda/pt.md", PROJECT.format(extra=""))
    write(content, "projects/curto/pt.md", PROJECT.format(extra="").removesuffix("Texto.\n"))
    found = paths(content)
    assert found["project:demanda:pt"] == "projetos/demanda/"
    assert "project:curto:pt" not in found


def test_untranslated_post_switches_to_blog_index(content: Path) -> None:
    edit(content, "site.yaml", "published: [home]", "published: [home, blog]")
    write(content, "posts/2026-03-14-nota/pt.md", POST.format(extra=""))
    routes = site_routes(load_site(content))
    post = next(r for r in routes if r.page == "post")
    pair = alternates(post, routes)
    assert pair["pt"].path == "blog/nota/"
    assert pair["en"].path == "en/blog/"


def test_not_found_switches_to_the_other_home(content: Path) -> None:
    routes = site_routes(load_site(content))
    english = not_found_route("en")
    pair = alternates(english, [*routes, english])
    assert pair["en"] is english
    assert pair["pt"].path == ""
