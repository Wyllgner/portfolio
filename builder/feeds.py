"""Arquivos que o site gera além das páginas: sitemap.xml, robots.txt, o routes.json da 404 e
os feeds RSS do blog."""

from datetime import UTC, datetime
from email.utils import format_datetime
from xml.sax.saxutils import escape, quoteattr

from builder.blog import Post, posts
from builder.derive import Stats
from builder.i18n import Strings
from builder.load import Site
from builder.models import LANGS, Lang, Localized, Section
from builder.projects import projects
from builder.render import HTML_LANG
from builder.routes import Route, alternates, section_path

# Palavras que levam a cada página, nos dois idiomas, além do nome e do endereço dela.
PAGE_WORDS: dict[Section, str] = {
    "home": "inicio home index sobre about",
    "projects": "projetos projeto projects project trabalhos trabalho work codigo code github",
    "publications": (
        "publicacoes publicacao publications publication artigos artigo papers paper pubs "
        "premios premio awards award pesquisa research"
    ),
    "blog": (
        "blog posts post ensaios ensaio notas nota essays notes atividades atividade activities "
        "minicurso minicursos palestra palestras oficina oficinas talk talks"
    ),
    "path": (
        "trajetoria path cv curriculo curriculum resume career carreira experiencia experience "
        "formacao education habilidades skills ferramentas tools idiomas languages contato contact"
    ),
    "recruiters": (
        "recrutadores recrutador recruiters recruiter recrutamento recruiting vagas vaga jobs job "
        "contratar hire hiring resumo summary"
    ),
}


def routes_json(site: Site, stats: Stats, strings: Strings, url: str) -> dict[Lang, list[dict]]:
    """O que a 404 sabe do site, por idioma: as páginas e o que há dentro delas.

    Uma página tem "page"; o que fica dentro de uma página tem "in", a chave dela.
    url é o base_path, para os endereços saírem prontos.
    """
    published = [s for s in PAGE_WORDS if site.config.is_published(s)]
    result: dict[Lang, list[dict]] = {}
    for lang in LANGS:
        items: list[dict] = []
        for section in published:
            words = [PAGE_WORDS[section], *(strings[code][f"nav.{section}"] for code in LANGS)]
            words += [section_path(section, code) for code in LANGS]
            if section == "home":
                words.append(site.profile.name)
            title = strings[lang][f"nav.{section}"]
            href = url + section_path(section, lang)
            items.append({"page": section, "title": title, "url": href, "words": " ".join(words)})
        if site.config.is_published("path"):
            path = url + section_path("path", lang)
            for anchor, job in stats.career.experience:
                words = [*_both(job.role), *_both(job.org), *_both(job.short)]
                items.append(_inside("path", job.short.get(lang), path + "#" + anchor, words))
            for anchor, school in stats.career.education:
                words = [*_both(school.degree), *_both(school.institution), *_both(school.short)]
                items.append(_inside("path", school.short.get(lang), path + "#" + anchor, words))
        if site.config.is_published("projects"):
            index = url + section_path("projects", lang)
            for project in projects(site, lang):
                meta, slug = project.meta, project.doc.slug
                href = f"{index}{slug}/" if project.has_case else f"{index}#{slug}"
                words = [meta.title, meta.summary, meta.area]
                items.append(_inside("projects", meta.title, href, words))
        if site.config.is_published("publications"):
            page = url + section_path("publications", lang)
            for pub in site.publications:
                words = [pub.title, pub.venue, *(_both(pub.venue_short) if pub.venue_short else [])]
                items.append(_inside("publications", pub.title, page + "#" + pub.key, words))
        if site.config.is_published("blog"):
            blog = url + section_path("blog", lang)
            for post in posts(site, lang):
                meta = post.meta
                words = [meta.title, meta.summary, *meta.keywords]
                items.append(_inside("blog", meta.title, blog + post.doc.slug + "/", words))
        result[lang] = items
    return result


def _both(text: Localized) -> list[str]:
    return [text.get(lang) for lang in LANGS]


def _inside(section: Section, title: str, href: str, words: list[str]) -> dict:
    return {"in": section, "title": title, "url": href, "words": " ".join(dict.fromkeys(words))}


def sitemap_xml(routes: list[Route], site_url: str) -> str:
    """Cada página com as versões dela nos dois idiomas (hreflang), como no <head>."""
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    for route in routes:
        pairs = alternates(route, routes)
        lines.append(f"<url><loc>{escape(site_url + route.path)}</loc>")
        links = [(HTML_LANG[lang], r.path) for lang, r in pairs.items()]
        links.append(("x-default", pairs["pt"].path))
        lines += [
            f'<xhtml:link rel="alternate" hreflang="{code}" href={quoteattr(site_url + path)}/>'
            for code, path in links
        ]
        lines.append("</url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def rss_xml(site: Site, posts: list[Post], strings: Strings, lang: Lang) -> str:
    """O feed de um idioma: título, resumo e data de cada post, do mais novo ao mais antigo."""
    texts = strings[lang]
    base = site.config.url + section_path("blog", lang)
    title = texts["blog.name"].format(name=site.profile.name)
    about = f"{texts['blog.lede']} {texts['blog.lede_more']}"

    def when(post: Post) -> str:
        day = post.date
        return format_datetime(datetime(day.year, day.month, day.day, tzinfo=UTC))

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "<channel>",
        f"<title>{escape(title)}</title>",
        f"<link>{escape(base)}</link>",
        f"<description>{escape(about)}</description>",
        f"<language>{HTML_LANG[lang]}</language>",
        f'<atom:link href={quoteattr(base + "rss.xml")} rel="self" type="application/rss+xml"/>',
    ]
    if posts:
        lines.append(f"<lastBuildDate>{when(posts[0])}</lastBuildDate>")
    for post in posts:
        link = escape(base + post.doc.slug + "/")
        lines += [
            "<item>",
            f"<title>{escape(post.meta.title)}</title>",
            f"<link>{link}</link>",
            f'<guid isPermaLink="true">{link}</guid>',
            f"<pubDate>{when(post)}</pubDate>",
            f"<category>{escape(texts[f'blog.kind.{post.kind}'])}</category>",
            f"<description>{escape(post.meta.summary)}</description>",
            "</item>",
        ]
    lines += ["</channel>", "</rss>"]
    return "\n".join(lines) + "\n"


def robots_txt(site_url: str) -> str:
    return f"User-agent: *\nAllow: /\n\nSitemap: {site_url}sitemap.xml\n"
