"""Cartões de compartilhamento (1200 por 630 px), desenhados no build com as fontes do site.

O "portrait" é o do Início e das seções: nome, cargo e cidade, um título grande e a foto à
direita. O "entry" é o de posts e projetos: foto pequena ao lado do nome e o título na largura
toda, encolhendo até caber. As medidas seguem o CSS: font-size, line-height e letter-spacing.
"""

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from io import BytesIO
from pathlib import Path
from typing import Literal

from PIL import Image, ImageDraw, ImageFont, ImageOps

from builder.load import ContentError

SIZE = (1200, 630)
PAD = 56
JPEG_QUALITY = 85
SUPERSAMPLE = 4
# Larguras medidas num tamanho 16 vezes maior: o FreeType arredonda o avanço de cada letra
# para o pixel inteiro, e o navegador não.
MEASURE = 16
FACE = re.compile(r"@font-face\s*{(.*?)}", re.S)
# Os cartões já desenhados neste processo (o make dev regera o site a cada arquivo salvo)
_DRAWN: dict[str, bytes] = {}


@dataclass(frozen=True)
class Card:
    kind: Literal["portrait", "entry"]
    title: str
    eyebrow: str = ""


@dataclass(frozen=True)
class Frame:
    """O que todo cartão traz: quem é, onde está o site e a foto; um por idioma."""

    name: str
    role: str
    address: str
    photo: Path


@dataclass(frozen=True)
class Style:
    family: str
    size: float
    weight: int
    line: float  # line-height, em múltiplos do tamanho
    tracking: float  # letter-spacing, em em
    color: str


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    width: float


def unicode_ranges(fonts_css: Path) -> dict[str, list[tuple[str, list[range]]]]:
    """Os arquivos de cada família, na ordem do fonts.css, com os caracteres que cobrem."""
    families: dict[str, list[tuple[str, list[range]]]] = {}
    for block in FACE.findall(fonts_css.read_text(encoding="utf-8")):
        if "font-style: italic" in block:
            continue
        family = re.search(r'font-family:\s*"([^"]+)"', block)
        src = re.search(r'url\("\.\./fonts/([^"]+)"\)', block)
        covered = re.search(r"unicode-range:\s*([^;]+);", block)
        if not (family and src and covered):
            continue
        spans = []
        for part in covered[1].split(","):
            first, _, last = part.strip().removeprefix("U+").partition("-")
            spans.append(range(int(first, 16), int(last or first, 16) + 1))
        families.setdefault(family[1], []).append((src[1], spans))
    return families


