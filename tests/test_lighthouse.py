import pytest

from scripts.lighthouse import share


@pytest.mark.parametrize("pages", [1, 2, 18, 19, 20])
def test_parts_cover_every_page_once(pages: int) -> None:
    urls = [f"/p{n}/" for n in range(pages)]
    parts = [share(urls, f"{n}/3") for n in (1, 2, 3)]
    assert sorted(url for part in parts for url in part) == sorted(urls)
    assert share(urls, "1/1") == urls


def test_unknown_part_is_refused() -> None:
    with pytest.raises(ValueError):
        share(["/"], "4/3")
