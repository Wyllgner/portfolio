"""Lê e valida content/. Junta todos os problemas numa mensagem só, com arquivo e campo."""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pybtex.database import Person, parse_string
from pybtex.exceptions import PybtexError
from pybtex.richtext import Text as LatexText
from pydantic import BaseModel, TypeAdapter, ValidationError

from builder.models import (
    LANGS,
    Award,
    CareerPath,
    Lang,
    PostMeta,
    Profile,
    ProjectMeta,
    PubKind,
    Publication,
    PublicationExtra,
    SiteConfig,
    Tools,
)

KIND_BY_BIBTEX_TYPE: dict[str, PubKind] = {
    "article": "journal",
    "inproceedings": "conference",
    "incollection": "chapter",
    "inbook": "chapter",
}
PEER_REVIEWED_KINDS = {"journal", "conference", "workshop", "symposium"}
DOI = re.compile(r"^10\.\d{4,9}/\S+$")
POST_FOLDER = re.compile(r"^(\d{4}-\d{2}-\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)$")

MESSAGES = {
    "missing": "campo obrigatório",
    "extra_forbidden": "campo desconhecido (erro de digitação?)",
    "string_too_short": "não pode ficar vazio",
    "too_short": "precisa de pelo menos {min_length} item(ns)",
    "too_long": "aceita no máximo {max_length} item(ns)",
    "literal_error": "use um destes valores: {expected}",
    "bool_parsing": "use true ou false",
    "bool_type": "use true ou false",
    "int_parsing": "precisa ser um número inteiro",
    "int_type": "precisa ser um número inteiro",
    "greater_than": "precisa ser maior que {gt}",
    "greater_than_equal": "precisa ser pelo menos {ge}",
    "less_than_equal": "precisa ser no máximo {le}",
    "date_parsing": "use uma data no formato AAAA-MM-DD",
    "date_from_datetime_parsing": "use uma data no formato AAAA-MM-DD",
    "date_type": "use uma data no formato AAAA-MM-DD",
    "list_type": "precisa ser uma lista",
    "dict_type": "precisa ter campos dentro",
    "model_type": "precisa ter campos dentro",
    "model_attributes_type": "precisa ter campos dentro",
    "string_type": "precisa ser um texto",
}
TYPE_TAGS = {"str", "none", "int", "float", "bool", "Localized", "YearMonth"}


class ContentError(Exception):
    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("\n".join(problems))


@dataclass(frozen=True)
class Document:
    lang: Lang
    slug: str
    meta: ProjectMeta | PostMeta
    body: str
    source: Path


@dataclass(frozen=True)
class Entry:
    folder: str
    versions: dict[Lang, Document]


@dataclass(frozen=True)
class Site:
    config: SiteConfig
    profile: Profile
    path: CareerPath
    tools: Tools
    awards: tuple[Award, ...]
    publications: tuple[Publication, ...]
    projects: tuple[Entry, ...]
    posts: tuple[Entry, ...]


@dataclass
class _Report:
    base: Path
    problems: list[str] = field(default_factory=list)

    def add(self, path: Path, message: str, where: str = "") -> None:
        try:
            name = path.relative_to(self.base).as_posix()
        except ValueError:
            name = path.as_posix()
        self.problems.append(f"{name} › {where}: {message}" if where else f"{name}: {message}")

    def add_validation(self, path: Path, error: ValidationError, prefix: str = "") -> None:
        seen: set[str] = set()
        for item in error.errors():
            where = " › ".join(
                ([prefix] if prefix else []) + [_segment(s) for s in item["loc"] if _keep(s)]
            )
            message = _message(item)
            if (where, message) not in seen:
                seen.add((where, message))
                self.add(path, message, where)


def _keep(segment: str | int) -> bool:
    return isinstance(segment, int) or ("[" not in segment and segment not in TYPE_TAGS)


def _segment(segment: str | int) -> str:
    return f"item {segment + 1}" if isinstance(segment, int) else segment


def _message(item: Any) -> str:
    if item["type"] == "value_error":
        return str(item["ctx"]["error"])
    ctx = dict(item.get("ctx", {}))
    if "expected" in ctx:
        ctx["expected"] = str(ctx["expected"]).replace("'", "").replace(" or ", " ou ")
    template = MESSAGES.get(item["type"])
    return template.format(**ctx) if template else item["msg"]


