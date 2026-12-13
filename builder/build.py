"""Gera o site em dist/: valida os dados, monta as rotas e renderiza cada página."""

import json
import shutil
from datetime import date
from pathlib import Path

from builder.assets import Assets
from builder.blog import posts
from builder.check import sample_data
from builder.cv import SOURCES, committed_on, load_cvs
from builder.derive import derive
from builder.feeds import robots_txt, routes_json, rss_xml, sitemap_xml
from builder.i18n import load_i18n
from builder.kit import ROUTE as KIT_ROUTE
from builder.kit import TYPES, kit_css, prototype_pages, read_tokens
from builder.load import ContentError, load_site
from builder.models import LANGS
from builder.render import Renderer
from builder.routes import section_path, site_routes

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "dist"
CONTENT = ROOT / "content"
TEMPLATES = ROOT / "templates"
I18N = ROOT / "i18n"
STATIC = ROOT / "static"
CACHE = ROOT / ".cache" / "img"
CARDS_CACHE = ROOT / ".cache" / "og"


class UnsafeOutputDirError(ValueError):
    """A pasta de saída apagaria algo que não é saída do build."""


def _check_out_dir(out_dir: Path) -> Path:
    out = out_dir.resolve()
    if out == ROOT or out in ROOT.parents or out == Path.home().resolve():
        raise UnsafeOutputDirError(f"recuso apagar {out}: não é uma pasta de saída")
    return out


def build(
    out_dir: Path = DEFAULT_OUT,
    content: Path = CONTENT,
    today: date | None = None,
    *,
    dev: bool = False,
    prototypes: Path | None = None,
) -> list[Path]:
    """Gera o site numa pasta temporária e só então troca out_dir por ela.

    dev=True acrescenta a página de amostras /_kit/, que nunca vai para o site publicado.
    """
    out = _check_out_dir(out_dir)
    site = load_site(content)
    if not (STATIC / site.profile.photo.file).is_file():
        raise ContentError(
            [f"content/profile.yaml › photo.file: static/{site.profile.photo.file} não existe"]
        )
    today = today or date.today()
    stats = derive(site, today)
    routes = site_routes(site)
    strings = load_i18n(I18N)
    name = site.profile.name
    titles = {lang: strings[lang]["cv.title"].format(name=name) for lang in LANGS}
    cvs = load_cvs(STATIC, name, titles, today)
    updated = committed_on(ROOT, list(SOURCES)) if content == CONTENT else None

    temp = out.with_name(f".{out.name}.tmp")
    if temp.exists():
        shutil.rmtree(temp)
    try:
        assets = Assets(STATIC, temp, site.config.base_path, CACHE)
        assets.build()
        for cv in cvs.values():
            (temp / cv.path).parent.mkdir(parents=True, exist_ok=True)
            (temp / cv.path).write_bytes(cv.data)
        renderer = Renderer(
            TEMPLATES, site, stats, strings, routes, assets, cvs, updated or today, CARDS_CACHE
        )
        for route in routes:
            target = temp / route.output
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(renderer.page(route), encoding="utf-8")
        (temp / "404.html").write_text(renderer.not_found(), encoding="utf-8")
        url = site.config.url
        (temp / "sitemap.xml").write_text(sitemap_xml(routes, url), encoding="utf-8")
        (temp / "robots.txt").write_text(robots_txt(url), encoding="utf-8")
        if site.config.is_published("blog"):
            for lang in LANGS:
                feed = temp / section_path("blog", lang) / "rss.xml"
                feed.parent.mkdir(parents=True, exist_ok=True)
                feed.write_text(rss_xml(site, posts(site, lang), strings, lang), encoding="utf-8")
        known = routes_json(site, stats, strings, site.config.base_path)
        (temp / "routes.json").write_text(
            json.dumps(known, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
        if dev:
            tokens = read_tokens(STATIC / "css" / "tokens.css")
            (temp / "_kit").mkdir()
            (temp / "_kit" / "kit.css").write_text(kit_css(STATIC, tokens), encoding="utf-8")
            kit = {"tokens": tokens, "types": TYPES, "prototypes": prototype_pages(prototypes)}
            html = renderer.page(KIT_ROUTE, {"kit": kit})
            (temp / KIT_ROUTE.output).write_text(html, encoding="utf-8")
        if problems := sample_data(temp):
            raise ContentError(problems)
    except BaseException:
        shutil.rmtree(temp, ignore_errors=True)
        raise
    if out.exists():
        shutil.rmtree(out)
    temp.rename(out)
    return sorted(p for p in out.rglob("*") if p.is_file())
