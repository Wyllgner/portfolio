"""CV em PDF: os arquivos de static/cv/ vão para cv/<nome>-cv-<idioma>.pdf com só título e autor.

O PDF sai do LaTeX (repositório privado), a única exceção à regra de uma fonte por dado.
Por isso stale() diz quais dados mudaram depois do último commit dos PDFs.
"""

import re
import subprocess
import unicodedata
from dataclasses import dataclass
from datetime import date
from io import BytesIO
from pathlib import Path

import pikepdf

from builder.load import ContentError
from builder.models import LANGS, Lang, YearMonth

FOLDER = "cv"
SOURCES = (
    "content/profile.yaml",
    "content/path.yaml",
    "content/tools.yaml",
    "content/awards.yaml",
    "content/publications.bib",
)


@dataclass(frozen=True)
class Cv:
    lang: Lang
    path: str
    data: bytes
    pages: int
    updated: YearMonth


def slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def clean(data: bytes, title: str, author: str) -> tuple[bytes, int]:
    """Troca os metadados por título e autor e apaga o XMP. Devolve o PDF e o número de páginas."""
    with pikepdf.open(BytesIO(data)) as pdf:
        if "/Metadata" in pdf.Root:
            del pdf.Root.Metadata
        info = pikepdf.Dictionary(Title=pikepdf.String(title), Author=pikepdf.String(author))
        pdf.docinfo = pdf.make_indirect(info)
        out = BytesIO()
        pdf.save(out, deterministic_id=True, fix_metadata_version=False)
        return out.getvalue(), len(pdf.pages)


def _git(root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()


def committed_on(root: Path, paths: list[str]) -> date | None:
    """Data do último commit desses arquivos; None se estão fora do git ou com mudança pendente."""
    if _git(root, "status", "--porcelain", "--", *paths) != "":
        return None
    day = _git(root, "log", "-1", "--format=%cs", "--", *paths)
    return date.fromisoformat(day) if day else None


def load_cvs(static: Path, name: str, titles: dict[Lang, str], today: date) -> dict[Lang, Cv]:
    folder = static / FOLDER
    if not folder.is_dir():
        return {}
    expected = {f"cv-{lang}.pdf": lang for lang in LANGS}
    problems = [
        f"static/{FOLDER}/{p.name}: o nome tem que ser {' ou '.join(expected)}"
        for p in sorted(folder.iterdir())
        if p.name not in expected
    ]
    if problems:
        raise ContentError(problems)
    sources = {lang: folder / file for file, lang in expected.items() if (folder / file).is_file()}
    if not sources:
        return {}
    root = static.parent
    day = committed_on(root, [p.relative_to(root).as_posix() for p in sources.values()])
    updated = YearMonth.of(day or today)
    cvs: dict[Lang, Cv] = {}
    for lang, source in sources.items():
        try:
            data, pages = clean(source.read_bytes(), titles[lang], name)
        except pikepdf.PdfError as error:
            problem = f"static/{FOLDER}/{source.name}: PDF inválido ({error})"
            raise ContentError([problem]) from error
        cvs[lang] = Cv(lang, f"{FOLDER}/{slug(name)}-cv-{lang}.pdf", data, pages, updated)
    return cvs


def stale(root: Path) -> list[str]:
    """Dados do CV que mudaram depois do último commit dos PDFs; vazio se os PDFs estão mudando."""
    pdfs = f"static/{FOLDER}"
    commit = _git(root, "log", "-1", "--format=%H", "--", pdfs)
    if not commit or _git(root, "status", "--porcelain", "--", pdfs):
        return []
    changed = _git(root, "diff", "--name-only", commit, "--", *SOURCES)
    return changed.splitlines() if changed else []
