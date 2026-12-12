from pathlib import Path

import pytest
from conftest import edit

from builder.__main__ import main


def test_invalid_content_fails_with_clear_message(
    content: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    edit(content, "tools.yaml", "level: advanced", "level: expert")
    edit(content, "profile.yaml", "https://github.com/exemplo", "github.com/exemplo")
    assert main(["build", "--content", str(content), "--out", str(tmp_path / "dist")]) == 1
    err = capsys.readouterr().err
    assert "Conteúdo inválido (2 problema(s)):" in err
    assert not (tmp_path / "dist").exists()


def test_valid_content_builds(content: Path, tmp_path: Path) -> None:
    assert main(["build", "--content", str(content), "--out", str(tmp_path / "dist")]) == 0
    assert (tmp_path / "dist" / "index.html").is_file()


@pytest.mark.parametrize(
    ("actions", "line"),
    [
        (
            "true",
            "::warning file=content/path.yaml,title=CV desatualizado?::content/path.yaml mudou",
        ),
        ("", "content/path.yaml mudou depois do último PDF do CV"),
    ],
)
def test_cv_check_only_warns(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], actions: str, line: str
) -> None:
    monkeypatch.setattr("builder.__main__.stale", lambda root: ["content/path.yaml"])
    monkeypatch.setenv("GITHUB_ACTIONS", actions)
    assert main(["cv-check"]) == 0
    assert capsys.readouterr().out.startswith(line)
