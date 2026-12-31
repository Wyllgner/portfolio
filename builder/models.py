"""Formato de cada arquivo de content/. Campo desconhecido é erro, para pegar erro de digitação."""

import re
from dataclasses import dataclass
from datetime import date
from pathlib import PurePosixPath
from typing import Annotated, Any, Literal, Self
from urllib.parse import urlsplit

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainValidator,
    field_validator,
    model_validator,
)

Lang = Literal["pt", "en"]
LANGS: tuple[Lang, ...] = ("pt", "en")
Lane = Literal["research", "industry"]
ToolLevel = Literal["advanced", "intermediate", "basic"]
LanguageLevel = Literal["native", "fluent", "advanced", "intermediate", "basic"]
PubKind = Literal["journal", "conference", "workshop", "symposium", "chapter", "abstract"]
Section = Literal["home", "projects", "publications", "blog", "path", "recruiters"]

HTML_TAG = re.compile(r"<[A-Za-z/!?]")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class Localized(Model):
    pt: str = Field(min_length=1)
    en: str = Field(min_length=1)

    @field_validator("pt", "en")
    @classmethod
    def _no_html(cls, value: str) -> str:
        if HTML_TAG.search(value):
            raise ValueError("HTML não é permitido; use só *itálico* e [links](url)")
        return value

    def get(self, lang: Lang) -> str:
        return self.pt if lang == "pt" else self.en


def _is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, dict):
        return all(_is_blank(v) for v in value.values())
    return isinstance(value, str) and not value.strip()


def _as_localized(value: Any) -> Any:
    if isinstance(value, str | int | float) and not isinstance(value, bool):
        return {"pt": str(value), "en": str(value)}
    return value


def _required_text(value: Any) -> Any:
    if _is_blank(value):
        raise ValueError("não pode ficar vazio")
    return _as_localized(value)


def _optional_text(value: Any) -> Any:
    return None if _is_blank(value) else _as_localized(value)


def _blank_to_none(value: Any) -> Any:
    return None if _is_blank(value) else value


def _https(value: str | None) -> str | None:
    if value is None:
        return None
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.netloc or " " in value:
        raise ValueError("precisa ser um endereço completo começando com https://")
    return value


def _pdf(value: str | None) -> str | None:
    """Um endereço https:// ou um .pdf de static/ (pdf/artigo.pdf)."""
    if value is None or "://" in value:
        return _https(value)
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or path.suffix.lower() != ".pdf":
        raise ValueError("use https://… ou um .pdf de static/, ex.: pdf/artigo.pdf")
    return value


def _scene(value: str | None) -> str | None:
    if value and not SLUG.match(value):
        raise ValueError("use só o nome do arquivo de templates/scenes/, sem .html")
    return value


def _in_folder(value: str | None) -> str | None:
    """Um arquivo da pasta do texto, ex.: capa.jpg."""
    if value is not None:
        path = PurePosixPath(value)
        if urlsplit(value).scheme or path.is_absolute() or ".." in path.parts:
            raise ValueError("use um arquivo da pasta do texto, ex.: capa.jpg")
    return value


def _email(value: str | None) -> str | None:
    if value is not None and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise ValueError("e-mail inválido")
    return value


Text = Annotated[Localized, BeforeValidator(_required_text)]
OptText = Annotated[Localized | None, BeforeValidator(_optional_text)]
Url = Annotated[str, AfterValidator(_https)]
OptUrl = Annotated[str | None, BeforeValidator(_blank_to_none), AfterValidator(_https)]
OptEmail = Annotated[str | None, BeforeValidator(_blank_to_none), AfterValidator(_email)]
OptStr = Annotated[str | None, BeforeValidator(_blank_to_none)]
OptPdf = Annotated[str | None, BeforeValidator(_blank_to_none), AfterValidator(_pdf)]
OptScene = Annotated[str | None, BeforeValidator(_blank_to_none), AfterValidator(_scene)]
OptFile = Annotated[str | None, BeforeValidator(_blank_to_none), AfterValidator(_in_folder)]


