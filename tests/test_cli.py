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
