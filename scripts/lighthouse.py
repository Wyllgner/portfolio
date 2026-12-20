"""Lighthouse em cada página do dist/, no celular e no desktop, com o orçamento do plano (seção 6).

Uso: uv run python -m scripts.lighthouse [parte/total]  (depois de make build e make tools)
Com 2/3, mede só o segundo terço das páginas: o CI roda as partes ao mesmo tempo.
"""

import os
import shutil
import subprocess
import sys
import threading

from builder.build import CONTENT, DEFAULT_OUT, ROOT
from builder.check import page_urls
from builder.load import load_site
from builder.serve import server

TOOLS = ROOT / "tools" / "checks"
LHCI = TOOLS / "node_modules" / ".bin" / "lhci"
CONFIG = TOOLS / "lighthouserc.json"
RESULTS = ROOT / ".lighthouseci"
# No celular a nota de desempenho oscila no runner: vale a mediana de três rodadas
PRESETS = {"celular": ["--collect.numberOfRuns=3"], "desktop": ["--settings.preset=desktop"]}


def _chrome() -> dict[str, str]:
    env = dict(os.environ)
    if "CHROME_PATH" not in env and not shutil.which("google-chrome"):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            env["CHROME_PATH"] = playwright.chromium.executable_path
    return env


def share(urls: list[str], part: str) -> list[str]:
    """As páginas da parte pedida; juntas, as partes cobrem todas, sem repetir."""
    number, total = (int(n) for n in part.split("/"))
    if not 1 <= number <= total:
        raise ValueError(f"parte {part} não existe")
    return urls[number - 1 :: total]


def main(part: str = "1/1") -> int:
    if not LHCI.is_file():
        print("falta o Lighthouse CI: rode make tools", file=sys.stderr)
        return 1
    base = load_site(CONTENT).config.base_path
    httpd = server(DEFAULT_OUT, 0, quiet=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{httpd.server_address[1]}"
    urls = share([origin + path for path in page_urls(DEFAULT_OUT, base)], part)
    env = _chrome()
    failed = False
    for name, flags in PRESETS.items():
        print(f"Lighthouse ({name}): {len(urls)} página(s)", flush=True)
        shutil.rmtree(RESULTS, ignore_errors=True)
        collect = [
            str(LHCI),
            "collect",
            f"--config={CONFIG}",
            *flags,
            *(f"--url={u}" for u in urls),
        ]
        steps = (collect, [str(LHCI), "assert", f"--config={CONFIG}"])
        for step in steps:
            if subprocess.run(step, cwd=ROOT, env=env, check=False).returncode:
                failed = True
                break
    httpd.shutdown()
    httpd.server_close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
