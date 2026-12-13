from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageDraw

from builder.build import STATIC
from builder.load import ContentError
from builder.og import SIZE, Card, Cards, Frame, Style, _load, unicode_ranges
from builder.render import token_colors

FRAME = Frame(
    "Ana Teste", "Cientista de dados · Recife", "exemplo.github.io", STATIC / "img/retrato.jpg"
)
DISPLAY = Style("Madefor Display", 96, 600, 1, 0, "#000000")


@pytest.fixture
def cards() -> Cards:
    return Cards(STATIC, token_colors(STATIC))


def test_fonts_css_says_which_file_has_each_character() -> None:
    families = unicode_ranges(STATIC / "css" / "fonts.css")
    files = [file for file, _ in families["Madefor Display"]]
    assert files == ["wix-madefor-display-latin.woff2", "wix-madefor-display-latin-ext.woff2"]
    latin, ext = (spans for _, spans in families["Madefor Display"])
    assert any(ord("ç") in span for span in latin)
    assert not any(ord("Ł") in span for span in latin)
    assert any(ord("Ł") in span for span in ext)


@pytest.mark.parametrize("kind", ["portrait", "entry"])
def test_card_is_a_1200_by_630_jpeg_and_always_the_same(cards: Cards, kind: str) -> None:
    card = Card(kind, "Por que o intervalo de previsão mente", "Ensaio · 14 mar 2026")
    data = cards.draw(card, FRAME)
    with Image.open(BytesIO(data)) as image:
        assert (image.format, image.size) == ("JPEG", SIZE)
    assert cards.draw(card, FRAME) == data


def test_letters_keep_the_kerning(cards: Cards) -> None:
    """Letra a letra (por causa do letter-spacing) tem de sair igual ao texto inteiro."""
    text = "AVATAR Type Pesquisa"
    font = _load(STATIC / "fonts/wix-madefor-display-latin.woff2", 96, 600)
    whole = Image.new("L", (1200, 140), 255)
    ImageDraw.Draw(whole).text((10, 110), text, font=font, fill=0, anchor="ls")
    letters = Image.new("L", (1200, 140), 255)
    cards._text(ImageDraw.Draw(letters), text, DISPLAY, 10, 110)
    diff = ImageChops.difference(whole, letters).histogram()
    assert sum(i * n for i, n in enumerate(diff)) / (1200 * 140) < 0.5


def test_long_title_shrinks_and_ends_in_an_ellipsis(cards: Cards) -> None:
    styles = [Style("Madefor Display", n, 600, 1.02, -0.04, "#000") for n in (88, 56)]
    short, lines = cards._fit("Calibração", 1088, styles)
    assert (short.size, lines) == (88, ["Calibração"])
    title = " ".join(["Intervalos de previsão que prometem cobertura"] * 6)
    small, lines = cards._fit(title, 1088, styles)
    assert small.size == 56
    assert len(lines) == 4
    assert lines[-1].endswith("…")
    assert all(cards._width(line, small) <= 1088 for line in lines)


def test_a_word_wider_than_the_column_shrinks_the_title(cards: Cards) -> None:
    styles = [Style("Madefor Display", n, 600, 0.98, -0.045, "#000") for n in (96, 72)]
    style, lines = cards._fit("Desenvolvimento", 400, styles)
    assert style.size == 72
    assert lines == ["Desenvolvimento"]


def test_balance_evens_out_the_lines(cards: Cards) -> None:
    lines = cards._balance("Por que o intervalo de previsão mente", DISPLAY, 1088)
    assert len(lines) == 2
    widths = [cards._width(line, DISPLAY) for line in lines]
    assert max(widths) - min(widths) < 250


def test_character_outside_the_fonts_is_a_content_error(cards: Cards) -> None:
    with pytest.raises(ContentError, match="não têm '漢'"):
        cards.draw(Card("entry", "Kanji 漢"), FRAME)


def test_latin_ext_letters_come_from_the_other_file(cards: Cards) -> None:
    runs = cards._runs("Łódź", DISPLAY)
    assert [(text, file.name) for text, file in runs] == [
        ("Ł", "wix-madefor-display-latin-ext.woff2"),
        ("ód", "wix-madefor-display-latin.woff2"),
        ("ź", "wix-madefor-display-latin-ext.woff2"),
    ]


def test_cache_keeps_each_card_by_what_goes_in_it(tmp_path: Path) -> None:
    cards = Cards(STATIC, token_colors(STATIC), tmp_path)
    data = cards.draw(Card("portrait", "Pesquisa e indústria."), FRAME)
    assert [p.read_bytes() for p in tmp_path.iterdir()] == [data]
    cards.draw(Card("portrait", "Outro título"), FRAME)
    assert len(list(tmp_path.iterdir())) == 2
    assert cards.draw(Card("portrait", "Pesquisa e indústria."), FRAME) == data
