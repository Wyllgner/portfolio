"""Renderização com Jinja2: escape automático e erro em variável ou texto inexistente."""

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup

from builder.assets import WEBP_QUALITY, Assets, Picture
from builder.blog import Citation, Post, citation, posts, reading_minutes
from builder.career import map_css, slug
from builder.cv import Cv
from builder.derive import Stats
from builder.i18n import Strings
from builder.load import ContentError, Document, Site
from builder.markdown import Labels, MarkdownError, Rendered, render
from builder.models import LANGS, Award, Lang, Publication, Section, YearMonth
from builder.og import Card, Cards, Frame
from builder.projects import Project, projects
from builder.routes import Route, alternates, not_found_route, section_path

HTML_LANG: dict[Lang, str] = {"pt": "pt-BR", "en": "en"}
OG_LOCALE: dict[Lang, str] = {"pt": "pt_BR", "en": "en_US"}
# O CSS próprio de cada página (static/css/pages/), quando o nome não é o da página
PAGE_CSS = {"404": "not-found"}
PARENT_SECTION: dict[str, Section] = {"project": "projects", "post": "blog", "recruiters": "home"}
# A coluna de texto dos posts e projetos tem até 45rem
PROSE_SIZES = "(width >= 800px) 45rem, calc(100vw - 4rem)"
# O título do cartão de compartilhamento das seções; posts e projetos usam o próprio título
CARD_TITLES = {
    "path": "nav.path",
    "projects": "nav.projects",
    "publications": "pubs.title",
    "blog": "nav.blog",
    "recruiters": "nav.recruiters",
}
TAB_ICONS: dict[Section, str] = {
    "home": "t-home",
    "projects": "t-work",
    "publications": "t-pubs",
    "blog": "t-blog",
}


def token_colors(static: Path) -> dict[str, str]:
    """As cores do tokens.css, para o que não lê CSS (o favicon)."""
    root = (static / "css" / "tokens.css").read_text(encoding="utf-8").split("@media", 1)[0]
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{3,8});", root))


def year_month(value: YearMonth, months: list[str]) -> str:
    if value.month is None:
        return str(value.year)
    return f"{months[value.month - 1]} {value.year}"


def day_month_year(value: date, months: list[str]) -> str:
    return f"{value.day} {months[value.month - 1]} {value.year}"


def initials(name: str) -> str:
    words = name.split()
    return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()


@dataclass(frozen=True)
class PostItem:
    post: Post
    url: str
    cover: Picture | None


@dataclass(frozen=True)
class PostPage:
    item: PostItem
    body: Rendered
    related: list[PostItem]
    cite: Citation


@dataclass(frozen=True)
class ProjectItem:
    project: Project
    url: str | None  # o estudo de caso, quando o projeto tem texto
    cover: Picture | None
    art: Picture | None  # a capa do índice
    paper_url: str | None  # o artigo na página de publicações, ou o DOI


@dataclass(frozen=True)
class ProjectPage:
    item: ProjectItem
    body: Rendered
    next: ProjectItem | None
    minutes: int


@dataclass(frozen=True)
class ShareImage:
    url: str
    alt: str


@dataclass(frozen=True)
class NavItem:
    section: Section
    label: str
    href: str
    current: str | None

    @property
    def icon(self) -> str:
        return TAB_ICONS[self.section]


