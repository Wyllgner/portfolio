"""Fotografa o cartão de compartilhamento (templates/og-card.html) em static/img/og-<idioma>.jpg.

Uso: make og  (precisa do Chromium do make tools). Rode de novo quando mudar o nome, o cargo,
a cidade, o título do Início ou a foto.
"""

import io
import tempfile
import threading
from datetime import date
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

from builder.assets import Assets
from builder.build import CONTENT, I18N, STATIC, TEMPLATES
from builder.derive import derive
from builder.i18n import load_i18n
from builder.load import load_site
from builder.models import LANGS
from builder.render import Renderer
from builder.routes import site_routes
from builder.serve import server

SIZE = (1200, 630)


def main() -> None:
    site = load_site(CONTENT)
    address = site.config.url.split("://", 1)[1].rstrip("/")
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder)
        assets = Assets(STATIC, out, site.config.base_path)
        assets.build()
        routes = site_routes(site)
        renderer = Renderer(
            TEMPLATES, site, derive(site, date.today()), load_i18n(I18N), routes, assets
        )
        card = renderer.env.get_template("og-card.html")
        for lang in LANGS:
            home = next(r for r in routes if r.key == "home" and r.lang == lang)
            html = card.render(renderer.context(home) | {"p": site.profile, "address": address})
            (out / f"og-{lang}.html").write_text(html, encoding="utf-8")

        httpd = server(out, 0, quiet=True)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        origin = f"http://127.0.0.1:{httpd.server_address[1]}{site.config.base_path}"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": SIZE[0], "height": SIZE[1]})
            for lang in LANGS:
                page.goto(f"{origin}og-{lang}.html", wait_until="networkidle")
                page.evaluate("document.fonts.ready")
                shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
                target = STATIC / "img" / f"og-{lang}.jpg"
                shot.save(target, "JPEG", quality=85, optimize=True, progressive=True)
                print(f"{target.relative_to(STATIC.parent)}: {target.stat().st_size // 1024} KB")
            browser.close()
        httpd.shutdown()


if __name__ == "__main__":
    main()
