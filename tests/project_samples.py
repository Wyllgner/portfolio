"""Projetos de teste: um só no índice, com artigo, e um estudo de caso com figura, código e
nota. Nunca vão para o site publicado."""

from pathlib import Path

from blog_posts import figure, publish
from PIL import Image

INDEX_ONLY = """\
---
title: Classificação de textos curtos
summary: F1 de 0,90 com 500 exemplos rotulados.
date: 2024-05-01
area: Linguagem
lane: research
code: https://github.com/exemplo/classificacao
paper: {paper}
cover: figura.png
cover_alt: F1 por número de rótulos
card: Separa textos curtos por assunto.
art: capa.png
---
"""

CASE = """\
---
title: Carga elétrica com incerteza
summary: Intervalos de 90% que cobrem 89% das horas.
date: 2023-09-01
area: Energia
lane: industry
code: https://github.com/exemplo/carga
---

Os intervalos cobrem **89%** das horas.[^1]

![Cobertura por hora](figura.png "Cobertura por hora do dia")

```python figura
grafico_cobertura(res)
```

## O problema

{long}

## Validação

| Métrica | Antes | Depois |
|---|---|---|
| Cobertura | 71% | 89% |

[^1]: Em um ano de dados horários.
"""


LONG = "\n\n".join(["A carga muda com o clima, com o dia da semana e com os feriados."] * 12)


def add_projects(content: Path, paper: str) -> None:
    """Escreve os projetos em content/projects e publica a seção no site.yaml."""
    case = CASE.replace("{long}", LONG)
    for folder, text in (("classificacao", INDEX_ONLY.format(paper=paper)), ("carga", case)):
        target = content / "projects" / folder
        target.mkdir(parents=True)
        (target / "pt.md").write_text(text, encoding="utf-8")
        figure(target / "figura.png")
        Image.new("RGB", (1440, 810), "#0b7a3d").save(target / "capa.png")
    publish(content, "projects")
