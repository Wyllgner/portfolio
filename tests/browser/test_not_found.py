"""404 no navegador: lê o endereço, sugere uma página, troca para o inglês e desenha a faixa."""

import json
import threading
from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page, expect, sync_playwright

from builder.build import CONTENT, build
from builder.load import load_site
from builder.serve import server

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[str, dict]]:
    out = tmp_path_factory.mktemp("site") / "dist"
    build(out)
    httpd = server(out, 0, quiet=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = load_site(CONTENT).config.base_path
    known = json.loads((out / "routes.json").read_text(encoding="utf-8"))
    yield f"http://127.0.0.1:{httpd.server_address[1]}{base}", known
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


def open_missing(browser: Browser, url: str, width: int = 1440, **options: object) -> Page:
    phone = width < 800
    context = browser.new_context(
        viewport={"width": width, "height": 900},
        reduced_motion="reduce",
        has_touch=phone,
        is_mobile=phone,
        **options,
    )
    page = context.new_page()
    response = page.goto(url, wait_until="networkidle")
    assert response and response.status == 404
    return page


def test_guess_from_the_address(site: tuple[str, dict], browser: Browser) -> None:
    url, known = site
    page = open_missing(browser, url + "trajetoria/ufpr")
    expect(page.locator(".nf__path")).to_have_text("/portfolio/trajetoria/ufpr")
    entry = next(i for i in known["pt"] if i.get("in") == "path" and "UFPR" in i["title"])
    link = page.locator(".nf-guess__link")
    expect(link).to_have_text(entry["title"])
    expect(link).to_have_attribute("href", entry["url"])
    expect(page.locator(".nf-guess")).to_contain_text(", em Trajetória?")
    expect(page.locator(".nf__home")).to_have_class(
        "button button--md nf__home only-desktop button--soft"
    )


def test_a_number_alone_is_no_guess(site: tuple[str, dict], browser: Browser) -> None:
    url, _ = site
    page = open_missing(browser, url + "2023/")
    expect(page.locator(".nf-guess .nf-guess__none")).to_be_visible()
    expect(page.locator(".nf-guess__link")).to_have_count(0)
    expect(page.locator(".nf__home")).not_to_have_class("button--soft")


def test_english_under_en(site: tuple[str, dict], browser: Browser) -> None:
    url, _ = site
    page = open_missing(browser, url + "en/curriculum")
    assert page.evaluate("document.documentElement.lang") == "en"
    assert page.title().startswith("Page not found · ")
    expect(page.locator("h1")).to_have_text("This page fell outside the interval.")
    expect(page.locator(".nf-guess")).to_contain_text("Did you mean the page")
    expect(page.locator(".nf-guess__link")).to_have_attribute("href", "/portfolio/en/path/")
    expect(page.locator("template[data-prefix]")).to_have_count(0)


def test_phone_shows_the_guess_as_a_row(site: tuple[str, dict], browser: Browser) -> None:
    url, _ = site
    page = open_missing(browser, url + "experiencia", 390)
    expect(page.locator(".nf-phone__label")).to_be_visible()
    row = page.locator(".nf-cell a.group__row")
    expect(row).to_have_attribute("href", "/portfolio/trajetoria/")
    expect(row.locator(".group__tile")).to_have_count(1)
    expect(row.locator(".group__sub")).to_have_count(0)
    expect(page.locator(".site-bar__cv")).to_be_hidden()


def test_band_has_one_point_per_item(site: tuple[str, dict], browser: Browser) -> None:
    url, known = site
    page = open_missing(browser, url + "x/y")
    expect(page.locator(".nf-band__point")).to_have_count(max(len(known["pt"]), 3))
    expect(page.locator(".nf-band__label")).to_have_text("/portfolio/x/y")
    expect(page.locator(".nf-band__hit")).to_have_count(1)


@pytest.mark.parametrize("width", [390, 820, 1440])
def test_long_address_never_scrolls_sideways(
    site: tuple[str, dict], browser: Browser, width: int
) -> None:
    url, _ = site
    page = open_missing(browser, url + "um-endereco-muito-comprido-" * 6 + "/fim", width)
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    label = page.locator(".nf-band__label").text_content() or ""
    assert label.startswith("/…/") and len(label) <= (22 if width < 800 else 40)


def test_without_javascript(site: tuple[str, dict], browser: Browser) -> None:
    url, _ = site
    page = open_missing(browser, url + "en/x", java_script_enabled=False)
    expect(page.locator(".nf__plain")).to_be_visible()
    expect(page.locator(".nf-band")).to_be_hidden()
    expect(page.locator(".nf-guess .nf-guess__none")).to_be_hidden()
    expect(page.locator(".nf-paths a").first).to_be_visible()