@dataclass(frozen=True, order=True)
class YearMonth:
    year: int
    month: int | None = None

    @property
    def first_month(self) -> int:
        return self.year * 12 + (self.month or 1) - 1

    @property
    def last_month(self) -> int:
        return self.year * 12 + (self.month or 12) - 1

    @property
    def iso(self) -> str:
        return str(self.year) if self.month is None else f"{self.year}-{self.month:02d}"

    @classmethod
    def of(cls, day: date) -> Self:
        return cls(day.year, day.month)


def _year_month(value: Any) -> YearMonth:
    if isinstance(value, YearMonth):
        return value
    match = re.fullmatch(r"(\d{4})(?:-(\d{2}))?", str(value).strip())
    if not match:
        raise ValueError("use o formato AAAA ou AAAA-MM, ex.: 2022 ou 2022-03")
    year, month = int(match[1]), int(match[2]) if match[2] else None
    if not 1950 <= year <= 2100 or (month is not None and not 1 <= month <= 12):
        raise ValueError("ano ou mês fora do intervalo")
    return YearMonth(year, month)


def _optional_year_month(value: Any) -> YearMonth | None:
    return None if _is_blank(value) else _year_month(value)


YM = Annotated[YearMonth, PlainValidator(_year_month)]
OptYM = Annotated[YearMonth | None, PlainValidator(_optional_year_month)]
Year = Annotated[int, Field(ge=1950, le=2100)]


TAB_SECTIONS = ("home", "projects", "publications", "blog")


