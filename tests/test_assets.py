import re
from pathlib import Path

import pytest
from PIL import Image

from builder.assets import PAGE_QUALITY, WEBP_QUALITY, Assets
from builder.load import ContentError

BASE = "/portfolio/"


@pytest.fixture
def static(tmp_path: Path) -> Path:
    root = tmp_path / "static"
    files = {
        "css/fonts.css": '@font-face { font-family: "X"; src: url("../fonts/x.woff2"); }',
        "css/base.css": "body { color: red; }",
        "css/reset.css": "* { margin: 0; }",
        "css/components/card.css": ".card { padding: 0; }",
        "css/components/button.css": ".button { padding: 0; }",
        "css/pages/home.css": ".home { margin: 0; }",
        "js/main.js": "import('./behaviors/a.js');",
        "js/behaviors/a.js": "export function init() {}",
        "fonts/x.woff2": "fonte",
        "fonts/OFL.txt": "licença",
        "icons.svg": "<svg></svg>",
    }
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return root


def built(static: Path, out: Path) -> Assets:
    assets = Assets(static, out, BASE)
    assets.build()
    return assets


def test_css_is_joined_in_layer_order(static: Path, tmp_path: Path) -> None:
    assets = built(static, tmp_path / "out")
    css = (tmp_path / "out" / assets.url("css/site.css").removeprefix(BASE)).read_text()
    assert css.startswith("@layer reset, tokens, base, layout, components, pages, utilities;")
    order = [css.index(name) for name in ("x.", "* {", "body", ".button", ".card")]
    assert order == sorted(order)
    assert "@layer components {\n.card" in css


