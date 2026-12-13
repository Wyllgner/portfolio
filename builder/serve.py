"""Servidor local: serve dist/ no mesmo base_path do site no ar e regenera quando algo muda.

Com PROTOTIPOS=<pasta dos protótipos>, serve também <base>_prototipos/ para a página /_kit/.
Mudanças no próprio código do gerador (builder/) pedem reiniciar o comando.
"""

import os
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from builder.build import CONTENT, DEFAULT_OUT, I18N, ROOT, TEMPLATES, build
from builder.load import load_site

WATCHED = (CONTENT, TEMPLATES, I18N, ROOT / "static")
PROTOTYPES_PREFIX = "_prototipos"
# Outro nome no Host é uma página de fora usando DNS rebinding para ler o que é servido aqui
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


def local_path(url_path: str, base: str, out: Path, prototypes: Path | None) -> Path:
    """Arquivo local de um endereço, sem sair de out/ nem da pasta dos protótipos."""
    rel = unquote(urlsplit(url_path).path).removeprefix(base)
    parts = [p for p in rel.split("/") if p not in ("", ".", "..") and "\\" not in p]
    if prototypes and parts[:1] == [PROTOTYPES_PREFIX]:
        return prototypes.joinpath(*parts[1:])
    return out.joinpath(*parts)


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args: object, base: str, prototypes: Path | None, **kwargs: object) -> None:
        self.base, self.prototypes = base, prototypes
        super().__init__(*args, **kwargs)

    def _refuse_other_hosts(self) -> bool:
        if urlsplit(f"//{self.headers.get('Host', '')}").hostname in LOCAL_HOSTS:
            return False
        super().send_error(403)
        return True

    def _redirect_outside_base(self) -> bool:
        """A raiz leva ao base_path; o resto fora dele dá 404, como no GitHub Pages."""
        if self.path.startswith(self.base):
            return False
        if self.path in ("/", self.base.rstrip("/")):
            self.send_response(302)
            self.send_header("Location", self.base)
            self.end_headers()
        else:
            self.send_error(404)
        return True

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        """Dentro do base_path, o que não existe recebe o 404.html, como no GitHub Pages."""
        page = Path(self.directory) / "404.html"
        if code != 404 or not self.path.startswith(self.base) or not page.is_file():
            super().send_error(code, message, explain)
            return
        body = page.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self) -> None:
        if not self._refuse_other_hosts() and not self._redirect_outside_base():
            super().do_GET()

    def do_HEAD(self) -> None:
        if not self._refuse_other_hosts() and not self._redirect_outside_base():
            super().do_HEAD()

    def translate_path(self, path: str) -> str:
        return str(local_path(path, self.base, Path(self.directory), self.prototypes))


class _QuietHandler(_Handler):
    def log_message(self, format: str, *args: object) -> None:
        pass


def _snapshot(dirs: tuple[Path, ...]) -> dict[Path, float]:
    return {f: f.stat().st_mtime for d in dirs if d.is_dir() for f in d.rglob("*") if f.is_file()}


def _watch(out_dir: Path, prototypes: Path | None, interval: float = 0.5) -> None:
    last = _snapshot(WATCHED)
    while True:
        time.sleep(interval)
        now = _snapshot(WATCHED)
        if now != last:
            last = now
            try:
                build(out_dir, dev=True, prototypes=prototypes)
                print("regenerado", flush=True)
            except Exception as error:  # o servidor continua; o erro aparece no terminal
                print(f"erro ao regenerar: {error}", flush=True)


def server(
    out_dir: Path, port: int, prototypes: Path | None = None, *, quiet: bool = False
) -> ThreadingHTTPServer:
    base = load_site(CONTENT).config.base_path
    handler_class = _QuietHandler if quiet else _Handler
    handler = partial(handler_class, base=base, prototypes=prototypes, directory=str(out_dir))
    return ThreadingHTTPServer(("127.0.0.1", port), handler)


def serve(out_dir: Path = DEFAULT_OUT, port: int = 8000) -> None:
    prototypes = (
        Path(os.environ["PROTOTIPOS"]).expanduser() if os.environ.get("PROTOTIPOS") else None
    )
    build(out_dir, dev=True, prototypes=prototypes)
    base = load_site(CONTENT).config.base_path
    threading.Thread(target=_watch, args=(out_dir, prototypes), daemon=True).start()
    with server(out_dir, port, prototypes) as httpd:
        print(f"http://127.0.0.1:{port}{base}  (Ctrl+C para parar)", flush=True)
        print(f"amostras: http://127.0.0.1:{port}{base}_kit/", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print()
