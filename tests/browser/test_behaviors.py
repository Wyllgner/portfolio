"""Os comportamentos copy, sheet e popover, na página de amostras do make dev."""

import json
import threading
from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page, expect, sync_playwright

from builder.build import CONTENT, ROOT, build
from builder.load import load_site
from builder.serve import server

pytestmark = pytest.mark.browser

AXE = ROOT / "tools" / "checks" / "node_modules" / "axe-core" / "axe.min.js"
EMAIL = "voce@exemplo.com.br"
NO_CLIPBOARD = """
const refuse = () => Promise.reject(new Error('negado'));
Object.defineProperty(navigator, 'clipboard', {value: {writeText: refuse}});
document.execCommand = () => false;
"""


@pytest.fixture(scope="module")
def kit(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    out = tmp_path_factory.mktemp("kit") / "dist"
    build(out, dev=True)
    httpd = server(out, 0, quiet=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = load_site(CONTENT).config.base_path
    yield f"http://127.0.0.1:{httpd.server_address[1]}{base}_kit/"
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


def open_kit(browser: Browser, kit: str, width: int, **options: object) -> Page:
    init = options.pop("init", None)
    context = browser.new_context(viewport={"width": width, "height": 844}, **options)
    context.add_init_script(path=AXE)
    if init:
        context.add_init_script(script=str(init))
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(kit, wait_until="networkidle")
    page.errors = errors  # type: ignore[attr-defined]
    return page


def axe(page: Page, selector: str) -> list[str]:
    page.evaluate(
        "s => Promise.all(document.querySelector(s).getAnimations().map(a => a.finished))",
        selector,
    )
    result = page.evaluate(
        f"axe.run({json.dumps(selector)}, {{runOnly: ['wcag2a', 'wcag2aa', 'wcag22aa']}})"
    )
    return [violation["id"] for violation in result["violations"]]


def test_copy_says_copied_only_when_it_copied(browser: Browser, kit: str) -> None:
    page = open_kit(browser, kit, 1440, permissions=["clipboard-read", "clipboard-write"])
    page.clock.install()
    button = page.locator(".kit__email .copy")
    expect(button).to_have_accessible_name("Copiar e-mail")
    button.click()
    expect(button).to_have_class("copy is-done")
    expect(button).to_contain_text("Copiado")
    expect(page.get_by_role("status")).to_have_text("E-mail copiado.")
    assert page.evaluate("navigator.clipboard.readText()") == EMAIL
    page.clock.fast_forward(2100)
    expect(button).to_have_accessible_name("Copiar e-mail")
    expect(page.get_by_role("status")).to_have_text("")
    assert not page.errors  # type: ignore[attr-defined]


def test_copy_failure_leaves_the_text_selected(browser: Browser, kit: str) -> None:
    page = open_kit(browser, kit, 1440, init=NO_CLIPBOARD)
    button = page.locator(".kit__email .copy")
    button.click()
    expect(button).to_contain_text("Selecionado")
    expect(button).not_to_have_class("copy is-done")
    expect(page.get_by_role("status")).to_have_text(
        "Não foi possível copiar. O texto ficou selecionado."
    )
    assert page.evaluate("getSelection().toString()") == EMAIL
    expect(button).to_be_focused()


def test_popover_traps_focus_and_returns_it(browser: Browser, kit: str) -> None:
    page = open_kit(browser, kit, 1440)
    trigger = page.locator('[data-popover="kit-popover"]')
    panel = page.locator("#kit-popover")
    trigger.click()
    expect(panel).to_be_visible()
    expect(trigger).to_have_attribute("aria-expanded", "true")
    expect(panel.locator(".popover__item").first).to_be_focused()
    for _ in range(5):
        page.keyboard.press("Tab")
    assert page.evaluate("document.querySelector('#kit-popover').contains(document.activeElement)")
    assert axe(page, "#kit-popover") == []
    page.keyboard.press("Escape")
    expect(panel).to_be_hidden()
    expect(trigger).to_be_focused()
    expect(trigger).to_have_attribute("aria-expanded", "false")

    trigger.click()
    expect(panel).to_be_visible()
    page.mouse.click(1300, 100)
    expect(panel).to_be_hidden()
    assert "kit-alvo" not in page.url
    assert not page.errors  # type: ignore[attr-defined]


def test_sheet_opens_closes_and_returns_focus(browser: Browser, kit: str) -> None:
    page = open_kit(browser, kit, 390)
    trigger = page.locator('[data-sheet="kit-folha"]')
    sheet = page.locator("#kit-folha")
    trigger.click()
    expect(sheet).to_be_visible()
    expect(sheet).to_have_class("sheet is-open")
    expect(sheet.locator(".sheet__close")).to_be_focused()
    assert axe(page, "#kit-folha") == []
    page.keyboard.press("Escape")
    expect(sheet).to_be_hidden()
    expect(trigger).to_be_focused()

    trigger.click()
    expect(sheet).to_have_class("sheet is-open")
    page.mouse.click(195, 60)
    expect(sheet).to_be_hidden()
    assert "kit-alvo" not in page.url
    assert not page.errors  # type: ignore[attr-defined]


def test_sheet_follows_the_finger(browser: Browser, kit: str) -> None:
    page = open_kit(browser, kit, 390)
    trigger = page.locator('[data-sheet="kit-folha"]')
    sheet = page.locator("#kit-folha")
    title = sheet.locator(".sheet__title")

    trigger.click()
    page.wait_for_timeout(600)
    box = title.bounding_box()
    assert box
    x, y = box["x"] + 20, box["y"] + 10
    page.mouse.move(x, y)
    page.mouse.down()
    for step in range(1, 5):
        page.mouse.move(x, y + step * 10)
        page.wait_for_timeout(40)
    moved = title.bounding_box()
    assert moved and abs(moved["y"] - (box["y"] + 40)) < 2
    page.wait_for_timeout(200)
    page.mouse.up()
    page.wait_for_timeout(900)
    expect(sheet).to_be_visible()
    rest = title.bounding_box()
    assert rest and abs(rest["y"] - box["y"]) < 1

    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + 60, steps=3)
    page.mouse.up()
    expect(sheet).to_be_hidden()
    expect(trigger).to_be_focused()
    assert not page.errors  # type: ignore[attr-defined]


def test_wide_screen_follows_the_link(browser: Browser, kit: str) -> None:
    page = open_kit(browser, kit, 1440)
    page.locator('[data-popover="kit-popover"]').click()
    expect(page.locator("#kit-folha")).to_be_hidden()
    page.set_viewport_size({"width": 390, "height": 844})
    expect(page.locator("#kit-popover")).to_be_hidden()


def test_sheet_can_be_caught_while_closing(browser: Browser, kit: str) -> None:
    page = open_kit(browser, kit, 390)
    sheet = page.locator("#kit-folha")
    head = sheet.locator(".sheet__head")
    page.locator('[data-sheet="kit-folha"]').click()
    page.wait_for_timeout(600)
    resting = head.bounding_box()
    assert resting
    page.keyboard.press("Escape")
    page.evaluate(
        "s => document.querySelector(s).getAnimations().forEach(a => {"
        " a.pause(); a.currentTime = 80; })",
        "#kit-folha",
    )
    caught = head.bounding_box()
    assert caught and caught["y"] > resting["y"] + 20
    x, y = 120, caught["y"] + 30
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y - 10)
    still = head.bounding_box()
    assert still and abs(still["y"] - (caught["y"] - 10)) < 2
    lift = caught["y"] - resting["y"] + 20
    for step in range(1, 9):
        page.mouse.move(x, y - 10 - lift * step / 8)
        page.wait_for_timeout(30)
    page.wait_for_timeout(200)
    page.mouse.up()
    page.wait_for_timeout(900)
    expect(sheet).to_be_visible()
    expect(sheet).to_have_class("sheet is-open")
    back = head.bounding_box()
    assert back and abs(back["y"] - resting["y"]) < 1