class _UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        keys: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in keys:
                raise yaml.constructor.ConstructorError(
                    None, None, f"chave repetida: {key}", key_node.start_mark
                )
            keys.add(key)
        return super().construct_mapping(node, deep)


def parse_yaml(text: str) -> Any:
    return yaml.load(text, Loader=_UniqueKeyLoader)


def _read_yaml(path: Path, report: _Report, *, optional: bool = False) -> Any:
    if not path.is_file():
        if not optional:
            report.add(path, "arquivo não encontrado")
        return None
    try:
        return parse_yaml(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        report.add(path, f"YAML inválido: {_yaml_problem(error)}")
        return None


def _yaml_problem(error: yaml.YAMLError) -> str:
    mark = getattr(error, "problem_mark", None)
    problem = getattr(error, "problem", None) or str(error)
    return f"{problem} (linha {mark.line + 1})" if mark else problem


def _validate[M: BaseModel](model: type[M], data: Any, path: Path, report: _Report) -> M | None:
    if data is None:
        return None
    try:
        return model.model_validate(data)
    except ValidationError as error:
        report.add_validation(path, error)
        return None


def _load_awards(path: Path, report: _Report) -> tuple[Award, ...]:
    data = _read_yaml(path, report)
    if data is None:
        return ()
    try:
        return tuple(TypeAdapter(list[Award]).validate_python(data))
    except ValidationError as error:
        report.add_validation(path, error)
        return ()


def _person(person: Person) -> str:
    parts = person.first_names + person.middle_names + person.prelast_names + person.last_names
    return _latex(" ".join(parts))


def _latex(text: str) -> str:
    return re.sub(r"\s+", " ", LatexText.from_latex(text).render_as("text")).strip()


def _load_publications(bib: Path, extras_path: Path, report: _Report) -> tuple[Publication, ...]:
    if not bib.is_file():
        report.add(bib, "arquivo não encontrado")
        return ()
    try:
        entries = parse_string(bib.read_text(encoding="utf-8"), "bibtex").entries
    except PybtexError as error:
        report.add(bib, f"BibTeX inválido: {error}")
        return ()

    raw_extras = _read_yaml(extras_path, report, optional=True) or {}
    if not isinstance(raw_extras, dict):
        report.add(extras_path, "precisa ser um mapa: chave do .bib → extras")
        raw_extras = {}
    extras: dict[str, PublicationExtra] = {}
    for key, data in raw_extras.items():
        if key not in entries:
            report.add(extras_path, f"a chave {key} não existe em {bib.name}", str(key))
            continue
        try:
            extras[key] = PublicationExtra.model_validate(data or {})
        except ValidationError as error:
            report.add_validation(extras_path, error, prefix=str(key))

    publications = []
    for key, entry in entries.items():
        extra = extras.get(key, PublicationExtra())
        kind = extra.kind or KIND_BY_BIBTEX_TYPE.get(entry.type.lower())
        if kind is None:
            report.add(bib, f"tipo @{entry.type} sem kind; defina kind em {extras_path.name}", key)
            continue
        fields = {name.lower(): value for name, value in entry.fields.items()}
        venue = fields.get("journal") or fields.get("booktitle") or fields.get("publisher")
        doi = fields.get("doi", "").strip() or None
        missing = [name for name in ("title", "year") if not fields.get(name)]
        if not venue:
            missing.append("journal ou booktitle")
        if not entry.persons.get("author"):
            missing.append("author")
        if missing:
            report.add(bib, f"faltam {', '.join(missing)}", key)
            continue
        if doi and not DOI.match(doi):
            report.add(bib, f"DOI inválido: {doi}", key)
            continue
        try:
            publications.append(
                Publication(
                    key=key,
                    kind=kind,
                    peer_reviewed=(
                        extra.peer_reviewed
                        if extra.peer_reviewed is not None
                        else kind in PEER_REVIEWED_KINDS
                    ),
                    accepted=fields.get("pubstate", "").strip().lower() == "accepted",
                    title=_latex(fields["title"]),
                    authors=tuple(_person(p) for p in entry.persons["author"]),
                    year=int(fields["year"]),
                    venue=_latex(venue),
                    venue_short=extra.venue,
                    doi=doi,
                    url=fields.get("url", "").strip() or None,
                    pages=fields.get("pages", "").replace("--", "–").strip() or None,
                    highlight=extra.highlight,
                    why=extra.why,
                    pdf=extra.pdf,
                )
            )
        except ValidationError as error:
            report.add_validation(bib, error, prefix=key)
        except ValueError as error:
            report.add(bib, f"entrada inválida: {error}", key)
    return tuple(sorted(publications, key=lambda p: -p.year))


def _split_frontmatter(text: str) -> tuple[str, str] | None:
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", text, re.S)
    return (match[1], match[2]) if match else None


def _load_entries[M: (ProjectMeta, PostMeta)](
    folder: Path, model: type[M], report: _Report, *, dated: bool
) -> tuple[Entry, ...]:
    if not folder.is_dir():
        return ()
    entries = []
    for item in sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.startswith(".")):
        default_slug, folder_date = item.name, None
        if dated:
            match = POST_FOLDER.match(item.name)
            if not match:
                report.add(item, "o nome da pasta precisa ser AAAA-MM-DD-slug")
                continue
            folder_date, default_slug = match[1], match[2]
        versions: dict[Lang, Document] = {}
        for lang in LANGS:
            source = item / f"{lang}.md"
            if not source.is_file():
                continue
            parts = _split_frontmatter(source.read_text(encoding="utf-8"))
            if parts is None:
                report.add(source, "falta o frontmatter entre linhas ---")
                continue
            try:
                data = parse_yaml(parts[0])
            except yaml.YAMLError as error:
                report.add(source, f"frontmatter inválido: {_yaml_problem(error)}")
                continue
            meta = _validate(model, data, source, report)
            if meta is None:
                continue
            if folder_date and meta.date.isoformat() != folder_date:
                report.add(
                    source, f"a data {meta.date} não bate com a pasta ({folder_date})", "date"
                )
            if meta.cover and not (item / meta.cover).is_file():
                report.add(source, f"a imagem {meta.cover} não está na pasta", "cover")
            art = getattr(meta, "art", None)
            if art and not (item / art).is_file():
                report.add(source, f"a imagem {art} não está na pasta", "art")
            versions[lang] = Document(lang, meta.slug or default_slug, meta, parts[1], source)
        if not any((item / f"{lang}.md").is_file() for lang in LANGS):
            report.add(item, "precisa de pt.md, en.md ou os dois")
        if versions:
            entries.append(Entry(item.name, versions))
    _check_unique_slugs(entries, folder, report)
    return tuple(entries)


