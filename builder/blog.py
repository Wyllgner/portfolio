"""O blog: os posts de cada idioma, o tempo de leitura e como citar um post."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

from builder.load import Document, Entry, Site
from builder.models import Lang, PostMeta

WORDS_PER_MINUTE = 200
MONTHS_EN = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


@dataclass(frozen=True)
class Post:
    entry: Entry
    doc: Document
    minutes: int

    @property
    def meta(self) -> PostMeta:
        return self.doc.meta  # type: ignore[return-value]

    @property
    def date(self) -> date:
        return self.meta.date

    @property
    def kind(self) -> str:
        return self.meta.kind


@dataclass(frozen=True)
class Citation:
    before: str
    source: str  # o nome do blog, em itálico
    after: str
    bibtex: str

    @property
    def text(self) -> str:
        return self.before + self.source + self.after


def reading_minutes(text: str) -> int:
    """Minutos de leitura a 200 palavras por minuto; código e fórmulas contam como texto."""
    return max(1, round(len(re.findall(r"\w+", text)) / WORDS_PER_MINUTE))


def posts(site: Site, lang: Lang) -> list[Post]:
    """Os posts escritos neste idioma, do mais novo ao mais antigo."""
    found = [
        Post(entry, entry.versions[lang], reading_minutes(entry.versions[lang].body))
        for entry in site.posts
        if lang in entry.versions
    ]
    return sorted(found, key=lambda p: (p.date, p.entry.folder), reverse=True)


def _ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def citation(post: Post, author: str, blog: str, url: str, months: list[str]) -> Citation:
    """ABNT em português, APA em inglês, e o BibTeX. months: as abreviações do idioma."""
    given, surname = author.rsplit(" ", 1)
    title, day = post.meta.title, post.date
    if post.doc.lang == "pt":
        when = f"{day.day} {months[day.month - 1]} {day.year}"
        before = f"{surname.upper()}, {given}. {title}. "
        after = f", {when}. Disponível em: {url}."
    else:
        initials = " ".join(f"{part[0]}." for part in given.split())
        when = f"{day.year}, {MONTHS_EN[day.month - 1]} {day.day}"
        before = f"{surname}, {initials} ({when}). {title}. "
        after = f". {url}"
    word = re.sub(r"[^a-z0-9]", "", _ascii(post.doc.slug.split("-")[0]).lower())
    key = f"{re.sub(r'[^a-z]', '', _ascii(surname).lower())}{day.year}{word}"
    bibtex = (
        f"@misc{{{key},\n"
        f"  author = {{{author}}},\n"
        f"  title  = {{{title}}},\n"
        f"  year   = {{{day.year}}},\n"
        f"  url    = {{{url}}}\n"
        "}"
    )
    return Citation(before, blog, after, bibtex)
