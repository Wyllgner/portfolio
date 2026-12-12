"""Início no navegador: o topo cabe na tela, a capa fica sob a barra e as provas abrem."""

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
    yield f"http://127.0.0.1:{httpd.server_address[1]}{base}"
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


def open_page(browser: Browser, url: str, width: int, height: int, **options: object) -> Page:
    context = browser.new_context(
        viewport={"width": width, "height": height}, reduced_motion="reduce", **options
    )
    page = context.new_page()
    page.goto(url, wait_until="networkidle")
    return page


def box(page: Page, selector: str) -> dict[str, float]:
    return page.locator(selector).evaluate(
        "el => { const r = el.getBoundingClientRect(); "
        "return {top: r.top, bottom: r.bottom, left: r.left, right: r.right}; }"
    )


def test_top_fills_the_first_screen(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 1440, 900)
    hero, photo, now = box(page, ".hero"), box(page, ".hero__photo"), box(page, ".now")
    assert hero["bottom"] <= 900
    assert photo["left"] < now["left"] and now["right"] < photo["right"]
    assert photo["top"] < now["top"] and now["bottom"] < photo["bottom"]
    expect(page.locator(".hero__cta")).to_be_visible()
    expect(page.locator(".strip")).to_be_hidden()


def test_cover_runs_under_the_bar(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 390, 844)
    bar = page.locator(".site-bar")
    assert box(page, ".hero__photo")["top"] == 0
    expect(bar).to_have_class("site-bar site-bar--cover is-top")
    expect(page.locator(".site-bar__cv")).to_be_hidden()
    expect(page.locator(".hero__cv")).to_be_visible()
    page.mouse.wheel(0, 700)
    expect(bar).not_to_have_class("site-bar site-bar--cover is-top")
    expect(page.locator(".site-bar__cv")).to_be_visible()


@pytest.mark.parametrize("width", [390, 820, 1440])
def test_nothing_scrolls_sideways(browser: Browser, url: str, width: int) -> None:
    page = open_page(browser, url, width, 900)
    assert page.evaluate("document.documentElement.scrollWidth") <= width


def test_proof_opens_the_popover_on_desktop(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 1440, 900)
    page.locator(".proof--pub").click()
    expect(page.locator("#prova-artigos")).to_be_visible()
    expect(page.locator(".proof--pub")).to_have_attribute("aria-expanded", "true")


def test_proof_opens_the_sheet_on_the_phone(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 390, 844, has_touch=True, is_mobile=True)
    page.locator(".proof--award").tap()
    expect(page.locator("#prova-premios-folha")).to_be_visible()


def test_ribbon_only_on_the_desktop(browser: Browser, url: str) -> None:
    expect(open_page(browser, url, 1440, 900).locator(".ribbon")).to_be_visible()
    expect(open_page(browser, url, 390, 844).locator(".ribbon")).to_be_hidden()


def test_cv_sheet_picks_the_language(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 390, 844, has_touch=True, is_mobile=True)
    page.locator(".hero__cv").tap()
    sheet = page.locator("#folha-cv")
    expect(sheet).to_be_visible()
    download = sheet.locator(".cv-card__download:visible")
    expect(download).to_have_count(1)
    expect(download).to_have_attribute("hreflang", "pt-BR")
    sheet.locator(".cv-lang__item", has_text="English").tap()
    expect(download).to_have_attribute("hreflang", "en")
    expect(sheet.locator(".group__row").first).to_have_attribute("href", "/portfolio/recrutadores/")
