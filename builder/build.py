"""Gera o site em dist/: valida os dados, monta as rotas e renderiza cada página."""

import shutil
from datetime import date
from pathlib import Path

from builder.derive import derive
from builder.i18n import load_i18n
from builder.load import load_site
from builder.render import Renderer
from builder.routes import site_routes

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "dist"
CONTENT = ROOT / "content"
TEMPLATES = ROOT / "templates"
I18N = ROOT / "i18n"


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
    site = load_site(content)
    stats = derive(site, today or date.today())
    routes = site_routes(site)
    renderer = Renderer(TEMPLATES, site, stats, load_i18n(I18N), routes)
    pages = {route.output: renderer.page(route) for route in routes}

    if out.exists():
        shutil.rmtree(out)
    written = []
    for name, html in pages.items():
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
        written.append(target)
    return written
