"""URLs de cada página nos dois idiomas (seção 3.5 do plano), relativas ao base_path."""

from dataclasses import dataclass

from builder.load import Entry, Site
from builder.models import LANGS, Lang, Section

SECTION_PATHS: dict[Section, dict[Lang, str]] = {
    "home": {"pt": "", "en": "en/"},
    "projects": {"pt": "projetos/", "en": "en/projects/"},
    "publications": {"pt": "publicacoes/", "en": "en/publications/"},
    "blog": {"pt": "blog/", "en": "en/blog/"},
    "path": {"pt": "trajetoria/", "en": "en/path/"},
    "recruiters": {"pt": "recrutadores/", "en": "en/recruiters/"},
}


@dataclass(frozen=True)
class Route:
    page: str
    lang: Lang
    path: str
    key: str
    entry: Entry | None = None

    @property
    def output(self) -> str:
        return f"{self.path}index.html"


def not_found_route(lang: Lang) -> Route:
    """A 404 não tem endereço: o GitHub Pages serve o 404.html no lugar do que não existe."""
    return Route("404", lang, "404.html", "404")


def section_path(section: Section, lang: Lang) -> str:
    return SECTION_PATHS[section][lang]


def _entries(section: Section, page: str, entries: tuple[Entry, ...]) -> list[Route]:
    """Uma página por texto; projeto sem texto (só o frontmatter) fica só no índice."""
    return [
        Route(
            page, lang, f"{section_path(section, lang)}{doc.slug}/", f"{page}:{entry.folder}", entry
        )
        for entry in entries
        for lang, doc in entry.versions.items()
        if doc.body.strip() or section != "projects"
    ]


def site_routes(site: Site) -> list[Route]:
    routes = [
        Route(section, lang, section_path(section, lang), section)
        for section in SECTION_PATHS
        if site.config.is_published(section)
        for lang in LANGS
    ]
    if site.config.is_published("projects"):
        routes += _entries("projects", "project", site.projects)
    if site.config.is_published("blog"):
        routes += _entries("blog", "post", site.posts)
    return routes


def alternates(route: Route, routes: list[Route]) -> dict[Lang, Route]:
    """A mesma página nos outros idiomas. Post sem tradução cai no índice do blog e a 404, no
    início."""
    found = {r.lang: r for r in routes if r.key == route.key}
    fallback = {"post": "blog", "project": "projects", "404": "home"}.get(route.page)
    for lang in LANGS:
        if lang not in found and fallback:
            found[lang] = next(r for r in routes if r.key == fallback and r.lang == lang)
    return found
