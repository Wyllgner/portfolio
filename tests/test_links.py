import json
import threading
from collections.abc import Iterator
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from scripts import links
from scripts.links import BLOCKED, BROKEN, OK, UNSTABLE, Link, check, classify, collect, markdown

SITE = "https://exemplo.github.io/portfolio/"


class _Handler(BaseHTTPRequestHandler):
    """/ok 200, /sumiu 404, /mudou 301 para /ok, /sem-head 405 no HEAD e 200 no GET,
    /robo 403, /quebrado 500."""

    def _answer(self) -> None:
        if self.path == "/mudou":
            self.send_response(301)
            self.send_header("Location", "/ok")
        elif self.path == "/sem-head":
            self.send_response(405 if self.command == "HEAD" else 200)
        else:
            codes = {"/ok": 200, "/sumiu": 404, "/robo": 403, "/quebrado": 500}
            self.send_response(codes.get(self.path, 404))
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_HEAD = do_GET = _answer

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture(scope="module")
def origin() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture(autouse=True)
def no_pause(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(links, "RETRY_PAUSE", 0)


def test_collect_keeps_only_links_out_of_the_site(tmp_path: Path) -> None:
    (tmp_path / "en").mkdir()
    (tmp_path / "index.html").write_text(
        '<a href="https://doi.org/10.1/x">artigo</a> <a href="/portfolio/en/">EN</a>'
        f'<a href="{SITE}trajetoria/">próprio</a> <a href="mailto:a@b.c">e-mail</a>'
        '<link rel="canonical" href="https://outro.com/">',
        encoding="utf-8",
    )
    (tmp_path / "en" / "index.html").write_text(
        '<a href="https://doi.org/10.1/x">paper</a> <a href="https://github.com/x">code</a>',
        encoding="utf-8",
    )
    (tmp_path / "404.html").write_text('<a href="https://github.com/x">x</a>', encoding="utf-8")
    found = collect(tmp_path, SITE)
    assert list(found) == ["https://github.com/x", "https://doi.org/10.1/x"]
    assert found["https://doi.org/10.1/x"].pages == ["/portfolio/", "/portfolio/en/"]
    assert found["https://github.com/x"].pages == ["/portfolio/404.html", "/portfolio/en/"]


@pytest.mark.parametrize(
    ("status", "reason", "kind"),
    [
        (200, "", OK),
        (301, "", OK),
        (404, "Not Found", BROKEN),
        (410, "Gone", BROKEN),
        (400, "Bad Request", BROKEN),
        (403, "Forbidden", BLOCKED),
        (429, "Too Many Requests", BLOCKED),
        (999, "", BLOCKED),
        (503, "Service Unavailable", UNSTABLE),
        (None, "domínio não encontrado", BROKEN),
        (None, "sem resposta em 20 s", UNSTABLE),
    ],
)
def test_classify(status: int | None, reason: str, kind: str) -> None:
    assert classify(status, reason) == kind


@pytest.mark.parametrize(
    ("path", "kind", "status"),
    [
        ("/ok", OK, 200),
        ("/mudou", OK, 200),
        ("/sem-head", OK, 200),
        ("/sumiu", BROKEN, 404),
        ("/robo", BLOCKED, 403),
        ("/quebrado", UNSTABLE, 500),
    ],
)
def test_check_against_a_server(origin: str, path: str, kind: str, status: int) -> None:
    link = check(Link(origin + path))
    assert (link.kind, link.status) == (kind, status)


def test_unknown_domain_is_broken() -> None:
    link = check(Link("https://nao-existe.invalid/"))
    assert (link.kind, link.status, link.reason) == (BROKEN, None, "domínio não encontrado")


def test_markdown_groups_by_kind_and_shortens_the_pages() -> None:
    pages = ["/portfolio/", "/portfolio/en/", "/portfolio/trajetoria/", "/portfolio/en/path/"]
    report = markdown(
        [
            Link("https://doi.org/10.1/x", pages, BROKEN, 404, "Not Found"),
            Link("https://www.linkedin.com/in/x", ["/portfolio/"], BLOCKED, 999, ""),
            Link("https://github.com/x", ["/portfolio/"], OK, 200, ""),
        ],
        9,
        date(2026, 12, 14),
    )
    assert "Conferidos em 14/12/2026: 3 links em 9 páginas; 1 funcionando." in report
    assert "### Quebrados: 1" in report
    assert (
        "| https://doi.org/10.1/x | `404 Not Found` | `/portfolio/`, `/portfolio/en/`, "
        "`/portfolio/trajetoria/` e mais 1 |" in report
    )
    assert "| https://www.linkedin.com/in/x | `999` | `/portfolio/` |" in report
    assert "### Instáveis" not in report
    assert "fecha sozinha" in report


def test_markdown_keeps_the_server_reason_as_code() -> None:
    reason = "@octocat ![x](https://mal.example/x.png) | `a`\n<b>"
    link = Link("https://doi.org/10.1/x?a|b", ["/portfolio/"], BROKEN, 404, reason)
    report = markdown([link], 1, date(2026, 12, 14))
    assert (
        "| https://doi.org/10.1/x?a%7Cb | `404 @octocat ![x](https://mal.example/x.png) \\| 'a' "
        "<b>` | `/portfolio/` |" in report
    )


def test_markdown_without_problems_has_no_tables() -> None:
    report = markdown([Link("https://github.com/x", ["/"], OK, 200)], 1, date(2026, 12, 14))
    assert "|" not in report
    assert "fecha sozinha" not in report


def test_main_writes_markdown_and_json(origin: str, tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text(
        f'<a href="{origin}/ok">a</a><a href="{origin}/sumiu">b</a>', encoding="utf-8"
    )
    md, js = tmp_path / "links.md", tmp_path / "links.json"
    assert links.main([str(dist), "--markdown", str(md), "--json", str(js), "--site", SITE]) == 0
    data = json.loads(js.read_text(encoding="utf-8"))
    assert data["checked"] == 2
    assert [link["url"] for link in data["broken"]] == [f"{origin}/sumiu"]
    assert data["unstable"] == data["blocked"] == []
    assert "### Quebrados: 1" in md.read_text(encoding="utf-8")
