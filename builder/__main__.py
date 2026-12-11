"""Linha de comando: python -m builder build | serve | check."""

import argparse
import sys
from pathlib import Path

from builder.build import CONTENT, DEFAULT_OUT, build
from builder.check import check_site
from builder.load import ContentError, load_site
from builder.serve import serve


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m builder")
    commands = parser.add_subparsers(dest="command", required=True)

    build_cmd = commands.add_parser("build", help="gera o site em dist/")
    build_cmd.add_argument("--out", type=Path, default=DEFAULT_OUT)
    build_cmd.add_argument("--content", type=Path, default=CONTENT)

    serve_cmd = commands.add_parser("serve", help="gera, serve e regenera ao salvar")
    serve_cmd.add_argument("--out", type=Path, default=DEFAULT_OUT)
    serve_cmd.add_argument("--port", type=int, default=8000)

    check_cmd = commands.add_parser("check", help="links, âncoras e orçamento do dist/")
    check_cmd.add_argument("--out", type=Path, default=DEFAULT_OUT)

    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            files = build(args.out, args.content)
            print(f"{len(files)} arquivo(s) em {args.out}")
        elif args.command == "serve":
            serve(args.out, args.port)
        else:
            return _check(args.out)
    except ContentError as error:
        print(f"Conteúdo inválido ({len(error.problems)} problema(s)):", file=sys.stderr)
        for problem in error.problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    return 0


def _check(out: Path) -> int:
    problems = check_site(out, load_site(CONTENT).config.url)
    for problem in problems:
        print(f"  - {problem}", file=sys.stderr)
    pages = len(list(out.rglob("*.html")))
    print(f"{pages} página(s) conferida(s), {len(problems)} problema(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
