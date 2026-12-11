"""Hook do pre-commit: bloqueia imagens com localização (GPS) nos metadados EXIF.

Uso: python scripts/no_gps_exif.py IMAGEM...
Sai com 1 se alguma imagem tiver GPS ou não puder ser lida (na dúvida, bloqueia).
"""

import sys
from pathlib import Path

from PIL import ExifTags, Image, UnidentifiedImageError

GPS_IFD = ExifTags.IFD.GPSInfo


def gps_problem(path: Path) -> str | None:
    """Devolve o motivo para bloquear a imagem, ou None se ela pode entrar."""
    try:
        with Image.open(path) as image:
            exif = image.getexif()
    except (UnidentifiedImageError, OSError) as error:
        return f"não consegui ler a imagem para conferir o EXIF ({error})"
    if GPS_IFD in exif and exif.get_ifd(GPS_IFD):
        return "tem localização (GPS) no EXIF"
    return None


def main(argv: list[str]) -> int:
    blocked = 0
    for name in argv:
        reason = gps_problem(Path(name))
        if reason:
            blocked += 1
            print(f"{name}: {reason}. Remova os metadados antes de commitar.", file=sys.stderr)
    return 1 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
