from pathlib import Path

from PIL import Image

from scripts.no_gps_exif import GPS_IFD, main


def _jpeg(path: Path, gps: bool) -> Path:
    image = Image.new("RGB", (8, 8), "white")
    exif = image.getexif()
    exif[0x010F] = "Câmera"  # fabricante: um EXIF comum, sem localização
    if gps:
        exif.get_ifd(GPS_IFD).update({1: "S", 2: (8.0, 45.0, 0.0), 3: "W", 4: (63.0, 54.0, 0.0)})
    image.save(path, exif=exif)
    return path


def test_blocks_image_with_gps(tmp_path: Path) -> None:
    assert main([str(_jpeg(tmp_path / "com-gps.jpg", gps=True))]) == 1


def test_allows_image_without_gps(tmp_path: Path) -> None:
    assert main([str(_jpeg(tmp_path / "sem-gps.jpg", gps=False))]) == 0


def test_blocks_unreadable_image(tmp_path: Path) -> None:
    broken = tmp_path / "quebrada.jpg"
    broken.write_bytes(b"nao e uma imagem")
    assert main([str(broken)]) == 1
