"""Servidor local: serve dist/ no mesmo base_path do site no ar e regenera quando algo muda.

Mudanças no próprio código do gerador (builder/) pedem reiniciar o comando.
"""

import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from builder.build import CONTENT, DEFAULT_OUT, I18N, ROOT, TEMPLATES, build
from builder.load import load_site

WATCHED = (CONTENT, TEMPLATES, I18N, ROOT / "static")


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args: object, base: str, **kwargs: object) -> None:
        self.base = base
        super().__init__(*args, **kwargs)

    def _redirect_outside_base(self) -> bool:
        if self.path.startswith(self.base):
            return False
        self.send_response(302)
        self.send_header("Location", self.base)
        self.end_headers()
        return True

    def do_GET(self) -> None:
        if not self._redirect_outside_base():
            super().do_GET()

    def do_HEAD(self) -> None:
        if not self._redirect_outside_base():
            super().do_HEAD()

    def translate_path(self, path: str) -> str:
        return super().translate_path("/" + path.removeprefix(self.base))


def _snapshot(dirs: tuple[Path, ...]) -> dict[Path, float]:
    return {f: f.stat().st_mtime for d in dirs if d.is_dir() for f in d.rglob("*") if f.is_file()}


def _watch(out_dir: Path, interval: float = 0.5) -> None:
    last = _snapshot(WATCHED)
    while True:
        time.sleep(interval)
        now = _snapshot(WATCHED)
        if now != last:
            last = now
            try:
                build(out_dir)
                print("regenerado", flush=True)
            except Exception as error:  # o servidor continua; o erro aparece no terminal
                print(f"erro ao regenerar: {error}", flush=True)


def serve(out_dir: Path = DEFAULT_OUT, port: int = 8000) -> None:
    build(out_dir)
    base = load_site(CONTENT).config.base_path
    threading.Thread(target=_watch, args=(out_dir,), daemon=True).start()
    handler = partial(_Handler, base=base, directory=str(out_dir))
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"http://127.0.0.1:{port}{base}  (Ctrl+C para parar)", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print()
