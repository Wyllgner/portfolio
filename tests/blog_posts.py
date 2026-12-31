"""Posts de teste para o blog: um ensaio em dois idiomas com tudo o que o Markdown faz, um
ensaio sem capa, uma nota e, à parte, uma atividade. Nunca vão para o site publicado."""

import re
from pathlib import Path

from PIL import Image, ImageDraw

ESSAY_PT = """\
---
title: Por que o intervalo de previsão mente
summary: Um intervalo de 95% que acerta 70% das vezes, e como medir isso antes de confiar nele.
date: 2026-03-14
kind: essay
keywords: [incerteza, calibração, conformal prediction]
cover: figura.png
cover_alt: Cobertura prometida contra cobertura real
---

Um intervalo promete uma cobertura que quase ninguém confere.[^1] A conta é simples:
a fração $c$ dos valores reais que caem dentro da faixa.

## O que um intervalo promete

$$
c = \\frac{1}{n} \\sum_{i=1}^{n} \\mathbf{1}[y_i \\in I_i]
$$ (cobertura)

Se o modelo cumpre a promessa, $c$ fica perto do nível escolhido.

![Cobertura prometida e real em 40 lojas](figura.png "Cobertura prometida e real, 40 lojas")

## Como medir a cobertura

```python cobertura.py
def cobertura(y, baixo, alto):
    # fração dos valores dentro do intervalo
    return np.mean((y >= baixo) & (y <= alto))
```

| Prometido | Real |
|---|---|
| 80% | 59% |
| 95% | 70% |

## O que ainda falha

- **A garantia vale na média.** Para uma loja, pode falhar.
- **O futuro precisa parecer o passado.**[^2]

[^1]: Gneiting e Raftery chamam isso de calibração. Veja [o artigo](https://doi.org/10.1198/016214506000001437).
[^2]: É a suposição de troca dos dados, que quebra quando o mundo muda.
"""

ESSAY_EN = """\
---
title: Why your prediction interval lies
summary: A 95% interval that holds 70% of the time, and how to measure it before trusting it.
date: 2026-03-14
kind: essay
cover: figura.png
cover_alt: Promised against actual coverage
---

An interval promises a coverage that almost nobody checks.[^1]

## What an interval promises

The coverage is the share of actual values inside the band.

## How to measure it

```python
print("coverage")
```

[^1]: Gneiting and Raftery call this calibration.
"""

ESSAY_OLD = """\
---
title: Do artigo ao código
summary: Dados bagunçados, resultados que não se repetem e como deixar tudo reproduzível.
date: 2025-11-20
kind: essay
---

Um texto curto sobre reprodutibilidade, sem seções.
"""

NOTE = """\
---
title: Cinco linhas de conformal prediction
summary: O truque que quase ninguém explica, numa nota curta.
date: 2026-02-02
kind: note
---

Separe um pedaço dos dados, meça os erros e use um quantil deles como a largura da faixa.
"""

ACTIVITY = """\
---
title: Minicurso de agentes de IA
summary: O que ensinei em quatro horas e o material para quem quiser repetir.
date: 2025-10-20
kind: activity
event: Semana de Testes da Computação
place: Porto Velho, RO
held: 2025-10-18
hours: 4
slides: https://exemplo.org/slides.pdf
---

A turma montou um agente do zero, da primeira chamada até a ferramenta.
"""


def figure(path: Path) -> None:
    image = Image.new("RGB", (1200, 700), "#ffffff")
    draw = ImageDraw.Draw(image)
    draw.line([(80, 640), (1120, 60)], fill="#e3e3e8", width=24)
    draw.line([(80, 640), (400, 520), (760, 400), (1120, 300)], fill="#c7c7cc", width=8)
    draw.line([(80, 640), (420, 440), (780, 250), (1120, 70)], fill="#1d1d1f", width=6)
    image.save(path)


def add_posts(content: Path) -> None:
    """Escreve os posts em content/posts e publica o blog no site.yaml."""
    posts = content / "posts"
    essay = posts / "2026-03-14-intervalos"
    essay.mkdir(parents=True)
    (essay / "pt.md").write_text(ESSAY_PT, encoding="utf-8")
    (essay / "en.md").write_text(ESSAY_EN, encoding="utf-8")
    figure(essay / "figura.png")
    for folder, text in (
        ("2025-11-20-artigo-ao-codigo", ESSAY_OLD),
        ("2026-02-02-cinco-linhas", NOTE),
    ):
        (posts / folder).mkdir()
        (posts / folder / "pt.md").write_text(text, encoding="utf-8")
    publish(content, "blog")


def add_activity(content: Path, text: str = ACTIVITY) -> None:
    """Um minicurso, mais antigo que os outros posts."""
    folder = content / "posts" / "2025-10-20-minicurso"
    folder.mkdir(parents=True)
    (folder / "pt.md").write_text(text, encoding="utf-8")


def publish(content: Path, section: str) -> None:
    """Põe a seção em published; o conteúdo real pode já trazê-la."""
    site = content / "site.yaml"
    text = site.read_text(encoding="utf-8")
    start = text.index("published: [") + len("published: [")
    if section not in re.split(r"[,\s]+", text[start : text.index("]", start)]):
        site.write_text(f"{text[:start]}{section}, {text[start:]}", encoding="utf-8")
