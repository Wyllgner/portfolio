"""Linha de comando: python -m builder build | serve."""

import argparse
from pathlib import Path

from builder.build import DEFAULT_OUT, build
from builder.serve import serve


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m builder")
    commands = parser.add_subparsers(dest="command", required=True)

    build_cmd = commands.add_parser("build", help="gera o site em dist/")
    build_cmd.add_argument("--out", type=Path, default=DEFAULT_OUT)

    serve_cmd = commands.add_parser("serve", help="gera, serve e regenera ao salvar")
    serve_cmd.add_argument("--out", type=Path, default=DEFAULT_OUT)
    serve_cmd.add_argument("--port", type=int, default=8000)

    args = parser.parse_args(argv)
    if args.command == "build":
        files = build(args.out)
        print(f"{len(files)} arquivo(s) em {args.out}")
    else:
        serve(args.out, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
