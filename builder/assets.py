"""Arquivos estáticos: CSS em camadas, JS, fontes, ícones e imagens, com hash para o cache.

CSS e JS vão juntos para a/<hash>/; fontes, ícones e imagens levam o hash no nome. O CSS de
static/css/pages/ não entra no site.css: cada página carrega só o seu.
"""

import hashlib
import json
import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path, PurePosixPath

from PIL import Image, ImageCms, ImageOps

from builder.load import ContentError

LAYERS = ("reset", "tokens", "base", "layout", "components", "pages", "utilities")
UNLAYERED = "fonts.css"
WIDTHS = (480, 720, 960, 1440)
WEBP_QUALITY = 80
# Página de artigo é só texto: com menos qualidade ela fica igual aos olhos e bem mais leve
PAGE_QUALITY = 60
JPEG_QUALITY = 82
SRGB = ImageCms.createProfile("sRGB")
CSS_URL = re.compile(r"""url\(\s*(['"]?)([^'")]+)\1\s*\)""")


def _own(path: Path) -> bool:
    return path.parent.name == "pages"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:10]


@dataclass(frozen=True)
class Variant:
    url: str
    width: int


@dataclass(frozen=True)
class Picture:
    width: int
    height: int
    webp: tuple[Variant, ...]
    jpeg: tuple[Variant, ...]

    def srcset(self, kind: str) -> str:
        return ", ".join(f"{v.url} {v.width}w" for v in getattr(self, kind))

    @property
    def fallback(self) -> Variant:
        return min(self.jpeg, key=lambda v: abs(v.width - 960))


class Assets:
    def __init__(self, static: Path, out: Path, base_path: str, cache: Path | None = None) -> None:
        self.static, self.out, self.base, self.cache = static, out, base_path, cache
        self.urls: dict[str, str] = {}
        self.pictures: dict[tuple[Path, int], Picture] = {}
        self.problems: list[str] = []

    def build(self) -> None:
        css = self._css()
        pages = self._page_css()
        js = sorted(
            p for p in (self.static / "js").rglob("*") if p.is_file() and not p.name.startswith(".")
        )
        bundle = hashlib.sha256(css.encode())
        for name, text in pages.items():
            bundle.update(name.encode() + text.encode())
        for path in js:
            bundle.update(path.relative_to(self.static).as_posix().encode() + path.read_bytes())
        folder = f"a/{bundle.hexdigest()[:10]}/"
        for name, text in {"css/site.css": css, **pages}.items():
            self._write(folder + name, text.encode())
            self.urls[name] = self.base + folder + name
        for path in js:
            name = path.relative_to(self.static).as_posix()
            self._write(folder + name, path.read_bytes())
            self.urls[name] = self.base + folder + name
        for license_file in (self.static / "fonts").glob("*.txt"):
            self._write(f"fonts/{license_file.name}", license_file.read_bytes())
        if self.problems:
            raise ContentError(self.problems)

    def page_css(self, page: str) -> str | None:
        """URL do CSS próprio de uma página (static/css/pages/<page>.css), se ela tiver um."""
        return self.urls.get(f"css/pages/{page}.css")

    def url(self, name: str) -> str:
        """URL final de um arquivo de static/, copiado com hash no nome na primeira vez."""
        if name not in self.urls:
            source = self.static / name
            if not source.resolve().is_relative_to(self.static.resolve()):
                raise ContentError([f"static/{name}: fora de static/"])
            if not source.is_file():
                raise ContentError([f"static/{name}: arquivo não existe"])
            data = source.read_bytes()
            path = PurePosixPath(name)
            hashed = path.with_name(f"{path.stem}.{digest(data)}{path.suffix}").as_posix()
            self._write(hashed, data)
            self.urls[name] = self.base + hashed
        return self.urls[name]

    def add(self, name: str, data: bytes) -> str:
        """Grava um arquivo gerado pelo build, com hash no nome, e devolve a URL."""
        path = PurePosixPath(name)
        hashed = path.with_name(f"{path.stem}.{digest(data)}{path.suffix}").as_posix()
        self._write(hashed, data)
        self.urls[name] = self.base + hashed
        return self.urls[name]

    def image(self, source: Path, quality: int = WEBP_QUALITY) -> Picture:
        if (source, quality) not in self.pictures:
            self.pictures[source, quality] = self._picture(source, quality)
        return self.pictures[source, quality]

    def _write(self, name: str, data: bytes) -> None:
        target = self.out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def _css_files(self) -> list[tuple[str | None, Path]]:
        folder = self.static / "css"
        files: list[tuple[str | None, Path]] = []
        if (folder / UNLAYERED).is_file():
            files.append((None, folder / UNLAYERED))
        for layer in LAYERS:
            if (folder / f"{layer}.css").is_file():
                files.append((layer, folder / f"{layer}.css"))
            files += [(layer, p) for p in sorted((folder / layer).glob("*.css"))]
        known = {path for _, path in files}
        for path in sorted(folder.rglob("*.css")):
            if path not in known:
                rel = path.relative_to(self.static).as_posix()
                self.problems.append(f"static/{rel}: fora das camadas ({', '.join(LAYERS)})")
        return files

    def _css(self) -> str:
        parts = [f"@layer {', '.join(LAYERS)};"]
        parts += [self._layered(layer, path) for layer, path in self._css_files() if not _own(path)]
        return "\n\n".join(parts) + "\n"

    def _page_css(self) -> dict[str, str]:
        """O CSS de cada página, na camada pages, que o site.css já pôs na ordem."""
        return {
            f"css/pages/{path.stem}.css": self._layered(layer, path) + "\n"
            for layer, path in self._css_files()
            if _own(path)
        }

    def _layered(self, layer: str | None, path: Path) -> str:
        rel = path.relative_to(self.static).as_posix()
        text = self._rewrite_urls(path.read_text(encoding="utf-8"), path, rel)
        if "@import" in text:
            self.problems.append(f"static/{rel}: @import não é permitido; crie outro arquivo")
        body = text.strip()
        return (
            f"/* {rel} */\n{body}"
            if layer is None
            else f"/* {rel} */\n@layer {layer} {{\n{body}\n}}"
        )

    def _rewrite_urls(self, text: str, path: Path, rel: str) -> str:
        def replace(match: re.Match[str]) -> str:
            target = match.group(2)
            if target.startswith(("data:", "#")):
                return match.group(0)
            resolved = (path.parent / target).resolve()
            if "://" in target or not resolved.is_relative_to(self.static.resolve()):
                self.problems.append(f"static/{rel}: url({target}) precisa apontar para static/")
                return match.group(0)
            if not resolved.is_file():
                self.problems.append(f"static/{rel}: url({target}) não existe")
                return match.group(0)
            return f'url("{self.url(resolved.relative_to(self.static.resolve()).as_posix())}")'

        return CSS_URL.sub(replace, text)

    def _picture(self, source: Path, quality: int) -> Picture:
        data = source.read_bytes()
        key = digest(data + json.dumps([WIDTHS, quality, JPEG_QUALITY]).encode())
        cached = self.cache / key if self.cache else None
        if cached and (cached / "meta.json").is_file():
            meta = json.loads((cached / "meta.json").read_text())
            files = {name: (cached / name).read_bytes() for name in meta["files"]}
        else:
            meta, files = _encode(data, quality)
            if cached:
                cached.mkdir(parents=True, exist_ok=True)
                for name, content in files.items():
                    (cached / name).write_bytes(content)
                (cached / "meta.json").write_text(json.dumps(meta))
        variants: dict[str, list[Variant]] = {"webp": [], "jpeg": []}
        for name, content in files.items():
            width, ext = name.split(".")
            hashed = f"img/{source.stem}-{width}.{digest(content)}.{ext}"
            self._write(hashed, content)
            variants["webp" if ext == "webp" else "jpeg"].append(
                Variant(self.base + hashed, int(width))
            )
        return Picture(
            meta["width"],
            meta["height"],
            tuple(sorted(variants["webp"], key=lambda v: v.width)),
            tuple(sorted(variants["jpeg"], key=lambda v: v.width)),
        )