class SiteConfig(Model):
    url: Url
    source: OptUrl = None
    published: list[Section] = Field(min_length=1)
    menu: list[Section]
    tabbar: list[Section]

    @field_validator("url")
    @classmethod
    def _ends_with_slash(cls, value: str) -> str:
        if not value.endswith("/"):
            raise ValueError("termine o endereço com /")
        return value

    @field_validator("published", "menu", "tabbar")
    @classmethod
    def _unique(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("seção repetida")
        return value

    @field_validator("tabbar")
    @classmethod
    def _tabs_have_icons(cls, value: list[str]) -> list[str]:
        if extra := [section for section in value if section not in TAB_SECTIONS]:
            raise ValueError(f"sem ícone de aba: {', '.join(extra)}; use {', '.join(TAB_SECTIONS)}")
        return value

    @model_validator(mode="after")
    def _home_published(self) -> Self:
        if "home" not in self.published:
            raise ValueError("home precisa estar em published")
        return self

    @property
    def base_path(self) -> str:
        return urlsplit(self.url).path or "/"

    def is_published(self, section: Section) -> bool:
        return section in self.published


class NowItem(Model):
    kind: Literal["status", "writing", "reading"]
    text: Text


class Now(Model):
    month: YM
    items: list[NowItem] = Field(min_length=1, max_length=3)


class Booking(Model):
    url: OptUrl = None
    minutes: int = Field(gt=0, le=120)


class Links(Model):
    linkedin: OptUrl = None
    github: OptUrl = None
    scholar: OptUrl = None
    orcid: OptUrl = None
    lattes: OptUrl = None


class Language(Model):
    name: Text
    level: LanguageLevel
    note: OptText = None


class Photo(Model):
    file: str = Field(pattern=r"^img/[\w.-]+\.(jpe?g|png|webp)$")
    alt: Text


class Profile(Model):
    name: str = Field(min_length=1)
    role: Text
    city: Text
    photo: Photo
    headline: Text
    lede: Text
    now: Now
    open_to_work: bool
    seeking: Text
    seeking_note: OptText = None
    work_mode: Text
    contract: Text
    notice_days: int = Field(ge=0, le=365)
    today: Text
    reply_days: int = Field(ge=1, le=30)
    booking: Booking
    email: OptEmail = None
    links: Links
    languages: list[Language] = Field(min_length=1)


class _Period(Model):
    start: YM
    end: OptYM = None

    @model_validator(mode="after")
    def _end_after_start(self) -> Self:
        if self.end is not None and self.end.last_month < self.start.first_month:
            raise ValueError("end vem antes de start")
        return self


class Experience(_Period):
    role: Text
    lane: Lane
    org: Text
    short: Text
    city: OptText = None
    highlights: list[Text] = Field(min_length=1, max_length=2)

    @property
    def title(self) -> Localized:
        return self.role

    @property
    def place(self) -> Localized:
        return self.org


class Education(_Period):
    degree: Text
    lane: Lane
    institution: Text
    short: Text
    note: OptText = None
    thesis: OptText = None

    @property
    def title(self) -> Localized:
        return self.degree

    @property
    def place(self) -> Localized:
        return self.institution


class CareerPath(Model):
    experience: list[Experience] = Field(min_length=1)
    education: list[Education] = Field(min_length=1)


class Tool(Model):
    name: Text
    level: ToolLevel
    since: Year


class Tools(Model):
    tools: list[Tool] = Field(min_length=1)
    methods: list[Text] = Field(min_length=1)
    areas: list[Text] = Field(min_length=1, max_length=3)


AwardGroup = Literal["paper", "competition", "distinction"]


class Award(Model):
    title: Text
    event: Text
    year: Year
    highlight: bool = False
    publication: OptStr = None
    url: OptUrl = None
    kind: Literal["competition", "distinction"] | None = None

    @property
    def group(self) -> AwardGroup:
        """O grupo na página de publicações: por artigo, em competição ou outra distinção."""
        return "paper" if self.publication else (self.kind or "distinction")


class PublicationExtra(Model):
    kind: PubKind | None = None
    peer_reviewed: bool | None = None
    highlight: bool = False
    venue: OptText = None
    why: OptText = None
    pdf: OptPdf = None


class Publication(Model):
    key: str
    kind: PubKind
    peer_reviewed: bool
    accepted: bool
    title: str
    authors: tuple[str, ...]
    year: Year
    venue: str
    venue_short: Localized | None = None
    doi: str | None = None
    url: OptUrl = None
    pages: str | None = None
    highlight: bool = False
    why: Localized | None = None
    pdf: OptPdf = None


class _Frontmatter(Model):
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    date: date
    slug: OptStr = None
    cover: OptFile = None
    cover_alt: OptStr = None

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: str | None) -> str | None:
        if value is not None and not SLUG.match(value):
            raise ValueError("use só letras minúsculas, números e hífens, ex.: previsao-de-carga")
        return value

    @model_validator(mode="after")
    def _cover_has_alt(self) -> Self:
        if self.cover and not self.cover_alt:
            raise ValueError("cover precisa de cover_alt (texto alternativo da imagem)")
        return self


class ProjectMeta(_Frontmatter):
    area: str = Field(min_length=1)
    card: OptStr = None  # a frase do cartão no índice; sem ela, vale o summary
    scene: OptScene = None  # a animação do índice: templates/scenes/<scene>.html
    art: OptFile = None  # a capa do índice; decorativa, por isso sem texto alternativo
    lane: Lane
    code: OptUrl = None
    paper: OptStr = None


class PostMeta(_Frontmatter):
    kind: Literal["essay", "note", "activity"]
    keywords: tuple[str, ...] = ()
    # A ficha de uma atividade (minicurso, palestra, oficina); date é a do post, held a do evento
    event: OptStr = None
    place: OptStr = None
    held: date | None = None
    hours: int | None = Field(default=None, gt=0)
    slides: OptPdf = None

    @model_validator(mode="after")
    def _facts_of_an_activity(self) -> Self:
        if self.kind == "activity":
            if not self.event:
                raise ValueError("uma atividade precisa de event (onde ela aconteceu)")
            return self
        extra = [f for f in ("event", "place", "held", "hours", "slides") if getattr(self, f)]
        if extra:
            raise ValueError(f"só kind: activity aceita {', '.join(extra)}")
        return self
