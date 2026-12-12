"""Trajetória no navegador: o mapa leva ao currículo e o índice acompanha a leitura."""

import re
import threading
from collections.abc import Callable, Iterator
from urllib.parse import urljoin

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
    yield f"http://127.0.0.1:{httpd.server_address[1]}{base}trajetoria/"
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


def open_path(browser: Browser, url: str, width: int, **options: object) -> Page:
    context = browser.new_context(viewport={"width": width, "height": 844}, **options)
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url, wait_until="networkidle")
    page.errors = errors  # type: ignore[attr-defined]
    return page


LANDED = re.compile(r"\bis-landed\b")


def settle(page: Page, check: Callable[[], bool], timeout: int = 2000) -> None:
    for _ in range(timeout // 50):
        if check():
            return
        page.wait_for_timeout(50)
    raise AssertionError("não aconteceu a tempo")


def first_period(page: Page) -> tuple[str, str]:
    href = page.locator(".career-map__seg").first.get_attribute("href") or ""
    return href, href[1:]


@pytest.mark.parametrize("width", [390, 1440])
def test_period_lands_its_entry(browser: Browser, url: str, width: int) -> None:
    page = open_path(browser, url, width)
    href, anchor = first_period(page)
    entry = page.locator(f"#{anchor}")
    landed: list[bool] = []
    page.expose_function("seen", lambda flag: landed.append(flag))
    page.evaluate(
        """(id) => new MutationObserver(() => seen(document.getElementById(id)
          .classList.contains('is-landed'))).observe(document.getElementById(id),
          {attributes: true, attributeFilter: ['class']})""",
        anchor,
    )
    page.locator(f'.career-map__seg[href="{href}"]').click()

    expect(entry).to_be_focused()
    assert page.evaluate("location.hash") == href
    settle(page, lambda: len(landed) >= 2)
    assert landed[:2] == [True, False], "acende e logo começa a apagar"
    box = entry.bounding_box()
    assert box is not None
    assert box["y"] >= 100, "fica abaixo das barras"
    assert box["y"] + box["height"] <= 844
    assert page.errors == []  # type: ignore[attr-defined]


def test_reduced_motion_holds_the_tint(browser: Browser, url: str) -> None:
    page = open_path(browser, url, 1440, reduced_motion="reduce")
    href, anchor = first_period(page)
    page.locator(f'.career-map__seg[href="{href}"]').click()
    entry = page.locator(f"#{anchor}")
    expect(entry).to_have_class(LANDED)
    page.wait_for_timeout(600)
    expect(entry).to_have_class(LANDED)
    expect(entry).not_to_have_class(LANDED, timeout=2000)
    expect(entry).to_be_focused()


@pytest.mark.parametrize("width", [390, 820, 1440])
def test_index_follows_the_reading(browser: Browser, url: str, width: int) -> None:
    page = open_path(browser, url, width)
    current = page.locator(".cv-index [aria-current]")
    expect(current).to_have_text("Experiência")
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    expect(current).to_have_text("Contato")
    page.locator("#formacao").evaluate("(el) => window.scrollTo(0, el.offsetTop)")
    expect(current).to_have_text("Formação")
    if width >= 900:
        top = """(s) => Math.round(document.querySelector(s).getBoundingClientRect().top)"""
        settle(
            page,
            lambda: (
                page.evaluate(top, ".cv-index__pill")
                == page.evaluate(top, ".cv-index [aria-current]")
            ),
        )


def test_narrow_map_opens_at_today(browser: Browser, url: str) -> None:
    page = open_path(browser, url, 390)
    left, room = page.evaluate(
        """() => { const s = document.querySelector('.career-map__scroll');
          return [s.scrollLeft, s.scrollWidth - s.clientWidth]; }"""
    )
    assert room > 0
    assert abs(left - room) <= 1


@pytest.mark.parametrize(
    ("width", "shown", "hidden"),
    [(1440, ".cv-download", ".cv-download-group"), (390, ".cv-download-group", ".cv-download")],
)
def test_one_download_block_per_layout(
    browser: Browser, url: str, width: int, shown: str, hidden: str
) -> None:
    page = open_path(browser, url, width)
    expect(page.locator(shown)).to_be_visible()
    expect(page.locator(hidden)).to_be_hidden()
    for link in page.locator(f"{shown} a[download]").all():
        response = page.request.get(urljoin(url, link.get_attribute("href") or ""))
        assert response.ok
        assert response.headers["content-type"] == "application/pdf"
