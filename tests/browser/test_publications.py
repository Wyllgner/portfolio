"""Publicações no navegador: artigos e prêmios apontam uns para os outros, o índice acompanha
a leitura e, no celular, cada artigo abre a sua folha."""

import re
import threading
from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page, expect, sync_playwright

from builder.build import CONTENT, build
from builder.load import load_site
from builder.serve import server

pytestmark = pytest.mark.browser

LANDED = re.compile(r"\bis-landed\b")
ON = re.compile(r"\bis-on\b")


@pytest.fixture(scope="module")
def url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    out = tmp_path_factory.mktemp("site") / "dist"
    build(out)
    httpd = server(out, 0, quiet=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = load_site(CONTENT).config.base_path
    yield f"http://127.0.0.1:{httpd.server_address[1]}{base}publicacoes/"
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


def in_view(page: Page, selector: str) -> None:
    box = page.locator(selector).bounding_box()
    assert box is not None
    assert box["y"] >= 64 and box["y"] + box["height"] <= 844, "fica entre as barras"


def test_award_tag_and_see_the_paper_land_each_other(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 1440)
    tag = page.locator(".paper__award").first
    award = tag.get_attribute("href") or ""
    paper = tag.evaluate("(a) => a.closest('.paper').id")
    tag.click()
    expect(page.locator(award)).to_be_focused()
    assert page.evaluate("location.hash") == award
    in_view(page, award)

    page.locator(f"{award} .award__paper").click()
    expect(page.locator(f"#{paper}")).to_be_focused()
    assert page.evaluate("location.hash") == f"#{paper}"
    in_view(page, f"#{paper}")
    assert page.errors == []  # type: ignore[attr-defined]


def test_reduced_motion_holds_the_tint(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 1440, reduced_motion="reduce")
    tag = page.locator(".paper__award").first
    award = page.locator(tag.get_attribute("href") or "")
    tag.click()
    expect(award).to_have_class(LANDED)
    expect(award).not_to_have_class(LANDED, timeout=2000)
    expect(award).to_be_focused()


def test_arriving_at_an_award_lands_it(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 1440)
    anchor = page.locator(".award").first.get_attribute("id")
    page.goto(f"{url}#{anchor}")
    expect(page.locator(f"#{anchor}")).to_be_focused()


@pytest.mark.parametrize("width", [1000, 1440])
def test_index_follows_the_reading(browser: Browser, url: str, width: int) -> None:
    page = open_page(browser, url, width)
    current = page.locator(".record-index [aria-current]")
    links = page.locator(".record-index__link")
    expect(current).to_have_attribute("href", links.first.get_attribute("href") or "")
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    expect(current).to_have_attribute("href", links.last.get_attribute("href") or "")


def test_phone_row_opens_the_paper_sheet(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 390)
    award = page.locator(".award:has(.award__paper)").first
    anchor = award.get_attribute("id")
    key = award.locator(".award__paper").get_attribute("href") or ""
    page.locator(f"{key} .paper__open").tap()
    sheet = page.locator(f"#folha-{key[1:]}")
    expect(sheet).to_have_class(re.compile(r"\bis-open\b"))
    expect(sheet.locator(".paper__authors")).to_be_visible()

    sheet.locator("a[data-land]").first.tap()
    expect(sheet).not_to_be_visible()
    expect(page.locator(f"#{anchor}")).to_be_focused()
    assert page.evaluate("location.hash") == f"#{anchor}"
    assert page.errors == []  # type: ignore[attr-defined]


def test_phone_award_row_opens_its_paper(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 390)
    link = page.locator(".award__paper").first
    key = link.get_attribute("href") or ""
    link.tap()
    expect(page.locator(f"#folha-{key[1:]}")).to_have_class(re.compile(r"\bis-open\b"))
    assert page.evaluate("location.hash") == ""


def test_phone_section_index_jumps(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 390)
    scrubber = page.locator(".record-scrubber")
    expect(scrubber).not_to_have_class(ON)
    expect(page.locator(".record-index")).to_be_hidden()
    page.evaluate("window.scrollTo(0, 700)")
    expect(scrubber).to_have_class(ON)

    last = scrubber.locator("a").last
    target = last.get_attribute("href") or ""
    box = last.bounding_box()
    assert box is not None
    page.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    assert page.evaluate("location.hash") == target
    top = page.evaluate(f"document.querySelector('{target}').getBoundingClientRect().top")
    assert abs(top - 48) <= 1, "a seção para logo abaixo da barra"

    year = scrubber.locator("a.num").first
    year.focus()
    page.keyboard.press("Enter")
    assert page.evaluate("location.hash") == year.get_attribute("href")


def test_phone_rows_hide_authors_and_links(browser: Browser, url: str) -> None:
    page = open_page(browser, url, 390)
    expect(page.locator(".record-list .paper__authors").first).to_be_hidden()
    expect(page.locator(".record-list .paper__links").first).to_be_hidden()
    expect(page.locator(".paper__open").first).to_be_visible()
    desk = open_page(browser, url, 1440)
    expect(desk.locator(".paper__open").first).to_be_hidden()
    expect(desk.locator(".record-scrubber")).to_be_hidden()
