"""Projetos no navegador, com os projetos de teste: o filtro por área diz quantos sobram, a
figura mostra o código que a fez e o índice do caderno acompanha a leitura."""

import re
import shutil
import threading
from collections.abc import Iterator

import pytest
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


def visible_rows(page: Page) -> list[str]:
    return page.locator(".proj:not([hidden])").evaluate_all("rows => rows.map((row) => row.id)")


def test_area_filter_says_how_many_are_left(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "projetos/", 1440)
    assert visible_rows(page) == ["classificacao", "carga"]
    page.get_by_role("button", name=re.compile("^Energia")).click()
    assert visible_rows(page) == ["carga"]
    assert page.url.endswith("/projetos/#energia")
    expect(page.locator("#projetos-conta")).to_have_text("1 projeto em Energia, com código aberto.")
    page.get_by_role("button", name=re.compile("^Todos")).click()
    expect(page.locator("#projetos-conta")).to_have_text("2 projetos, todos com código aberto.")
    assert page.errors == []  # type: ignore[attr-defined]

    arrived = open_page(browser, base + "projetos/#linguagem", 390)
    assert visible_rows(arrived) == ["classificacao"]


def test_phone_filter_never_cuts_a_name(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "projetos/", 320)
    names = page.locator(".filter__option")
    names.nth(1).evaluate("el => el.textContent = 'Uma área de nome bem comprido'")
    assert names.evaluate_all("els => els.every(el => el.scrollWidth <= el.clientWidth)")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    last = names.last
    last.click()
    bar, box = page.locator(".filter").bounding_box(), last.bounding_box()
    assert bar and box and box["x"] + box["width"] <= bar["x"] + bar["width"] + 1


def test_phone_card_keeps_room_for_its_proof(browser: Browser, base: str) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
    page = context.new_page()
    page.route("**/*.{webp,jpg,png}", lambda route: route.abort())
    page.goto(base + "projetos/", wait_until="load")
    box = page.locator("#classificacao .proj__proof").bounding_box()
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
