"""Comparação visual (etapa 4.2): cada tipo de página em 390, 820, 1024 e 1440 px contra a
referência aprovada em tests/visual/refs/.

As referências só valem no contêiner do Playwright, onde o navegador desenha igual na sua máquina
e no CI: rode `make visual`. Quando falha, test-results/visual/index.html mostra a referência, a
imagem atual e a diferença lado a lado. Para aprovar a mudança, `make visual-update` e commit das
novas referências.
"""

import io
import os
import shutil
import threading
from collections.abc import Iterator
from datetime import date
from importlib.metadata import version
from pathlib import Path

import pytest
from blog_posts import add_activity, add_posts
from PIL import Image, ImageChops
from playwright.sync_api import Browser, sync_playwright
from project_samples import add_projects

from builder.build import ROOT, build
from builder.load import load_site
from builder.routes import site_routes
from builder.serve import server

pytestmark = pytest.mark.visual

HERE = Path(__file__).parent
REFS = HERE / "refs"
RESULTS = ROOT / "test-results" / "visual"
# Largura e altura da tela: a altura conta para o que usa svh, como a capa do Início no celular
SCREENS = {390: 844, 820: 1180, 1024: 768, 1440: 900}
PAGES = ("home", "path", "publications", "recruiters", "projects", "project", "blog", "post")
# Diferença de cor por canal que ainda conta como igual, e quantos pixels podem passar dela
TOLERANCE = 24
MAX_CHANGED = 0.0002
UPDATE = os.environ.get("VISUAL_UPDATE") == "1"
REPORT = """<!doctype html>
<html lang="pt-BR">
<meta charset="utf-8">
<title>Comparação visual</title>
<style>
body {{ margin: 24px; background: #f2f2f7; color: #1d1d1f; font: 15px system-ui, sans-serif; }}
h1 {{ font-size: 22px; }}
h2 {{ margin: 32px 0 4px; font-size: 17px; }}
p {{ margin: 0 0 12px; color: #6e6e73; }}
.row {{ display: flex; gap: 16px; align-items: flex-start; overflow-x: auto; }}
figure {{ flex: none; margin: 0; }}
figcaption {{ margin-bottom: 6px; color: #6e6e73; }}
img {{ display: block; width: 360px; border: 1px solid #d1d1d6; border-radius: 6px; }}
</style>
<h1>Comparação visual: {count} diferença(s)</h1>
<p>Se a mudança foi de propósito, rode make visual-update e faça commit das referências novas.</p>
{rows}
</html>
"""
SETTLE = """async () => {
  for (const img of document.images) img.loading = "eager";
  await Promise.all([...document.images].map((img) => img.decode().catch(() => {})));
  await document.fonts.ready;
  await Promise.all(document.getAnimations().map((a) => a.finished));
}"""


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[str, dict[str, str]]]:
    image = os.environ.get("VISUAL_IMAGE", "")
    if not image:
        pytest.skip("rode com make visual: as referências valem só no contêiner do Playwright")
    if f":v{version('playwright')}-" not in image:
        pytest.fail(
            f"a imagem {image} não é a do Playwright {version('playwright')}: atualize "
            "VISUAL_IMAGE no Makefile e rode make visual-update"
        )
    shutil.rmtree(RESULTS, ignore_errors=True)
    root = tmp_path_factory.mktemp("visual")
    content = root / "content"
    shutil.copytree(HERE / "content", content)
    add_posts(content)
    add_activity(content)
    add_projects(content, "amorim2026trigger")
    out = root / "dist"
    build(out, content, date(2026, 12, 10))
    routes = site_routes(load_site(content))
    base = load_site(content).config.base_path
    paths = {}
    for page in PAGES:
        route = next(r for r in routes if r.page == page and r.lang == "pt")
        paths[page] = base + route.path
    paths["activity"] = f"{paths['blog']}minicurso/"
    paths["404"] = base + "nao-existe/"
    httpd = server(out, 0, quiet=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}", paths
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


def compare(actual: Image.Image, reference: Image.Image) -> tuple[str, Image.Image | None]:
    """O problema, se houver, e uma imagem com os pixels mudados em vermelho."""
    if actual.size != reference.size:
        return f"o tamanho mudou de {reference.size} para {actual.size}", None
    channels = ImageChops.difference(actual, reference).split()
    worst = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
    changed = worst.point(lambda v: 255 if v > TOLERANCE else 0)
    count = changed.histogram()[255]
    if count <= actual.width * actual.height * MAX_CHANGED:
        return "", None
    faded = Image.blend(reference, Image.new("RGB", reference.size, "white"), 0.7)
    faded.paste(Image.new("RGB", reference.size, "#ff2d55"), mask=changed)
    return f"{count} pixels diferentes", faded


def report() -> None:
    """test-results/visual/index.html com cada falha: referência, agora e diferença."""
    rows = []
    references = sorted(RESULTS.glob("*-ref.png"))
    for reference in references:
        stem = reference.name.removesuffix("-ref.png")
        cells = [("Referência", reference.name), ("Agora", f"{stem}.png")]
        if (RESULTS / f"{stem}-diff.png").is_file():
            cells.append(("Diferença (mudou em vermelho)", f"{stem}-diff.png"))
        figures = "".join(
            f'<figure><figcaption>{label}</figcaption><a href="{src}"><img src="{src}" '
            f'alt="{label}"></a></figure>'
            for label, src in cells
        )
        problem = (RESULTS / f"{stem}.txt").read_text(encoding="utf-8")
        rows.append(f'<h2>{stem}</h2><p>{problem}</p><div class="row">{figures}</div>')
    html = REPORT.format(count=len(references), rows="\n".join(rows))
    (RESULTS / "index.html").write_text(html, encoding="utf-8")


@pytest.mark.parametrize("width", SCREENS)
@pytest.mark.parametrize("page", [*PAGES, "activity", "404"])
def test_page_matches_reference(
    site: tuple[str, dict[str, str]], browser: Browser, page: str, width: int
) -> None:
    origin, paths = site
    context = browser.new_context(
        viewport={"width": width, "height": SCREENS[width]}, reduced_motion="reduce"
    )
    tab = context.new_page()
    tab.goto(origin + paths[page], wait_until="networkidle")
    tab.evaluate(SETTLE)
    name = f"{page}-{width}.png"
    shot = tab.screenshot(full_page=True, animations="disabled", caret="hide")
    context.close()
    actual = Image.open(io.BytesIO(shot)).convert("RGB")
    reference = REFS / name
    if UPDATE:
        REFS.mkdir(exist_ok=True)
        actual.save(reference, optimize=True)
        return
    if not reference.is_file():
        pytest.fail(f"falta a referência {name}: rode make visual-update")
    with Image.open(reference) as opened:
        problem, diff = compare(actual, opened.convert("RGB"))
    if problem:
        RESULTS.mkdir(parents=True, exist_ok=True)
        stem = name.removesuffix(".png")
        actual.save(RESULTS / name)
        shutil.copyfile(reference, RESULTS / f"{stem}-ref.png")
        if diff:
            diff.save(RESULTS / f"{stem}-diff.png")
        (RESULTS / f"{stem}.txt").write_text(problem, encoding="utf-8")
        report()
        pytest.fail(f"{name}: {problem}; veja test-results/visual/index.html")
