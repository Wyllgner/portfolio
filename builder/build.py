"""Gera o site em dist/. Por enquanto valida os dados e grava a página "Em breve"."""

import shutil
from datetime import date
from pathlib import Path

from builder.derive import derive
from builder.load import load_site

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "dist"
CONTENT = ROOT / "content"

# Política de segurança da seção 4.2 do plano. Só funciona porque nada é inline.
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; "
    "form-action 'none'; upgrade-insecure-requests"
)

COMING_SOON = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>Em breve</title>
</head>
<body>
<main>
<h1>Em breve</h1>
<p>Este site está em construção.</p>
<p lang="en">This site is under construction.</p>
</main>
</body>
</html>
"""


class UnsafeOutputDirError(ValueError):
    """A pasta de saída apagaria algo que não é saída do build."""


def _check_out_dir(out_dir: Path) -> Path:
    out = out_dir.resolve()
    if out == ROOT or out in ROOT.parents or out == Path.home().resolve():
        raise UnsafeOutputDirError(f"recuso apagar {out}: não é uma pasta de saída")
    return out


def build(
    out_dir: Path = DEFAULT_OUT, content: Path = CONTENT, today: date | None = None
) -> list[Path]:
    """Apaga e recria out_dir com o site gerado. Devolve os arquivos gravados."""
    out = _check_out_dir(out_dir)
    derive(load_site(content), today or date.today())
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    index = out / "index.html"
    index.write_text(COMING_SOON, encoding="utf-8")
    return [index]
