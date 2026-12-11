"""Renderização com Jinja2: escape automático e erro em variável ou texto inexistente."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from builder.assets import Assets
from builder.derive import Stats
from builder.i18n import Strings
from builder.load import Site
from builder.models import LANGS, Lang, Section
from builder.routes import Route, alternates, section_path

HTML_LANG: dict[Lang, str] = {"pt": "pt-BR", "en": "en"}


@dataclass(frozen=True)
class NavItem:
    section: Section
    label: str
    href: str
    current: bool


class Renderer:
    def __init__(
        self,
        templates: Path,
        site: Site,
        stats: Stats,
        strings: Strings,
        routes: list[Route],
        assets: Assets,
    ) -> None:
        self.site, self.stats, self.strings, self.routes = site, stats, strings, routes
        self.assets = assets
        self.env = Environment(
            loader=FileSystemLoader(templates),
            autoescape=True,
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self.env.globals.update(
            url=self.url,
            asset=assets.url,
            image=lambda name: assets.image(assets.static / name),
        )

    def url(self, path: str) -> str:
        if path.startswith("/") or "://" in path:
            raise ValueError(f"url() recebe caminho relativo ao site, não {path!r}")
        return self.site.config.base_path + path

    def absolute(self, path: str) -> str:
        return self.site.config.url + path.removeprefix("/")

    def link(self, section: Section, lang: Lang) -> str | None:
        published = self.site.config.is_published(section)
        return self.url(section_path(section, lang)) if published else None

    def nav(self, kind: str, route: Route) -> list[NavItem]:
        sections = self.site.config.menu if kind == "menu" else self.site.config.tabbar
        texts = self.strings[route.lang]
        return [
            NavItem(section, texts[f"nav.{section}"], href, route.key == section)
            for section in sections
            if (href := self.link(section, route.lang))
        ]

    def context(self, route: Route) -> dict[str, Any]:
        texts = self.strings[route.lang]

        def t(key: str) -> str:
            if key not in texts:
                raise KeyError(f"i18n: a chave {key} não existe")
            return texts[key]

        pairs = alternates(route, [*self.routes, route])
        return {
            "site": self.site,
            "stats": self.stats,
            "route": route,
            "lang": route.lang,
            "html_lang": HTML_LANG[route.lang],
            "html_langs": HTML_LANG,
            "language_names": {lang: self.strings[lang]["language.name"] for lang in LANGS},
            "t": t,
            "home": self.url(section_path("home", route.lang)),
            "nav": lambda kind: self.nav(kind, route),
            "canonical": self.absolute(route.path),
            "alternates": {lang: self.url(r.path) for lang, r in pairs.items()},
            "hreflang": {HTML_LANG[lang]: self.absolute(r.path) for lang, r in pairs.items()},
            "x_default": self.absolute(pairs["pt"].path),
        }

    def page(self, route: Route, extra: dict[str, Any] | None = None) -> str:
        template = self.env.get_template(f"pages/{route.page}.html")
        return template.render(self.context(route) | (extra or {}))
