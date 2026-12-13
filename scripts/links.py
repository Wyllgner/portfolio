"""Relatório dos links externos: confere se cada link do site para fora ainda responde.

Uso: python -m scripts.links dist [--markdown links.md] [--json links.json] [--site url]
Roda toda segunda no workflow links, que abre (ou atualiza) uma issue quando algum link quebra
e a fecha quando todos voltam a responder. Sai sempre com 0: o relatório é aviso, não bloqueio.
"""

import argparse
import json
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from builder.build import CONTENT
from builder.load import load_site

OK, BROKEN, UNSTABLE, BLOCKED = "ok", "quebrado", "instável", "bloqueado"
AGENT = "Mozilla/5.0 (compatible; link-check)"
TIMEOUT = 20
RETRY_PAUSE = 10.0
WORKERS = 4
# Respostas de quem recusa robôs: o link pode estar bom, só não dá para conferir daqui
REFUSED = {401, 403, 429, 999}
JSON_KEYS = {"broken": BROKEN, "unstable": UNSTABLE, "blocked": BLOCKED}
TITLES = {
    BROKEN: "Quebrados",
    UNSTABLE: "Instáveis (erro do servidor ou sem resposta; podem voltar sozinhos)",
    BLOCKED: "Não deu para conferir (o site recusa robôs; confira no navegador)",
}


@dataclass
class Link:
    url: str
    pages: list[str] = field(default_factory=list)
    kind: str = OK
    status: int | None = None
    reason: str = ""


class _Anchors(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        href = dict(attrs).get("href")
        if tag == "a" and href and href.startswith(("http://", "https://")):
            self.hrefs.append(href)


def collect(dist: Path, site_url: str) -> dict[str, Link]:
    """Os links para fora do site, cada um com as páginas onde aparece."""
    base = urlsplit(site_url).path or "/"
    links: dict[str, Link] = {}
    for page in sorted(dist.rglob("*.html")):
        parser = _Anchors()
        parser.feed(page.read_text(encoding="utf-8"))
        rel = page.relative_to(dist)
        path = rel.parent.as_posix() + "/" if rel.name == "index.html" else rel.as_posix()
        where = base + ("" if path == "./" else path)
        for href in parser.hrefs:
            if href.startswith(site_url):
                continue
            link = links.setdefault(href, Link(href))
            if where not in link.pages:
                link.pages.append(where)
    for link in links.values():
        link.pages.sort()
    return links


def classify(status: int | None, reason: str) -> str:
    if status is None:
        return BROKEN if reason == "domínio não encontrado" else UNSTABLE
    if status < 400:
        return OK
    if status in REFUSED:
        return BLOCKED
    if status >= 500:
        return UNSTABLE
    return BROKEN


def fetch(url: str, method: str) -> tuple[int | None, str]:
    headers = {"User-Agent": AGENT, "Accept": "text/html,*/*;q=0.8"}
    try:
        with urlopen(Request(url, method=method, headers=headers), timeout=TIMEOUT) as answer:
            return answer.status, ""
    except HTTPError as error:
        reason = str(error.reason)
        return error.code, "" if reason == "<none>" else reason
    except URLError as error:
        if isinstance(error.reason, socket.gaierror):
            return None, "domínio não encontrado"
        return None, str(error.reason)
    except TimeoutError:
        return None, f"sem resposta em {TIMEOUT} s"
    except OSError as error:
        return None, str(error) or type(error).__name__


def check(link: Link) -> Link:
    """HEAD primeiro; se falhar, GET (há servidor que não aceita HEAD). Instável tenta de novo."""
    status, reason = fetch(link.url, "HEAD")
    if status is None or status >= 400:
        status, reason = fetch(link.url, "GET")
    if classify(status, reason) == UNSTABLE:
        time.sleep(RETRY_PAUSE)
        status, reason = fetch(link.url, "GET")
    link.status, link.reason, link.kind = status, reason, classify(status, reason)
    return link


def answer(link: Link) -> str:
    if link.status is None:
        return link.reason
    return f"{link.status} {link.reason}".strip()


def _code(text: str) -> str:
    """O motivo vem do servidor do link: num trecho de código não vira link, imagem nem @menção."""
    printable = "".join(c if c.isprintable() else " " for c in text)
    clean = " ".join(printable.replace("`", "'").split())[:120].replace("|", "\\|")
    return f"`{clean}`" if clean else ""


def markdown(links: list[Link], pages: int, today: date) -> str:
    by_kind = {kind: [link for link in links if link.kind == kind] for kind in TITLES}
    ok = sum(link.kind == OK for link in links)
    lines = [
        "## Links externos",
        "",
        f"Conferidos em {today:%d/%m/%Y}: {len(links)} links em {pages} páginas; {ok} funcionando.",
    ]
    for kind, title in TITLES.items():
        if not by_kind[kind]:
            continue
        lines += ["", f"### {title}: {len(by_kind[kind])}", "", "| Link | Resposta | Onde |"]
        lines.append("|---|---|---|")
        for link in by_kind[kind]:
            where = ", ".join(f"`{p}`" for p in link.pages[:3])
            if len(link.pages) > 3:
                where += f" e mais {len(link.pages) - 3}"
            url = link.url.replace("|", "%7C")
            lines.append(f"| {url} | {_code(answer(link))} | {where} |")
    if by_kind[BROKEN]:
        lines += [
            "",
            "Corrija o link em `content/` (ou no template) e abra um PR; esta issue fecha "
            "sozinha na próxima conferência em que todos responderem.",
        ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m scripts.links")
    parser.add_argument("dist", type=Path)
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--site", help="endereço do site; o padrão é o do content/site.yaml")
    args = parser.parse_args(argv)
    site_url = args.site or load_site(CONTENT).config.url
    found = collect(args.dist, site_url)
    with ThreadPoolExecutor(WORKERS) as pool:
        links = sorted(pool.map(check, found.values()), key=lambda link: link.url)
    report = markdown(links, len(list(args.dist.rglob("*.html"))), date.today())
    if args.markdown:
        args.markdown.write_text(report, encoding="utf-8")
    if args.json:
        data = {"checked": len(links)} | {
            key: [asdict(link) for link in links if link.kind == kind]
            for key, kind in JSON_KEYS.items()
        }
        args.json.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    sys.stdout.write(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