def _check_unique_slugs(entries: list[Entry], folder: Path, report: _Report) -> None:
    for lang in LANGS:
        owner: dict[str, str] = {}
        for entry in entries:
            document = entry.versions.get(lang)
            if document is None:
                continue
            if document.slug in owner:
                report.add(
                    folder,
                    f"o slug {document.slug} ({lang}) se repete em {owner[document.slug]} "
                    f"e {entry.folder}",
                )
            owner[document.slug] = entry.folder


def load_site(root: Path) -> Site:
    """Lê content/ inteiro. Levanta ContentError com todos os problemas encontrados."""
    report = _Report(root.parent)
    config = _validate(
        SiteConfig, _read_yaml(root / "site.yaml", report), root / "site.yaml", report
    )
    profile = _validate(
        Profile, _read_yaml(root / "profile.yaml", report), root / "profile.yaml", report
    )
    path = _validate(CareerPath, _read_yaml(root / "path.yaml", report), root / "path.yaml", report)
    tools = _validate(Tools, _read_yaml(root / "tools.yaml", report), root / "tools.yaml", report)
    awards = _load_awards(root / "awards.yaml", report)
    publications = _load_publications(root / "publications.bib", root / "publications.yaml", report)
    projects = _load_entries(root / "projects", ProjectMeta, report, dated=False)
    posts = _load_entries(root / "posts", PostMeta, report, dated=True)

    keys = {p.key for p in publications}
    for index, award in enumerate(awards):
        if award.publication and award.publication not in keys:
            report.add(
                root / "awards.yaml",
                f"a chave {award.publication} não existe em publications.bib",
                f"item {index + 1} › publication",
            )
    for project in projects:
        for document in project.versions.values():
            paper = getattr(document.meta, "paper", None)
            if paper and paper not in keys:
                report.add(
                    document.source, f"a chave {paper} não existe em publications.bib", "paper"
                )

    if report.problems or not (config and profile and path and tools):
        raise ContentError(report.problems or ["conteúdo incompleto"])
    return Site(config, profile, path, tools, awards, publications, projects, posts)
