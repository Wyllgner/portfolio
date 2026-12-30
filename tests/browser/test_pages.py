"""No navegador (seção 6 do plano): axe sem violações e console sem erro, em 390 e 1440 px.

Rode com `make check` ou `uv run pytest -m browser`; precisa de `make tools` antes.
"""

import json
import threading
from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, sync_playwright

from builder.build import CONTENT, ROOT, build
from builder.check import page_urls
from builder.load import load_site
from builder.serve import server

pytestmark = pytest.mark.browser

AXE = ROOT / "tools" / "checks" / "node_modules" / "axe-core" / "axe.min.js"
VIEWPORTS = {"celular": (390, 844), "desktop": (1440, 900)}
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[str, list[str]]]:
    out = tmp_path_factory.mktemp("site") / "dist"
    build(out)
    pages = page_urls(out, load_site(CONTENT).config.base_path)
    httpd = server(out, 0, quiet=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}", pages
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    if not AXE.is_file():
        pytest.fail("falta o axe-core: rode make tools")
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


def _audit(
    browser: Browser, url: str, size: tuple[int, int], *, missing: bool = False
) -> list[str]:
    """missing: o endereço não existe e a resposta é a 404; só ela pode falhar."""
    context = browser.new_context(viewport={"width": size[0], "height": size[1]})
    context.add_init_script(path=AXE)
    page = context.new_page()
    errors: list[str] = []
    page.on(
        "console", lambda message: errors.append(message.text) if message.type == "error" else None
    )
    page.on("pageerror", lambda error: errors.append(str(error)))
    failed: list[str] = []
    page.on(
        "response",
        lambda r: (
            failed.append(f"{r.status} {r.url}") if r.status >= 400 and r.url != url else None
        ),
    )
    response = page.goto(url, wait_until="networkidle")
    if missing:
        assert response and response.status == 404, url
        errors = [e for e in errors if not e.startswith("Failed to load resource")]
    # A entrada do Início anima a opacidade; o contraste vale para o estado final.
    page.evaluate(
        "Promise.all(document.getAnimations().filter((a) => a.playState === 'running')"
        ".map((a) => a.finished))"
    )
    result = page.evaluate(
        f"axe.run(document, {{runOnly: {{type: 'tag', values: {json.dumps(AXE_TAGS)}}}}})"
    )
    context.close()
    problems = [f"console: {error}" for error in errors] + [f"resposta: {f}" for f in failed]
    for violation in result["violations"]:
        targets = ", ".join(" ".join(node["target"]) for node in violation["nodes"][:3])
        problems.append(
            f"{violation['id']} ({violation['impact']}): {violation['help']} → {targets}"
        )
    return problems


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_pages_pass_axe_without_console_errors(
    site: tuple[str, list[str]], browser: Browser, viewport: str
) -> None:
    origin, pages = site
    problems = [
        f"{path} ({viewport}): {problem}"
        for path in pages
        for problem in _audit(browser, origin + path, VIEWPORTS[viewport])
    ]
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_not_found_passes_axe_in_both_languages(
    site: tuple[str, list[str]], browser: Browser, viewport: str
) -> None:
    origin, _ = site
    base = load_site(CONTENT).config.base_path
    problems = [
        f"{path} ({viewport}): {problem}"
        for path in ("nada/por/aqui/", "en/nothing/here/")
        for problem in _audit(browser, origin + base + path, VIEWPORTS[viewport], missing=True)
    ]
    assert not problems, "\n".join(problems)