def test_each_page_css_stays_apart_in_the_pages_layer(static: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    assets = built(static, out)
    site = assets.url("css/site.css")
    assert ".home" not in (out / site.removeprefix(BASE)).read_text()
    home = assets.page_css("home")
    assert home and home.rsplit("/css/", 1)[0] == site.rsplit("/css/", 1)[0]
    text = (out / home.removeprefix(BASE)).read_text()
    assert text == "/* css/pages/home.css */\n@layer pages {\n.home { margin: 0; }\n}\n"
    assert assets.page_css("blog") is None


def test_css_urls_point_to_hashed_fonts(static: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    assets = built(static, out)
    font = assets.url("fonts/x.woff2")
    assert re.fullmatch(r"/portfolio/fonts/x\.[0-9a-f]{10}\.woff2", font)
    css = (out / assets.url("css/site.css").removeprefix(BASE)).read_text()
    assert f'url("{font}")' in css
    assert (out / font.removeprefix(BASE)).read_text() == "fonte"
    assert (out / "fonts" / "OFL.txt").is_file()


def test_css_and_js_share_a_hashed_folder(static: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    first = built(static, out)
    css, js = first.url("css/site.css"), first.url("js/main.js")
    assert css.rsplit("/css/", 1)[0] == js.rsplit("/js/", 1)[0]
    assert (out / js.removeprefix(BASE)).with_name("behaviors").joinpath("a.js").is_file()
    assert built(static, tmp_path / "again").url("js/main.js") == js
    (static / "js" / "behaviors" / "a.js").write_text("export function init() { }")
    assert built(static, tmp_path / "changed").url("css/site.css") != css


def test_icon_sprite_gets_hash_in_name(static: Path, tmp_path: Path) -> None:
    assert re.fullmatch(
        r"/portfolio/icons\.[0-9a-f]{10}\.svg", built(static, tmp_path).url("icons.svg")
    )


def test_url_never_reads_outside_static(static: Path, tmp_path: Path) -> None:
    (tmp_path / "segredo.pdf").write_text("não")
    assets = built(static, tmp_path / "out")
    with pytest.raises(ContentError, match="fora de static/"):
        assets.url("../segredo.pdf")
    assert not list(tmp_path.glob("segredo.*.pdf"))


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("css/extra.css", "a {}", "static/css/extra.css: fora das camadas"),
        ("css/base.css", "@import 'x.css';", "@import não é permitido"),
        (
            "css/base.css",
            "a { background: url(../img/nada.png); }",
            "url(../img/nada.png) não existe",
        ),
        (
            "css/base.css",
            "a { background: url(https://x.com/a.png); }",
            "precisa apontar para static/",
        ),
    ],
)
def test_css_problems(static: Path, tmp_path: Path, name: str, text: str, message: str) -> None:
    (static / name).write_text(text)
    with pytest.raises(ContentError, match=re.escape(message)):
        built(static, tmp_path / "out")


def photo(path: Path, size: tuple[int, int], *, orientation: int = 1, mode: str = "RGB") -> Path:
    image = Image.new(mode, size, (200, 30, 30, 128) if mode == "RGBA" else (200, 30, 30))
    exif = Image.Exif()
    exif[0x010F] = "Câmera"
    exif[0x0112] = orientation
    exif.get_ifd(0x8825)[2] = (8.0, 3.0, 0.0)
    if mode == "RGBA":
        image.save(path, "PNG")
    else:
        image.save(path, "JPEG", exif=exif, quality=95)
    return path


def test_image_variants_without_metadata(static: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    picture = Assets(static, out, BASE).image(photo(tmp_path / "foto.jpg", (2000, 1000)))
    assert (
        [v.width for v in picture.webp] == [v.width for v in picture.jpeg] == [480, 720, 960, 1440]
    )
    assert (picture.width, picture.height) == (1440, 720)
    assert picture.fallback.width == 960
    for variant in picture.webp + picture.jpeg:
        with Image.open(out / variant.url.removeprefix(BASE)) as image:
            assert image.width == variant.width
            assert not image.getexif()
            assert "icc_profile" not in image.info


def test_paper_page_is_lighter(static: Path, tmp_path: Path) -> None:
    assets, source = Assets(static, tmp_path / "out", BASE), tmp_path / "pagina.png"
    Image.effect_noise((960, 1200), 60).convert("RGB").save(source)
    sizes = [
        (tmp_path / "out" / assets.image(source, quality).webp[0].url.removeprefix(BASE))
        .stat()
        .st_size
        for quality in (PAGE_QUALITY, WEBP_QUALITY)
    ]
    assert sizes[0] < sizes[1]


def test_small_image_is_not_enlarged(static: Path, tmp_path: Path) -> None:
    picture = Assets(static, tmp_path / "out", BASE).image(photo(tmp_path / "p.jpg", (700, 350)))
    assert [v.width for v in picture.jpeg] == [480, 700]


def test_rotation_from_exif_is_applied(static: Path, tmp_path: Path) -> None:
    picture = Assets(static, tmp_path / "out", BASE).image(
        photo(tmp_path / "r.jpg", (600, 300), orientation=6)
    )
    assert (picture.width, picture.height) == (300, 600)


def test_transparent_png_gets_white_jpeg(static: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    picture = Assets(static, out, BASE).image(photo(tmp_path / "t.png", (500, 500), mode="RGBA"))
    with Image.open(out / picture.webp[-1].url.removeprefix(BASE)) as webp:
        assert webp.mode == "RGBA"
    with Image.open(out / picture.jpeg[-1].url.removeprefix(BASE)) as jpeg:
        assert jpeg.mode == "RGB"


def test_cache_returns_the_same_files(static: Path, tmp_path: Path) -> None:
    source = photo(tmp_path / "c.jpg", (1000, 500))
    cache = tmp_path / "cache"
    first = Assets(static, tmp_path / "a", BASE, cache).image(source)
    assert any(cache.rglob("meta.json"))
    second = Assets(static, tmp_path / "b", BASE, cache).image(source)
    assert first == second
    assert all((tmp_path / "b" / v.url.removeprefix(BASE)).is_file() for v in second.jpeg)
