"""Arquivos que o site gera além das páginas: o routes.json das sugestões da 404."""

from builder.derive import Stats
from builder.i18n import Strings
from builder.load import Site
from builder.models import LANGS, Lang, Localized, Section
from builder.routes import section_path

# Palavras que levam a cada página, nos dois idiomas, além do nome e do endereço dela.
PAGE_WORDS: dict[Section, str] = {
    "home": "inicio home index sobre about",
    "projects": "projetos projeto projects project trabalhos trabalho work codigo code github",
    "publications": (
        "publicacoes publicacao publications publication artigos artigo papers paper pubs "
        "premios premio awards award pesquisa research"
    ),
    "blog": "blog posts post ensaios ensaio notas nota essays notes",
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
        result[lang] = items
    return result


def _both(text: Localized) -> list[str]:
    return [text.get(lang) for lang in LANGS]


def _inside(section: Section, title: str, href: str, words: list[str]) -> dict:
    return {"in": section, "title": title, "url": href, "words": " ".join(dict.fromkeys(words))}
