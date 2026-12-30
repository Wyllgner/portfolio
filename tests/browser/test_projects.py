"""Projetos no navegador, com os projetos de teste: o cartão inteiro abre o caso, a
figura mostra o código que a fez e o índice do caderno acompanha a leitura."""

import shutil
import threading
from collections.abc import Iterator

import pytest
from conftest import edit
from playwright.sync_api import Browser, Page, expect, sync_playwright
from project_samples import add_projects
from test_pages import AXE, VIEWPORTS, _audit

from builder.build import CONTENT, build
from builder.load import load_site
from builder.serve import server

pytestmark = pytest.mark.browser

PAGES = ("projetos/", "projetos/carga/", "en/projects/")


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    root = tmp_path_factory.mktemp("site")
    content = root / "content"
    shutil.copytree(CONTENT, content)
    shutil.rmtree(content / "projects", ignore_errors=True)
    add_projects(content, load_site(content).publications[0].key)
    case = content / "projects" / "carga"
    for n in (1, 2, 3):
        (case / "artigo").mkdir(exist_ok=True)
        shutil.copy(case / "figura.png", case / "artigo" / f"p-{n}.png")
    with (case / "pt.md").open("a", encoding="utf-8") as text:
        text.write('\n[![O artigo](artigo/ "Role para ler")](https://anais.exemplo.org/1)\n')
    edit(content, "projects/carga/pt.md", "lane: industry\n", "lane: industry\nscene: tokenaudit\n")
    out = root / "dist"
    build(out, content)
    httpd = server(out, 0, quiet=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}{load_site(content).config.base_path}"
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


def open_page(browser: Browser, url: str, width: int, **options: object) -> Page:
    phone = width < 800
    context = browser.new_context(
        viewport={"width": width, "height": 844}, has_touch=phone, is_mobile=phone, **options
    )
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url, wait_until="networkidle")
    page.errors = errors  # type: ignore[attr-defined]
    return page


@pytest.mark.parametrize("width", [390, 1440])
def test_whole_card_opens_the_case(browser: Browser, base: str, width: int) -> None:
    page = open_page(browser, base + "projetos/", width)
    card = page.locator("#carga")
    box = card.bounding_box()
    assert box
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + 12)
    page.wait_for_url("**/projetos/carga/")
    assert page.errors == []  # type: ignore[attr-defined]


def test_code_link_sits_above_the_card(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "projetos/", 1440)
    code = page.get_by_role("link", name="Código de Carga elétrica com incerteza no GitHub")
    code.click(trial=True)
    expect(code).to_have_attribute("href", "https://github.com/exemplo/carga")


def test_small_phone_card_leaves_links_to_the_case(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "projetos/", 390)
    expect(page.locator("#carga .project-foot__links")).to_be_hidden()
    expect(page.locator("#classificacao .project-foot__links")).to_be_visible()


@pytest.mark.parametrize("path", ["", "projetos/"])
@pytest.mark.parametrize("width", [820, 1000, 1440])
def test_side_by_side_cards_align_their_feet(
    browser: Browser, base: str, path: str, width: int
) -> None:
    page = open_page(browser, base + path, width)
    boxes = [foot.bounding_box() for foot in page.locator(".project-foot").all()]
    first, second = (box for box in boxes if box)
    if first["x"] != second["x"]:
        assert abs(first["y"] - second["y"]) < 1


VERDICT = "#carga .scene__warn"
MOVING = "document.querySelector('#carga .scene').getAnimations({subtree: true})"


def test_scene_keeps_its_dark_field(browser: Browser, base: str) -> None:
    for path in ("", "projetos/"):
        page = open_page(browser, base + path, 1440)
        field = page.locator(".scene-field").first
        expect(field).to_have_css("background-color", "rgb(17, 19, 23)")


def test_scene_loops_until_paused(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "projetos/", 1440)
    verdict = page.locator(VERDICT)
    for opacity in ("1", "0", "1"):
        expect(verdict).to_have_css("opacity", opacity, timeout=10_000)
    page.get_by_role("button", name="Pausar animações").click()
    page.wait_for_timeout(7500)
    assert page.evaluate(f"{MOVING}.length") == 0
    expect(verdict).to_have_css("opacity", "1")
    page.get_by_role("button", name="Rodar animações").click()
    expect(verdict).to_have_css("opacity", "0")
    expect(verdict).to_have_css("opacity", "1")
    assert page.errors == []  # type: ignore[attr-defined]


