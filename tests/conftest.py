import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

VALID = {
    "site.yaml": """\
url: https://exemplo.github.io/portfolio/
published: [home]
menu: [projects, publications, path, blog]
tabbar: [home, projects, publications, blog]
""",
    "profile.yaml": """\
name: Ana Teste
role: { pt: Cientista de dados, en: Data scientist }
city: Recife
photo: { file: img/retrato.jpg, alt: { pt: Retrato, en: Portrait } }
headline: { pt: Pesquisa e indústria., en: Research and industry. }
lede: { pt: Uma frase., en: One sentence. }
now:
  month: 2026-12
  items:
    - kind: status
      text: { pt: Estudando., en: Studying. }
open_to_work: true
seeking: { pt: Vagas em ML., en: ML roles. }
work_mode: { pt: remoto, en: remote }
contract: CLT
notice_days: 30
today: { pt: "Hoje: pesquisa.", en: "Today: research." }
reply_days: 2
booking: { url: "", minutes: 20 }
email: ""
links: { github: "https://github.com/exemplo" }
languages:
  - name: { pt: Português, en: Portuguese }
    level: native
""",
    "path.yaml": """\
experience:
  - role: { pt: Pesquisadora, en: Researcher }
    lane: research
    org: Universidade
    short: Universidade
    start: 2023-07
    highlights: [{ pt: Publicou., en: Published. }]
  - role: { pt: Estagiária, en: Intern }
    lane: industry
    org: Empresa
    short: Empresa
    start: 2022-01
    end: 2022-12
    highlights: [{ pt: Fez., en: Did. }]
education:
  - degree: { pt: Bacharelado, en: BSc }
    lane: research
    institution: Universidade
    short: Universidade
    start: 2020
    end: 2024
""",
    "tools.yaml": """\
tools:
  - { name: Python, level: advanced, since: 2020 }
methods: [{ pt: Teste metamórfico, en: Metamorphic testing }]
areas: [{ pt: Confiabilidade, en: Reliability }]
""",
    "awards.yaml": """\
- title: { pt: Menção honrosa, en: Honorable mention }
  event: Evento 2025
  year: 2025
  publication: teste2025
""",
    "publications.bib": """\
@inproceedings{teste2025,
  author = {Teste, Ana and Outra, Bia},
  title = {Um {Artigo}},
  booktitle = {Anais do Evento},
  year = {2025},
  doi = {10.1234/evento.2025.1}
}
@inproceedings{teste2026,
  author = {Teste, Ana},
  title = {Aceito},
  booktitle = {Anais do Outro},
  year = {2026},
  pubstate = {accepted}
}
""",
}


@pytest.fixture
def content(tmp_path: Path) -> Path:
    root = tmp_path / "content"
    root.mkdir()
    for name, text in VALID.items():
        (root / name).write_text(text, encoding="utf-8")
    return root


def edit(root: Path, name: str, old: str, new: str) -> None:
    path = root / name
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} não está em {name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
