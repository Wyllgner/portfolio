"""Textos da interface. Os dois idiomas precisam ter exatamente as mesmas chaves."""

from pathlib import Path
from typing import Any

import yaml

from builder.load import ContentError, parse_yaml
from builder.models import LANGS, Lang

Strings = dict[Lang, dict[str, str]]


def _flatten(data: Any, prefix: str, out: dict[str, str], problems: list[str], name: str) -> None:
    if isinstance(data, dict):
        for key, value in data.items():
            _flatten(value, f"{prefix}{key}.", out, problems, name)
    elif isinstance(data, str) and data.strip():
        out[prefix[:-1]] = data.strip()
    else:
        problems.append(f"{name} › {prefix[:-1]}: precisa ser um texto não vazio")


def load_i18n(folder: Path) -> Strings:
    strings: Strings = {}
    problems: list[str] = []
    for lang in LANGS:
        path = folder / f"{lang}.yaml"
        name = f"{folder.name}/{path.name}"
        try:
            data = parse_yaml(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as error:
            problems.append(f"{name}: não consegui ler ({error})")
            continue
        strings[lang] = {}
        _flatten(data or {}, "", strings[lang], problems, name)
    if len(strings) == len(LANGS):
        every = set().union(*(s.keys() for s in strings.values()))
        for lang, values in strings.items():
            problems += [
                f"{folder.name}/{lang}.yaml › {key}: falta" for key in sorted(every - values.keys())
            ]
    if problems:
        raise ContentError(problems)
    return strings
