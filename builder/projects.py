"""Os projetos: os de cada idioma, do mais novo ao mais antigo, com o artigo de onde vieram."""

from dataclasses import dataclass

from builder.career import slug
from builder.load import Document, Entry, Site
from builder.models import Lang, ProjectMeta, Publication


@dataclass(frozen=True)
class Project:
    entry: Entry
    doc: Document
    paper: Publication | None

    @property
    def meta(self) -> ProjectMeta:
        return self.doc.meta  # type: ignore[return-value]

    @property
    def area_id(self) -> str:
        """A área no endereço do filtro (#previsao)."""
        return slug(self.meta.area)

    @property
    def has_case(self) -> bool:
        """Só o projeto com texto tem estudo de caso; o resto vive no índice."""
        return bool(self.doc.body.strip())


def projects(site: Site, lang: Lang) -> list[Project]:
    papers = {pub.key: pub for pub in site.publications}
    found = [
        Project(entry, doc, papers.get(doc.meta.paper or ""))  # type: ignore[union-attr]
        for entry in site.projects
        if (doc := entry.versions.get(lang))
    ]
    return sorted(found, key=lambda p: (p.meta.date, p.entry.folder), reverse=True)
