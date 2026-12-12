import os
import subprocess
from datetime import date
from io import BytesIO
from pathlib import Path

import pikepdf
import pytest

from builder.cv import clean, committed_on, load_cvs, slug, stale
from builder.load import ContentError
from builder.models import YearMonth

TITLES = {"pt": "Currículo de Ana Teste", "en": "Ana Teste – CV"}


def make_pdf(pages: int = 2, producer: str = "pdfTeX-1.40.25") -> bytes:
    pdf = pikepdf.new()
    for _ in range(pages):
        pdf.add_blank_page()
    pdf.docinfo = pdf.make_indirect(
        pikepdf.Dictionary(
            Producer=pikepdf.String(producer),
            Creator=pikepdf.String("LaTeX with hyperref"),
            CreationDate=pikepdf.String("D:20261211120000-03'00'"),
        )
    )
    pdf.docinfo[pikepdf.Name("/PTEX.Fullbanner")] = pikepdf.String("This is pdfTeX")
    with pdf.open_metadata(set_pikepdf_as_editor=False) as xmp:
        xmp["dc:creator"] = ["Alguém"]
    out = BytesIO()
    pdf.save(out)
    return out.getvalue()


def test_slug() -> None:
    assert slug("Wyllgner França de Amorim") == "wyllgner-franca-de-amorim"
    assert slug("  Ana  Teste ") == "ana-teste"


def test_clean_keeps_only_title_and_author() -> None:
    data, pages = clean(make_pdf(3), "Currículo de Ana Teste", "Ana Teste")
    assert pages == 3
    with pikepdf.open(BytesIO(data)) as pdf:
        assert {k: str(v) for k, v in pdf.docinfo.items()} == {
            "/Title": "Currículo de Ana Teste",
            "/Author": "Ana Teste",
        }
        assert "/Metadata" not in pdf.Root
    assert b"pdfTeX" not in data


def test_clean_is_deterministic() -> None:
    source = make_pdf()
    assert clean(source, "T", "A") == clean(source, "T", "A")


def test_load_cvs(tmp_path: Path) -> None:
    (tmp_path / "cv").mkdir()
    (tmp_path / "cv" / "cv-pt.pdf").write_bytes(make_pdf(2))
    cvs = load_cvs(tmp_path, "Ana Teste", TITLES, date(2026, 12, 11))
    assert list(cvs) == ["pt"]
    assert cvs["pt"].path == "cv/ana-teste-cv-pt.pdf"
    assert cvs["pt"].pages == 2
    assert cvs["pt"].updated == YearMonth(2026, 12)


def test_no_cv_folder(tmp_path: Path) -> None:
    assert load_cvs(tmp_path, "Ana Teste", TITLES, date(2026, 12, 11)) == {}


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("curriculo.pdf", b"", "o nome tem que ser cv-pt.pdf ou cv-en.pdf"),
        ("cv-en.pdf", b"nada", "PDF inválido"),
    ],
)
def test_load_cvs_problems(tmp_path: Path, name: str, data: bytes, message: str) -> None:
    (tmp_path / "cv").mkdir()
    (tmp_path / "cv" / name).write_bytes(data)
    with pytest.raises(ContentError) as error:
        load_cvs(tmp_path, "Ana Teste", TITLES, date(2026, 12, 11))
    assert message in error.value.problems[0]


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "Teste")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "teste@exemplo.com")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    git(tmp_path, "init", "-q")
    (tmp_path / "content").mkdir()
    (tmp_path / "content" / "path.yaml").write_text("a\n", encoding="utf-8")
    (tmp_path / "static" / "cv").mkdir(parents=True)
    (tmp_path / "static" / "cv" / "cv-pt.pdf").write_bytes(make_pdf())
    commit(tmp_path, "2026-11-20T10:00:00")
    return tmp_path


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def commit(root: Path, when: str) -> None:
    git(root, "add", "-A")
    env = {**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    subprocess.run(["git", "commit", "-q", "-m", "x"], cwd=root, check=True, env=env)


def test_updated_comes_from_the_pdf_commit(repo: Path) -> None:
    assert committed_on(repo, ["static/cv/cv-pt.pdf"]) == date(2026, 11, 20)
    cvs = load_cvs(repo / "static", "Ana Teste", TITLES, date(2026, 12, 11))
    assert cvs["pt"].updated == YearMonth(2026, 11)


def test_pending_pdf_counts_as_today(repo: Path) -> None:
    (repo / "static" / "cv" / "cv-pt.pdf").write_bytes(make_pdf(1))
    assert committed_on(repo, ["static/cv/cv-pt.pdf"]) is None
    cvs = load_cvs(repo / "static", "Ana Teste", TITLES, date(2026, 12, 11))
    assert cvs["pt"].updated == YearMonth(2026, 12)


def test_outside_git_counts_as_today(tmp_path: Path) -> None:
    assert committed_on(tmp_path, ["static/cv/cv-pt.pdf"]) is None


def test_stale_lists_data_changed_after_the_pdfs(repo: Path) -> None:
    assert stale(repo) == []
    (repo / "content" / "path.yaml").write_text("b\n", encoding="utf-8")
    assert stale(repo) == ["content/path.yaml"]
    commit(repo, "2026-11-21T10:00:00")
    assert stale(repo) == ["content/path.yaml"]
    (repo / "static" / "cv" / "cv-pt.pdf").write_bytes(make_pdf(1))
    assert stale(repo) == []
    commit(repo, "2026-11-22T10:00:00")
    assert stale(repo) == []


def test_stale_without_pdfs(tmp_path: Path) -> None:
    assert stale(tmp_path) == []
