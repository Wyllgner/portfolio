"""Linha de comando: python -m builder build | serve | check | cv-check."""

import argparse
import os
import sys
from pathlib import Path

from builder.build import CONTENT, DEFAULT_OUT, ROOT, build
from builder.check import check_site
from builder.cv import stale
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

    commands.add_parser("cv-check", help="avisa se os dados do CV mudaram depois dos PDFs")

    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            files = build(args.out, args.content)
            print(f"{len(files)} arquivo(s) em {args.out}")
        elif args.command == "serve":
            serve(args.out, args.port)
        elif args.command == "cv-check":
            _cv_check()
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


def _cv_check() -> None:
    """Só avisa: o PDF sai do LaTeX e cabe a você recompilar (seção 3.9 do plano)."""
    changed = stale(ROOT)
    actions = os.environ.get("GITHUB_ACTIONS") == "true"
    for name in changed:
        message = f"{name} mudou depois do último PDF do CV; recompile o LaTeX e copie os PDFs"
        print(f"::warning file={name},title=CV desatualizado?::{message}" if actions else message)
    if not changed:
        print("CV em dia com os dados")


if __name__ == "__main__":
    raise SystemExit(main())