class Renderer:
    def __init__(
        self,
        templates: Path,
        site: Site,
        stats: Stats,
        strings: Strings,
        routes: list[Route],
        assets: Assets,
        cvs: dict[Lang, Cv] | None = None,
        updated: date | None = None,
        cards_cache: Path | None = None,
    ) -> None:
        """updated: o último commit dos dados que entram no CV e no resumo dos recrutadores."""
        self.templates = templates
        self.site, self.stats, self.strings, self.routes = site, stats, strings, routes
        self.assets, self.cvs, self.updated = assets, cvs or {}, updated
        self._posts: dict[Lang, list[PostItem]] = {}
        self._projects: dict[Lang, list[ProjectItem]] = {}
        self._cards: dict[tuple[Card, Lang], str] = {}
        colors = token_colors(assets.static)
        self.cards = Cards(assets.static, colors, cards_cache)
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
        self.env.policies["json.dumps_kwargs"] = {"sort_keys": False, "ensure_ascii": False}
        favicon = self.env.get_template("favicon.svg").render(
            initials=initials(site.profile.name), color=colors
        )
        assets.add("favicon.svg", favicon.encode())
        assets.add("css/career-map.css", map_css(stats.career).encode())

    def url(self, path: str) -> str:
        if path.startswith("/") or "://" in path:
            raise ValueError(f"url() recebe caminho relativo ao site, não {path!r}")
        return self.site.config.base_path + path

    def absolute(self, path: str) -> str:
        return self.site.config.url + path.removeprefix("/")

    def share_card(self, route: Route) -> Card:
        texts = self.strings[route.lang]
        if route.page in CARD_TITLES:
            return Card("portrait", texts[CARD_TITLES[route.page]])
        if route.page == "post" and route.entry:
            post = next(i.post for i in self.posts(route.lang) if i.post.entry == route.entry)
            when = day_month_year(post.date, texts["date.months"].split())
            return Card("entry", post.meta.title, f"{texts[f'blog.kind.{post.kind}']} · {when}")
        if route.page == "project" and route.entry:
            items = self.projects(route.lang)
            meta = next(i.project.meta for i in items if i.project.entry == route.entry)
            return Card("entry", meta.title, f"{texts['project.tag']} · {meta.area}")
        return Card("portrait", self.site.profile.headline.get(route.lang))

    def share_image(self, route: Route) -> ShareImage:
        """O cartão de compartilhamento da página, desenhado no build, com endereço completo."""
        p, lang = self.site.profile, route.lang
        card = self.share_card(route)
        if (card, lang) not in self._cards:
            address = self.site.config.url.split("://", 1)[1].rstrip("/")
            role = f"{p.role.get(lang)} · {p.city.get(lang)}"
            frame = Frame(p.name, role, address, self.assets.static / p.photo.file)
            name = f"img/og/{lang}-{slug(card.title)[:60].strip('-') or 'card'}.jpg"
            url = self.assets.add(name, self.cards.draw(card, frame))
            self._cards[card, lang] = self.absolute(url.removeprefix(self.site.config.base_path))
        texts = self.strings[lang]
        if card.title == p.headline.get(lang) and card.kind == "portrait":
            alt = texts["seo.image_alt"].format(name=p.name, headline=card.title)
        else:
            alt = texts["seo.image_alt_page"].format(name=p.name, title=card.title)
        return ShareImage(self._cards[card, lang], alt)

    def person(self, lang: Lang) -> dict[str, Any]:
        """Quem escreve o site, em schema.org; o mesmo @id em todas as páginas."""
        p = self.site.profile
        photo = self.assets.image(self.assets.static / p.photo.file).fallback.url
        person: dict[str, Any] = {
            "@type": "Person",
            "@id": self.site.config.url + "#person",
            "name": p.name,
            "url": self.absolute(section_path("home", lang)),
            "jobTitle": p.role.get(lang),
            "description": p.lede.get(lang),
            "image": self.absolute(photo.removeprefix(self.site.config.base_path)),
            "homeLocation": {"@type": "Place", "name": p.city.get(lang)},
            "sameAs": [url for url in p.links.model_dump().values() if url],
        }
        jobs = [job for job in self.site.path.experience if job.end is None]
        if jobs:
            person["worksFor"] = [{"@type": "Organization", "name": j.org.get(lang)} for j in jobs]
        schools = [school for school in self.site.path.education if school.end is not None]
        if schools:
            person["alumniOf"] = [
                {"@type": "EducationalOrganization", "name": s.institution.get(lang)}
                for s in schools
            ]
        return person

    def structured(self, route: Route, share: ShareImage) -> dict[str, Any] | None:
        """O JSON-LD da página: o perfil no Início, o artigo em posts e projetos."""
        context = {"@context": "https://schema.org"}
        canonical = self.absolute(route.path)
        if route.page == "home":
            return context | {
                "@type": "ProfilePage",
                "url": canonical,
                "inLanguage": HTML_LANG[route.lang],
                "mainEntity": self.person(route.lang),
            }
        if route.page in ("post", "project") and route.entry:
            doc = route.entry.versions[route.lang]
            meta = doc.meta
            author = self.person(route.lang)
            article = context | {
                "@type": "BlogPosting" if route.page == "post" else "Article",
                "headline": meta.title,
                "description": meta.summary,
                "datePublished": meta.date.isoformat(),
                "inLanguage": HTML_LANG[route.lang],
                "url": canonical,
                "mainEntityOfPage": canonical,
                "image": share.url,
                "author": {key: author[key] for key in ("@type", "@id", "name", "url")},
            }
            if keywords := getattr(meta, "keywords", ()):
                article["keywords"] = ", ".join(keywords)
            return article
        return None

    def link(self, section: Section, lang: Lang) -> str | None:
        published = self.site.config.is_published(section)
        return self.url(section_path(section, lang)) if published else None

    def nav(self, kind: str, route: Route) -> list[NavItem]:
        sections = self.site.config.menu if kind == "menu" else self.site.config.tabbar
        texts = self.strings[route.lang]

        def current(section: Section) -> str | None:
            if route.key == section:
                return "page"
            return "true" if PARENT_SECTION.get(route.page) == section else None

        return [
            NavItem(section, texts[f"nav.{section}"], href, current(section))
            for section in sections
            if (href := self.link(section, route.lang))
        ]

    def context(self, route: Route) -> dict[str, Any]:
        texts = self.strings[route.lang]
        months = texts["date.months"].split()

        def t(key: str) -> str:
            if key not in texts:
                raise KeyError(f"i18n: a chave {key} não existe")
            return texts[key]

        def count(n: int, key: str) -> str:
            """Texto com número: a chave key_one quando é 1, key nos outros casos."""
            return (t(f"{key}_one") if n == 1 else t(key)).format(n=n)

        pairs = alternates(route, [*self.routes, route])
        share = self.share_image(route)
        structured = self.structured(route, share)
        return {
            "site": self.site,
            "stats": self.stats,
            "route": route,
            "lang": route.lang,
            "html_lang": HTML_LANG[route.lang],
            "html_langs": HTML_LANG,
            "language_names": {lang: self.strings[lang]["language.name"] for lang in LANGS},
            "t": t,
            "count": count,
            "home": self.url(section_path("home", route.lang)),
            "initials": initials(self.site.profile.name),
            "cv": self.url(self.cvs[route.lang].path) if route.lang in self.cvs else None,
            "cvs": self.cvs,
            "nav": lambda kind: self.nav(kind, route),
            "section_url": lambda section: self.link(section, route.lang),
            "ym": lambda value: year_month(value, months),
            "dmy": lambda value: day_month_year(value, months),
            "updated": self.updated,
            "absolute": self.absolute,
            "canonical": self.absolute(route.path),
            "alternates": {lang: self.url(r.path) for lang, r in pairs.items()},
            "hreflang": {HTML_LANG[lang]: self.absolute(r.path) for lang, r in pairs.items()},
            "x_default": self.absolute(pairs["pt"].path),
            "og_locales": OG_LOCALE,
            "feed": self.feed_url(route.lang) if self.site.config.is_published("blog") else None,
            "share": share,
            "og_type": "article" if route.page in ("post", "project") else "website",
            "structured": structured,
            "published": structured.get("datePublished") if structured else None,
            "page_css": self.assets.page_css(PAGE_CSS.get(route.page, route.page)),
            "paper_href": lambda pub: self.paper_url(pub, route.lang),
            "award_href": lambda award: self.award_url(award, route.lang),
        }

    def page(self, route: Route, extra: dict[str, Any] | None = None) -> str:
        template = self.env.get_template(f"pages/{route.page}.html")
        return template.render(self.context(route) | self.page_data(route) | (extra or {}))

    def page_data(self, route: Route) -> dict[str, Any]:
        if route.page == "home":
            published = self.site.config.is_published
            return {
                "work": self.projects(route.lang)[:3] if published("projects") else [],
                "latest": self.posts(route.lang)[:3] if published("blog") else [],
            }
        if route.page == "blog":
            return {"posts": self.posts(route.lang)}
        if route.page == "projects":
            return {"projects": self.projects(route.lang)}
        if route.page == "project" and route.entry:
            items = self.projects(route.lang)
            at = next(i for i, p in enumerate(items) if p.project.entry == route.entry)
            later = [p for p in items[at + 1 :] + items[:at] if p.url]
            doc = items[at].project.doc
            body = self.markdown(doc)
            page = ProjectPage(
                items[at], body, later[0] if later else None, reading_minutes(doc.body)
            )
            return {"page": page}
        if route.page == "post" and route.entry:
            items = self.posts(route.lang)
            item = next(i for i in items if i.post.entry == route.entry)
            name = self.site.profile.name
            blog = self.strings[route.lang]["blog.name"].format(name=name)
            months = self.strings[route.lang]["date.months"].split()
            cite = citation(item.post, name, blog, self.absolute(route.path), months)
            related = [i for i in items if i is not item][:3]
            return {"page": PostPage(item, self.markdown(item.post.doc), related, cite)}
        return {}

    def posts(self, lang: Lang) -> list[PostItem]:
        """Os posts do idioma, do mais novo ao mais antigo, com endereço e capa."""
        if lang not in self._posts:
            items = []
            for post in posts(self.site, lang):
                doc = post.doc
                cover = doc.meta.cover
                image = self.assets.image(doc.source.parent / cover) if cover else None
                href = self.url(f"{section_path('blog', lang)}{doc.slug}/")
                items.append(PostItem(post, href, image))
            self._posts[lang] = items
        return self._posts[lang]

    def projects(self, lang: Lang) -> list[ProjectItem]:
        """Os projetos do idioma, do mais novo ao mais antigo, com capa e artigo."""
        if lang not in self._projects:
            items = []
            for project in projects(self.site, lang):
                doc = project.doc
                cover = doc.meta.cover
                image = self.assets.image(doc.source.parent / cover) if cover else None
                scene = project.meta.scene
                if scene and not (self.templates / "scenes" / f"{scene}.html").is_file():
                    where = doc.source.relative_to(doc.source.parents[2]).as_posix()
                    raise ContentError([f"{where}: scene: falta templates/scenes/{scene}.html"])
                art = project.meta.art
                drawn = self.assets.image(doc.source.parent / art) if art else None
                href = self.url(f"{section_path('projects', lang)}{doc.slug}/")
                case = href if project.has_case else None
                paper = self.paper_url(project.paper, lang) if project.paper else None
                items.append(ProjectItem(project, case, image, drawn, paper))
            self._projects[lang] = items
        return self._projects[lang]

    def paper_url(self, pub: Publication, lang: Lang) -> str | None:
        page = self.link("publications", lang)
        if page:
            return f"{page}#{pub.key}"
        return f"https://doi.org/{pub.doi}" if pub.doi else pub.url

    def award_url(self, award: Award, lang: Lang) -> str | None:
        """O prêmio na lista da página de publicações, quando ela está no ar."""
        page = self.link("publications", lang)
        entries = (e for _, group in self.stats.record.awards for e in group if e.award is award)
        entry = next(entries, None)
        return f"{page}#{entry.anchor}" if page and entry else None

    def feed_url(self, lang: Lang) -> str:
        return self.url(f"{section_path('blog', lang)}rss.xml")

    def markdown(self, doc: Document, sizes: str = PROSE_SIZES) -> Rendered:
        """O corpo de um post ou projeto em HTML; um problema no texto vira erro de conteúdo."""
        texts = self.strings[doc.lang]
        labels = Labels(
            texts["md.figure"],
            texts["md.note"],
            texts["md.back"],
            texts["md.show_code"],
            texts["md.hide_code"],
            texts["md.page"],
            texts["md.open_pdf"],
        )
        macro = self.env.get_template("partials/picture.html").module.picture  # type: ignore[attr-defined]

        def picture(path: Path, alt: str, quality: int = WEBP_QUALITY) -> str:
            return str(macro(self.assets.image(path, quality), alt, sizes=sizes))

        try:
            return render(
                doc.body,
                folder=doc.source.parent,
                picture=picture,
                labels=labels,
                icons=self.assets.url("icons.svg"),
                site_url=self.site.config.url,
            )
        except MarkdownError as error:
            where = doc.source.relative_to(doc.source.parents[2]).as_posix()
            raise ContentError([f"{where}: {problem}" for problem in error.problems]) from None

    def not_found(self) -> str:
        """O 404.html: o português na página e o inglês num <template>, que o main.js põe no
        lugar quando o endereço pedido começa por en/."""
        english = self.page(not_found_route("en"))
        body = re.search(r"<body[^>]*>\n(.*)</body>", english, re.S)
        title = re.search(r"<title>(.*)</title>", english)
        assert body and title
        other = {
            "lang": HTML_LANG["en"],
            "prefix": self.url(section_path("home", "en")),
            "title": Markup(title[1]),
            "body": Markup(body[1]),
        }
        return self.page(not_found_route("pt"), {"other": other})
