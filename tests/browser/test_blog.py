"""O blog no navegador, com os posts de teste: o filtro guarda a escolha no endereço, a nota abre
no lugar, o código e a citação se copiam e o sumário acompanha a leitura."""

import re
import shutil
import threading
from collections.abc import Iterator

import pytest
from blog_posts import add_activity, add_posts
from playwright.sync_api import Browser, Page, expect, sync_playwright
from test_pages import AXE, VIEWPORTS, _audit

from builder.build import CONTENT, build
from builder.load import load_site
from builder.serve import server

pytestmark = pytest.mark.browser

PAGES = (
    "blog/",
    "blog/intervalos/",
    "blog/cinco-linhas/",
    "blog/minicurso/",
    "en/blog/",
    "en/blog/intervalos/",
)


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    root = tmp_path_factory.mktemp("site")
    content = root / "content"
    shutil.copytree(CONTENT, content)
    add_posts(content)
    add_activity(content)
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


def visible_kinds(page: Page) -> list[str]:
    return page.locator(".blog-row:not([hidden])").evaluate_all(
        "rows => rows.map((row) => row.dataset.kind)"
    )


def test_filter_keeps_its_choice_in_the_address(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "blog/", 1440)
    assert visible_kinds(page) == ["essay", "note", "essay", "activity"]
    page.get_by_role("button", name=re.compile("^Notas")).click()
    assert visible_kinds(page) == ["note"]
    expect(page.locator("#blog-y2025").locator("..")).to_be_hidden()
    assert page.url.endswith("/blog/#notas")
    page.keyboard.press("ArrowLeft")
    expect(page.get_by_role("button", name=re.compile("^Ensaios"))).to_be_focused()
    assert visible_kinds(page) == ["essay", "essay"]
    assert page.url.endswith("/blog/#ensaios")
    page.get_by_role("button", name=re.compile("^Todos")).click()
    assert page.url.endswith("/blog/")
    assert page.errors == []  # type: ignore[attr-defined]

    arrived = open_page(browser, base + "blog/#notas", 390)
    assert visible_kinds(arrived) == ["note"]
    pressed = arrived.get_by_role("button", name=re.compile("^Notas"))
    expect(pressed).to_have_attribute("aria-pressed", "true")
    knob = arrived.locator(".filter__knob").bounding_box()
    button = pressed.bounding_box()
    assert knob and button
    assert abs(knob["x"] - button["x"]) < 1 and abs(knob["height"] - button["height"]) < 1


def test_activities_have_an_address_and_fit_a_small_phone(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "blog/#atividades", 320)
    assert visible_kinds(page) == ["activity"]
    options = page.locator(".filter__option")
    expect(options).to_have_count(4)
    assert page.locator(".filter").evaluate("f => f.scrollWidth <= f.clientWidth")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.errors == []  # type: ignore[attr-defined]


def test_note_opens_in_place_and_leads_to_the_list(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "blog/intervalos/", 1440)
    page.locator("#fn-1").click()
    panel = page.locator("#nota")
    expect(panel).to_be_visible()
    expect(panel.locator(".note-pop__title")).to_have_text("Nota 1")
    expect(panel.locator(".note-pop__text")).to_contain_text("Gneiting e Raftery")
    expect(panel.locator(".back")).to_have_count(0)
    panel.locator("[data-note-go]").click()
    expect(panel).to_be_hidden()
    expect(page.locator("#ref-1")).to_be_focused()
    assert page.url.endswith("#ref-1")
    page.locator("#ref-1 .back").click()
    expect(page.locator("#fn-1")).to_be_in_viewport()
    assert page.errors == []  # type: ignore[attr-defined]


def test_phone_note_opens_the_sheet(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "blog/intervalos/", 390)
    page.locator("#fn-2").click()
    sheet = page.locator("#folha-nota")
    expect(sheet).to_be_visible()
    expect(sheet.locator(".sheet__title")).to_have_text("Nota 2")
    expect(sheet.locator(".note-card")).to_contain_text("suposição de troca")
    assert page.errors == []  # type: ignore[attr-defined]


def test_code_and_citation_copy(browser: Browser, base: str) -> None:
    page = open_page(
        browser, base + "blog/intervalos/", 1440, permissions=["clipboard-read", "clipboard-write"]
    )
    code = page.locator(".codecell__copy")
    expect(code).to_have_count(1)
    code.click()
    expect(code).to_contain_text("Copiado")
    assert page.evaluate("navigator.clipboard.readText()").startswith("def cobertura(y,")

    bib = page.locator(".cite__panel--bib")
    expect(bib).to_be_hidden()
    page.get_by_text("BibTeX", exact=True).click()
    expect(bib).to_be_visible()
    expect(page.locator(".cite__panel--text")).to_be_hidden()
    bib.locator(".cite__copy").click()
    assert page.evaluate("navigator.clipboard.readText()").startswith("@misc{")
    assert page.errors == []  # type: ignore[attr-defined]


def test_contents_follow_the_reading(browser: Browser, base: str) -> None:
    page = open_page(browser, base + "blog/intervalos/", 1440)
    page.evaluate("document.getElementById('como-medir-a-cobertura').scrollIntoView()")
    current = page.locator(".post-toc__link[aria-current]")
    expect(current).to_have_attribute("href", "#como-medir-a-cobertura")

    phone = open_page(browser, base + "blog/intervalos/", 390)
    phone.evaluate("document.getElementById('o-que-um-intervalo-promete').scrollIntoView()")
    pill = phone.locator(".post-tocpill")
    expect(pill.locator("[data-index-label]")).to_have_text("O que um intervalo promete")
    expect(pill.locator("[data-index-num]")).to_have_text("1")
    pill.click()
    sheet = phone.locator("#folha-sumario")
    expect(sheet).to_be_visible()
    sheet.get_by_role("link", name="O que ainda falha").click()
    expect(sheet).to_be_hidden()
    expect(phone.locator("#o-que-ainda-falha")).to_be_in_viewport()
    assert phone.url.endswith("#o-que-ainda-falha")
    assert page.errors == [] and phone.errors == []  # type: ignore[attr-defined]


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_blog_pages_pass_axe(browser: Browser, base: str, viewport: str) -> None:
    if not AXE.is_file():
        pytest.fail("falta o axe-core: rode make tools")
    problems = [
        f"{path} ({viewport}): {problem}"
        for path in PAGES
        for problem in _audit(browser, base + path, VIEWPORTS[viewport])
    ]
    assert not problems, "\n".join(problems)