class Cards:
    """Desenha os cartões; com cache, guarda cada um pelo hash do que entra nele."""

    def __init__(self, static: Path, colors: dict[str, str], cache: Path | None = None) -> None:
        self.fonts = static / "fonts"
        self.families = unicode_ranges(static / "css" / "fonts.css")
        self.colors, self.cache = colors, cache
        self.ink, self.mute = colors["ink"], colors["mute"]
        files = sorted(self.fonts.glob("wix-madefor-*.woff2"))
        self.inputs = hashlib.sha256(Path(__file__).read_bytes())
        for file in files:
            self.inputs.update(file.read_bytes())
        self.inputs.update(json.dumps(colors, sort_keys=True).encode())

    def draw(self, card: Card, frame: Frame) -> bytes:
        key = self.inputs.copy()
        key.update(repr((card, frame)).encode() + frame.photo.read_bytes())
        name = f"{key.hexdigest()[:16]}.jpg"
        if name in _DRAWN:
            return _DRAWN[name]
        cached = self.cache / name if self.cache else None
        if cached and cached.is_file():
            _DRAWN[name] = cached.read_bytes()
            return _DRAWN[name]
        image = Image.new("RGB", SIZE, self.colors["bg"])
        pen = ImageDraw.Draw(image)
        if card.kind == "portrait":
            self._portrait(image, pen, card, frame)
        else:
            self._entry(image, pen, card, frame)
        out = BytesIO()
        image.save(out, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)
        if cached:
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(out.getvalue())
        _DRAWN[name] = out.getvalue()
        return _DRAWN[name]

    def _portrait(
        self, image: Image.Image, pen: ImageDraw.ImageDraw, card: Card, frame: Frame
    ) -> None:
        photo_w = 440
        column = Box(PAD, PAD, SIZE[0] - 3 * PAD - photo_w)
        self._identity(pen, column, frame)
        sizes = (96, 88, 80, 72)
        styles = [Style("Madefor Display", n, 600, 0.98, -0.045, self.ink) for n in sizes]
        title, lines = self._fit(card.title, column.width, styles)
        self._bottom(pen, column, title, lines, frame.address)
        at, size = (SIZE[0] - PAD - photo_w, PAD), (photo_w, SIZE[1] - 2 * PAD)
        _photo(image, frame.photo, at, size, 32)

    def _entry(
        self, image: Image.Image, pen: ImageDraw.ImageDraw, card: Card, frame: Frame
    ) -> None:
        avatar = 86
        _photo(image, frame.photo, (PAD, PAD), (avatar, avatar), 18)
        self._identity(pen, Box(PAD + avatar + 20, PAD, SIZE[0] - 2 * PAD - avatar - 20), frame)
        full = Box(PAD, PAD, SIZE[0] - 2 * PAD)
        sizes = (88, 80, 72, 64, 56)
        styles = [Style("Madefor Display", n, 600, 1.02, -0.04, self.ink) for n in sizes]
        style, lines = self._fit(card.title, full.width, styles)
        top = self._bottom(pen, full, style, lines, frame.address)
        if card.eyebrow:
            eyebrow = Style("Madefor Text", 24, 500, 1.35, -0.005, self.mute)
            self._lines(pen, [card.eyebrow], eyebrow, full.x, top - 16 - 24 * 1.35)

    def _identity(self, pen: ImageDraw.ImageDraw, box: Box, frame: Frame) -> None:
        name = Style("Madefor Display", 44, 600, 1.05, -0.03, self.ink)
        role = Style("Madefor Text", 22, 400, 1.35, -0.005, self.mute)
        y = self._lines(pen, [frame.name], name, box.x, box.y)
        self._lines(pen, self._wrap(frame.role, role, box.width), role, box.x, y + 10)

    def _bottom(
        self, pen: ImageDraw.ImageDraw, box: Box, style: Style, lines: list[str], url: str
    ) -> float:
        """O título colado ao endereço, que fica no pé do cartão; devolve o topo do título."""
        address = Style("Madefor Text", 20, 400, 1.5, -0.005, self.mute)
        address_top = SIZE[1] - PAD - address.size * address.line
        self._lines(pen, [url], address, box.x, address_top)
        top = address_top - 36 - len(lines) * style.size * style.line
        self._lines(pen, lines, style, box.x, top)
        return top

    def _fit(self, title: str, width: float, styles: list[Style]) -> tuple[Style, list[str]]:
        """O maior estilo em que o título cabe em três linhas; no menor, até quatro, com
        reticências se ainda sobrar."""
        for style in styles:
            lines = self._balance(title, style, width)
            longest = max(self._width(word, style) for word in title.split())
            if len(lines) <= 3 and longest <= width:
                return style, lines
        lines = self._wrap(title, style, width)
        if len(lines) > 4:
            last = lines[3]
            while last and self._width(last + "…", style) > width:
                last = last.rsplit(" ", 1)[0] if " " in last else last[:-1]
            lines = [*lines[:3], last.rstrip(" ,.;:") + "…"]
        return style, lines

    def _wrap(self, text: str, style: Style, width: float) -> list[str]:
        lines: list[str] = []
        for word in text.split():
            if lines and self._width(f"{lines[-1]} {word}", style) <= width:
                lines[-1] += f" {word}"
            else:
                lines.append(word)
        return lines

    def _balance(self, text: str, style: Style, width: float) -> list[str]:
        """Como o text-wrap: balance: a menor largura que mantém o número de linhas."""
        lines = self._wrap(text, style, width)
        low, high = 0.0, width
        while high - low > 1:
            middle = (low + high) / 2
            if len(self._wrap(text, style, middle)) == len(lines):
                high = middle
            else:
                low = middle
        return self._wrap(text, style, high)

    def _lines(
        self, pen: ImageDraw.ImageDraw, lines: list[str], style: Style, x: float, top: float
    ) -> float:
        """Escreve linha a linha como o CSS: a meia entrelinha acima e abaixo; devolve o pé."""
        height = style.size * style.line
        for line in lines:
            font = _load(self._file(style.family, ord("A")), style.size, style.weight)
            ascent, descent = font.getmetrics()
            baseline = top + (height - ascent - descent) / 2 + ascent
            self._text(pen, line, style, x, baseline)
            top += height
        return top

    def _text(self, pen: ImageDraw.ImageDraw, text: str, style: Style, x: float, y: float) -> None:
        """Letra a letra, para somar o letter-spacing. A letra fica onde termina o trecho até
        ela menos a própria largura: assim o kerning com a anterior entra."""
        spacing = style.tracking * style.size
        for run, file in self._runs(text, style):
            font = _load(file, style.size, style.weight)
            for i, char in enumerate(run):
                end = _length(file, style, run[: i + 1])
                left = x + end - _length(file, style, char) + i * spacing
                pen.text((left, y), char, font=font, fill=style.color, anchor="ls")
            x += _length(file, style, run) + len(run) * spacing

    def _width(self, text: str, style: Style) -> float:
        spacing = style.tracking * style.size
        return sum(
            _length(file, style, run) + len(run) * spacing for run, file in self._runs(text, style)
        )

    def _runs(self, text: str, style: Style) -> list[tuple[str, Path]]:
        """Trechos seguidos no mesmo arquivo de fonte (latin ou latin-ext)."""
        runs: list[tuple[str, Path]] = []
        for char in unicodedata.normalize("NFC", text):
            file = self._file(style.family, ord(char))
            if runs and runs[-1][1] == file:
                runs[-1] = (runs[-1][0] + char, file)
            else:
                runs.append((char, file))
        return runs

    def _file(self, family: str, code: int) -> Path:
        """O arquivo da família que tem o caractere; como no CSS, o Text cobre o Display."""
        for file, spans in self.families.get(family, []):
            if any(code in span for span in spans):
                return self.fonts / file
        if family != "Madefor Text":
            return self._file("Madefor Text", code)
        raise ContentError([f"cartão de compartilhamento: as fontes do site não têm {chr(code)!r}"])


def _photo(
    image: Image.Image, source: Path, at: tuple[int, int], size: tuple[int, int], radius: int
) -> None:
    """A foto como object-fit: cover, com os cantos arredondados e suavizados."""
    with Image.open(source) as opened:
        photo = ImageOps.fit(
            ImageOps.exif_transpose(opened).convert("RGB"), size, Image.Resampling.LANCZOS
        )
    big = (size[0] * SUPERSAMPLE, size[1] * SUPERSAMPLE)
    mask = Image.new("L", big, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, big[0] - 1, big[1] - 1), radius * SUPERSAMPLE, fill=255
    )
    image.paste(photo, at, mask.resize(size, Image.Resampling.LANCZOS))


@cache
def _load(path: Path, size: float, weight: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)
    font.set_variation_by_axes([weight])
    return font


@cache
def _length(path: Path, style: Style, text: str) -> float:
    return _load(path, style.size * MEASURE, style.weight).getlength(text) / MEASURE
