"""Servidor local: gera o site, serve em 127.0.0.1 e regenera quando o conteúdo muda.

Mudanças no próprio código do gerador (builder/) pedem reiniciar o comando.
"""

import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from builder.build import DEFAULT_OUT, ROOT, build

WATCHED = ("content", "templates", "static", "i18n")


def _snapshot(dirs: list[Path]) -> dict[Path, float]:
    return {f: f.stat().st_mtime for d in dirs if d.is_dir() for f in d.rglob("*") if f.is_file()}


def _watch(dirs: list[Path], out_dir: Path, interval: float = 0.5) -> None:
    last = _snapshot(dirs)
    while True:
        time.sleep(interval)
        now = _snapshot(dirs)
        if now != last:
            last = now
            try:
                build(out_dir)
                print("regenerado", flush=True)
            except Exception as error:  # o servidor continua; o erro aparece no terminal
                print(f"erro ao regenerar: {error}", flush=True)


def serve(out_dir: Path = DEFAULT_OUT, port: int = 8000) -> None:
    build(out_dir)
    dirs = [ROOT / name for name in WATCHED]
    threading.Thread(target=_watch, args=(dirs, out_dir), daemon=True).start()
    handler = partial(SimpleHTTPRequestHandler, directory=str(out_dir))
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"http://127.0.0.1:{port}/  (Ctrl+C para parar)", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print()
