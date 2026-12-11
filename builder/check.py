"""Checagens do site gerado (seção 6 do plano): links, âncoras, orçamento e dados de exemplo."""

import gzip
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

CSS_BUDGET = 30 * 1024
JS_BUDGET = 15 * 1024
HERO_IMAGE_BUDGET = 200 * 1024
SAMPLE_DATA = ("Alex Moura", "alexmoura.example", "10.5555/")
TEXT_SUFFIXES = {".html", ".css", ".js", ".svg", ".xml", ".json", ".txt"}


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.stylesheets: list[str] = []
        self.scripts: list[str] = []
        self.behaviors: set[str] = set()
        self.hero_images: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        if "id" in a:
            self.ids.add(a["id"])
        self.links += [a[k] for k in ("href", "src") if a.get(k)]
        if a.get("srcset"):
            candidates = [c.split()[0] for c in a["srcset"].split(",") if c.strip()]
            self.links += candidates
            if a.get("fetchpriority") == "high":
                self.hero_images += candidates
        if tag == "link" and a.get("rel") == "stylesheet":
            self.stylesheets.append(a["href"])
        if tag == "script" and a.get("src"):
            self.scripts.append(a["src"])
        if a.get("data-behavior"):
            self.behaviors.update(a["data-behavior"].split())
        if tag == "img" and a.get("fetchpriority") == "high" and a.get("src"):
            self.hero_images.append(a["src"])


def _parse(path: Path) -> _Page:
    page = _Page()
    page.feed(path.read_text(encoding="utf-8"))
    return page


def _gzip_size(path: Path) -> int:
    return len(gzip.compress(path.read_bytes(), mtime=0))


class _Site:
    def __init__(self, dist: Path, url: str) -> None:
        self.dist, self.url, self.base = dist, url, urlsplit(url).path
        self.pages: dict[Path, _Page] = {}
        self.problems: list[str] = []

    def page(self, path: Path) -> _Page:
        if path not in self.pages:
            self.pages[path] = _parse(path)
        return self.pages[path]

    def file(self, url: str) -> Path | None:
        path = unquote(urlsplit(url).path)
        if not path.startswith(self.base):
            return None
        target = self.dist / path.removeprefix(self.base)
        return target / "index.html" if path.endswith("/") else target

    def check_page(self, path: Path) -> None:
        rel = path.relative_to(self.dist).as_posix()
        info = self.page(path)
        for link in info.links:
            if link.startswith(self.url):
                link = self.base + link.removeprefix(self.url)
            elif "://" in link or link.startswith(("mailto:", "tel:", "data:")):
                continue
            target_url, _, fragment = link.partition("#")
            target = path if not target_url else self.file(target_url)
            if target is None:
                self.problems.append(f"{rel}: {link} não começa com {self.base}")
            elif not target.is_file():
                self.problems.append(f"{rel}: link quebrado {link}")
            elif fragment and target.suffix == ".html" and fragment not in self.page(target).ids:
                where = f"em {target_url}" if target_url else "na página"
                self.problems.append(f"{rel}: a âncora #{fragment} não existe {where}")
        self.check_budget(rel, info)

    def check_budget(self, rel: str, info: _Page) -> None:
        css = sum(_gzip_size(f) for f in map(self.file, info.stylesheets) if f and f.is_file())
        if css > CSS_BUDGET:
            self.problems.append(f"{rel}: CSS com {css // 1024} KB (gzip), acima de 30 KB")
        js_files = [f for f in map(self.file, info.scripts) if f and f.is_file()]
        for main in js_files[:1]:
            js_files += [main.parent / "behaviors" / f"{name}.js" for name in info.behaviors]
        js = sum(_gzip_size(f) for f in js_files if f.is_file())
        if js > JS_BUDGET:
            self.problems.append(f"{rel}: JS com {js // 1024} KB (gzip), acima de 15 KB")
        for image in map(self.file, info.hero_images):
            if image and image.is_file() and image.stat().st_size > HERO_IMAGE_BUDGET:
                kb = image.stat().st_size // 1024
                self.problems.append(
                    f"{rel}: imagem principal {image.name} com {kb} KB, acima de 200 KB"
                )


def page_urls(dist: Path, base: str) -> list[str]:
    """O caminho público de cada página do dist/."""
    return sorted(
        base + "".join(f"{part}/" for part in page.parent.relative_to(dist).parts)
        for page in dist.rglob("index.html")
    )


def check_site(dist: Path, url: str) -> list[str]:
    """Problemas do dist/; links para a própria url (canonical, hreflang) contam como internos."""
    site = _Site(dist, url)
    for page in sorted(dist.rglob("*.html")):
        site.check_page(page)
    return site.problems


def sample_data(root: Path) -> list[str]:
    """Dados de exemplo dos protótipos que nunca podem chegar ao ar."""
    problems = []
    for path in sorted(root.rglob("*")):
        if path.suffix in TEXT_SUFFIXES and path.is_file():
            text = path.read_text(encoding="utf-8", errors="ignore")
            rel = path.relative_to(root).as_posix()
            problems += [
                f"{rel}: dado de exemplo {sample!r}" for sample in SAMPLE_DATA if sample in text
            ]
    return problems