def _to_srgb(image: Image.Image) -> Image.Image:
    mode = "RGBA" if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info else "RGB"
    icc = image.info.get("icc_profile")
    if icc and image.mode in ("RGB", "RGBA", "CMYK"):
        try:
            source = ImageCms.ImageCmsProfile(BytesIO(icc))
            out_mode = "RGBA" if image.mode == "RGBA" else "RGB"
            image = ImageCms.profileToProfile(image, source, SRGB, outputMode=out_mode) or image
        except ImageCms.PyCMSError:
            pass
    return image.convert(mode)


def _encode(data: bytes, quality: int) -> tuple[dict, dict[str, bytes]]:
    """Reencoda nas larguras de WIDTHS sem passar EXIF, GPS, XMP nem perfil de cor."""
    with Image.open(BytesIO(data)) as opened:
        image = _to_srgb(ImageOps.exif_transpose(opened))
    largest = min(image.width, WIDTHS[-1])
    widths = sorted({w for w in WIDTHS if w < image.width} | {largest})
    files: dict[str, bytes] = {}
    for width in widths:
        height = round(image.height * width / image.width)
        resized = image.resize((width, height), Image.Resampling.LANCZOS)
        webp = BytesIO()
        resized.save(webp, "WEBP", quality=quality, method=6)
        files[f"{width}.webp"] = webp.getvalue()
        if resized.mode == "RGBA":
            flat = Image.new("RGB", resized.size, "white")
            flat.paste(resized, mask=resized.getchannel("A"))
            resized = flat
        jpeg = BytesIO()
        resized.save(jpeg, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)
        files[f"{width}.jpg"] = jpeg.getvalue()
    meta = {
        "width": largest,
        "height": round(image.height * largest / image.width),
        "files": list(files),
    }
    return meta, files
