"""Recrutadores no navegador: um jeito por largura, o resumo na primeira tela e copiado inteiro."""

import threading
from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page, expect, sync_playwright

from builder.build import CONTENT, build
from builder.load import load_site
from builder.serve import server

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    out = tmp_path_factory.mktemp("site") / "dist"
    build(out)
    httpd = server(out, 0, quiet=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = load_site(CONTENT).config.base_path
    yield f"http://127.0.0.1:{httpd.server_address[1]}{base}recrutadores/"
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


def open_page(browser: Browser, url: str, width: int, height: int, **options: object) -> Page:
    context = browser.new_context(viewport={"width": width, "height": height}, **options)
    page = context.new_page()
    page.goto(url, wait_until="networkidle")
    return page


@pytest.mark.parametrize(
    ("width", "height", "columns"), [(1440, 900, 1), (1024, 768, 1), (850, 1180, 2), (390, 844, 0)]
)
def test_one_set_of_actions_per_layout(
    browser: Browser, url: str, width: int, height: int, columns: int
) -> None:
    page = open_page(browser, url, width, height)
    card, phone = page.locator(".rec-card"), page.locator(".rec-phone")
    if columns:
        expect(card).to_be_visible()
        expect(phone).to_be_hidden()
        template = card.evaluate("el => getComputedStyle(el).gridTemplateColumns")
        assert len(template.split()) == columns
    else:
        expect(phone).to_be_visible()
        expect(card).to_be_hidden()
        expect(page.locator(".site-bar__back")).to_be_visible()


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (820, 1180)])
def test_summary_fits_the_first_screen(browser: Browser, url: str, width: int, height: int) -> None:
    page = open_page(browser, url, width, height)
    bottom = page.locator("#resumo").evaluate("el => el.getBoundingClientRect().bottom")
    assert bottom <= height


def test_copy_the_summary(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 1440, 900, permissions=["clipboard-read", "clipboard-write"])
    button = page.locator(".rec-card__copy")
    button.click()
    expect(button).to_contain_text("Resumo copiado")
    text = page.evaluate("navigator.clipboard.readText()")
    lines = text.splitlines()
    assert lines[0] == load_site(CONTENT).profile.name
    assert [line.split(":")[0] for line in lines[3:9]] == [
        "Busco",
        "Onde",
        "Regime",
        "Disponível",
        "Experiência",
        "Idiomas",
    ]
    assert lines[-1] == f"Página: {load_site(CONTENT).config.url}recrutadores/"


def test_without_javascript_nothing_offers_to_copy(browser: Browser, url: str) -> None:
    for width in (1440, 390):
        page = open_page(browser, url, width, 900, java_script_enabled=False)
        expect(page.locator("[data-behavior=copy]:visible")).to_have_count(0)
        expect(page.locator(".rec-card__hint")).to_be_hidden()