def test_scene_starts_on_its_first_frame(browser: Browser, base: str) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 844})
    page = context.new_page()
    page.route("**/behaviors/scenes.js", lambda route: route.abort())
    page.goto(base + "projetos/", wait_until="load")
    expect(page.locator(VERDICT)).to_have_css("opacity", "0")
    context.close()


def test_reduced_motion_shows_the_last_frame(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "projetos/", 1440, reduced_motion="reduce")
    expect(page.locator(VERDICT)).to_have_css("opacity", "1")
    expect(page.locator(".motion-toggle")).to_be_hidden()
    assert page.evaluate(f"{MOVING}.length") == 0


def test_index_never_scrolls_sideways(browser: Browser, base: str) -> None:
    for width in (320, 390, 820, 1024):
        page = open_page(browser, base + "projetos/", width)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width


def test_phone_card_keeps_room_for_its_cover(browser: Browser, base: str) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
    page = context.new_page()
    page.route("**/*.{webp,jpg,png}", lambda route: route.abort())
    page.goto(base + "projetos/", wait_until="load")
    box = page.locator("#classificacao .proj__cover").bounding_box()
    assert box and box["width"] > 300 and box["height"] > 100, "a imagem não empurra o texto"
    context.close()


def test_figure_shows_its_code_in_place(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "projetos/carga/", 1440)
    button = page.locator("#fig-1 .out__reveal")
    code = page.locator("#fig-1-src pre")
    expect(code).to_be_hidden()
    button.click()
    expect(button).to_have_attribute("aria-expanded", "true")
    expect(button).to_have_accessible_name("Ocultar código")
    expect(code).to_be_visible()
    button.click()
    expect(code).to_be_hidden()
    assert page.errors == []  # type: ignore[attr-defined]


def test_phone_figure_code_opens_the_sheet(browser: Browser, base: str) -> None:
    page = open_page(
        browser, base + "projetos/carga/", 390, permissions=["clipboard-read", "clipboard-write"]
    )
    page.locator("#fig-1 .out__reveal").click()
    sheet = page.locator("#folha-codigo")
    expect(sheet).to_be_visible()
    expect(sheet.locator(".code-sheet__cap")).to_have_text("Figura 1. Cobertura por hora do dia")
    expect(sheet.locator("pre")).to_have_text("grafico_cobertura(res)")
    sheet.locator(".code-sheet__copy").click()
    assert page.evaluate("navigator.clipboard.readText()") == "grafico_cobertura(res)"
    assert page.errors == []  # type: ignore[attr-defined]


@pytest.mark.parametrize("width", [390, 1440])
def test_paper_pages_wait_until_the_box_is_used(browser: Browser, base: str, width: int) -> None:
    page = open_page(browser, base + "projetos/carga/", width)
    box = page.locator(".pages")
    box.evaluate("el => el.scrollIntoView({block: 'center'})")
    expect(box.locator("img:visible")).to_have_count(1)
    height = box.evaluate("el => el.scrollHeight")
    box.evaluate("el => el.scrollTo(0, 40)")
    expect(box.locator("img:visible")).to_have_count(3)
    assert box.evaluate("el => el.scrollHeight") == height
    assert page.errors == []  # type: ignore[attr-defined]


def test_notebook_index_follows_and_calls_the_run_card(browser: Browser, base: str) -> None:
    page = open_page(
        browser, base + "projetos/carga/", 1440, permissions=["clipboard-read", "clipboard-write"]
    )
    page.evaluate("document.getElementById('o-problema').scrollIntoView()")
    expect(page.locator(".case-toc__link[aria-current]")).to_have_attribute("href", "#o-problema")
    page.locator('.case-toc__link[href="#rodar"]').click()
    expect(page.locator("#rodar")).to_be_focused()
    assert page.url.endswith("#rodar")
    page.locator(".run__copy").click()
    command = page.evaluate("navigator.clipboard.readText()")
    assert command == "git clone https://github.com/exemplo/carga"
    assert page.errors == []  # type: ignore[attr-defined]


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_project_pages_pass_axe(browser: Browser, base: str, viewport: str) -> None:
    if not AXE.is_file():
        pytest.fail("falta o axe-core: rode make tools")
    problems = [
        f"{path} ({viewport}): {problem}"
        for path in PAGES
        for problem in _audit(browser, base + path, VIEWPORTS[viewport])
    ]
    assert not problems, "\n".join(problems)
