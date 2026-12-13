"""Comparação visual (etapa 4.2): cada tipo de página em 390, 820, 1024 e 1440 px contra a
referência aprovada em tests/visual/refs/.

As referências só valem no contêiner do Playwright, onde o navegador desenha igual na sua máquina
e no CI: rode `make visual`. Para aprovar uma mudança, `make visual-update`, confira as imagens no
diff do PR e faça commit delas. Quando falha, a imagem atual e o diff ficam em
test-results/visual/.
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
from blog_posts import add_posts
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
    root = tmp_path_factory.mktemp("visual")
    content = root / "content"
    shutil.copytree(HERE / "content", content)
    add_posts(content)
    add_projects(content, "amorim2026trigger")
    out = root / "dist"
    build(out, content, date(2026, 12, 10))
    routes = site_routes(load_site(content))
    base = load_site(content).config.base_path
    paths = {}
    for page in PAGES:
        route = next(r for r in routes if r.page == page and r.lang == "pt")
        paths[page] = base + route.path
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


@pytest.mark.parametrize("width", SCREENS)
@pytest.mark.parametrize("page", [*PAGES, "404"])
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
        actual.save(RESULTS / name)
        if diff:
            diff.save(RESULTS / name.replace(".png", "-diff.png"))
        pytest.fail(f"{name}: {problem}; veja test-results/visual/")
