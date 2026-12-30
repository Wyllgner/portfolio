"""As seções do Início com projetos e posts de teste: nada rola de lado, o trilho acompanha a
leitura e a prateleira de projetos do celular rola sozinha."""

import shutil
import threading
from collections.abc import Iterator

import pytest
from blog_posts import add_posts
from playwright.sync_api import Browser, Page, expect, sync_playwright
from project_samples import add_projects
from test_pages import AXE, VIEWPORTS, _audit

from builder.build import CONTENT, build
from builder.load import load_site
from builder.serve import server

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    root = tmp_path_factory.mktemp("site")
    content = root / "content"
    shutil.copytree(CONTENT, content)
    shutil.rmtree(content / "projects", ignore_errors=True)
    shutil.rmtree(content / "posts", ignore_errors=True)
    add_projects(content, load_site(content).publications[0].key)
    add_posts(content)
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


def open_page(browser: Browser, url: str, width: int) -> Page:
    phone = width < 800
    context = browser.new_context(
        viewport={"width": width, "height": 844 if phone else 900},
        has_touch=phone,
        is_mobile=phone,
        reduced_motion="reduce",
    )
    page = context.new_page()
    page.goto(url, wait_until="networkidle")
    return page


@pytest.mark.parametrize("width", [1440, 1000, 850, 390, 320])
def test_nothing_scrolls_sideways(browser: Browser, base: str, width: int) -> None:
    page = open_page(browser, base, width)
    assert page.evaluate("document.documentElement.scrollWidth") == width


def test_rail_follows_the_reading(browser: Browser, base: str) -> None:
    page = open_page(browser, base, 1440)
    rail = page.locator(".rail")
    expect(rail).to_be_visible()
    expect(rail.locator("[aria-current]")).to_have_attribute("href", "#topo")
    page.evaluate("document.getElementById('blog').scrollIntoView()")
    expect(rail.locator("[aria-current]")).to_have_attribute("href", "#blog")
    rail.get_by_role("link", name="Trabalho").click()
    assert page.url.endswith("#trabalho")
    expect(rail.locator("[aria-current]")).to_have_attribute("href", "#trabalho")

    narrow = open_page(browser, base, 1100)
    expect(narrow.locator(".rail")).to_be_hidden()


def test_phone_shelf_scrolls_sideways(browser: Browser, base: str) -> None:
    page = open_page(browser, base, 390)
    shelf = page.locator(".work")
    sizes = shelf.evaluate("el => [el.scrollWidth, el.clientWidth]")
    assert sizes[0] > sizes[1]
    assert page.locator(".work-card").first.bounding_box()["width"] == 292
    expect(page.locator(".project-foot__links").first).to_be_hidden()
    expect(page.locator("#home-pubs-phone-title")).to_be_visible()
    expect(page.locator("#home-pubs-title")).to_be_hidden()


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_home_sections_pass_axe(browser: Browser, base: str, viewport: str) -> None:
    if not AXE.is_file():
        pytest.fail("falta o axe-core: rode make tools")
    problems = [
        f"{path or 'início'} ({viewport}): {problem}"
        for path in ("", "en/")
        for problem in _audit(browser, base + path, VIEWPORTS[viewport])
    ]
    assert not problems, "\n".join(problems)
