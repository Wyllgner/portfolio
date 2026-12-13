from PIL import Image, ImageDraw
from visual.test_visual import TOLERANCE, compare


def page(size: tuple[int, int] = (400, 1000)) -> Image.Image:
    image = Image.new("RGB", size, "white")
    ImageDraw.Draw(image).rectangle((40, 40, 360, 120), fill="#1d1d1f")
    return image


def test_same_page_passes() -> None:
    assert compare(page(), page()) == ("", None)


def test_other_height_says_both_sizes() -> None:
    problem, diff = compare(page((400, 1040)), page())
    assert problem == "o tamanho mudou de (400, 1000) para (400, 1040)"
    assert diff is None


def test_tiny_differences_pass() -> None:
    faint = page()
    ImageDraw.Draw(faint).rectangle((40, 200, 360, 260), fill=(255 - TOLERANCE, 255, 255))
    speck = page()
    speck.putpixel((10, 10), (0, 0, 0))
    assert compare(faint, page()) == ("", None)
    assert compare(speck, page()) == ("", None)


def test_moved_block_fails_and_marks_the_pixels() -> None:
    moved = Image.new("RGB", (400, 1000), "white")
    ImageDraw.Draw(moved).rectangle((40, 50, 360, 130), fill="#1d1d1f")
    problem, diff = compare(moved, page())
    assert problem == f"{2 * 321 * 10} pixels diferentes"
    assert diff is not None
    assert diff.getpixel((200, 45)) == (255, 45, 85)
    assert diff.getpixel((200, 80)) != (255, 45, 85)
