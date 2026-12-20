import re
from pathlib import Path

import pytest
from conftest import write
from latex2mathml.converter import convert
from PIL import Image
from test_render import make_renderer

from builder.load import ContentError, load_site
from builder.markdown import Heading, Labels, MarkdownError, Rendered, render

LABELS = Labels(
    "Figura",
    "Nota {n}",
    "Voltar ao texto",
    "Ver código",
    "Ocultar código",
    "Página {n} de {total}",
    "Abrir PDF",
)
SITE = "https://exemplo.github.io/portfolio/"


def md(text: str, folder: Path = Path()) -> Rendered:
    return render(
        text,
        folder=folder,
        picture=lambda path, alt, *_: f"<picture>{path.name}|{alt}</picture>",
        labels=LABELS,
        icons="/portfolio/icons.svg",
        site_url=SITE,
    )


def problems(text: str, folder: Path = Path()) -> list[str]:
    with pytest.raises(MarkdownError) as error:
        md(text, folder)
    return error.value.problems


def test_raw_html_is_text() -> None:
    html = md('Oi <script>alert(1)</script> <b onclick="x">b</b>').html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<script" not in html and "<b " not in html


def test_math_becomes_mathml() -> None:
    html = md("A área $\\pi r^2$ e o preço R$ 10 e R$ 20.\n\n$$\nx^2\n$$\n\n$$\ny\n$$ (fim)\n").html
    assert '<math xmlns="http://www.w3.org/1998/Math/MathML" display="inline">' in html
    assert "R$ 10 e R$ 20" in html
    equations = re.findall(
        r'<div class="eq" id="([^"]+)">.*?<span class="eq-n">\((\d)\)</span>', html
    )
    assert equations == [("eq-1", "1"), ("eq-fim", "2")]
    assert html.count('display="block"') == 2


def test_text_inside_math_stays_text() -> None:
    html = md(
        "$$\n\\text{</math><script>alert(1)</script> & <b>}\n$$\n\n"
        "E $\\mbox{<img src=x onerror=y>}$.\n"
    ).html
    assert "<script" not in html and "<img" not in html and "<b>" not in html
    assert "<mtext>&lt;/math&gt;&lt;script&gt;alert(1)&lt;/script&gt;&#x000A0;&amp;" in html


@pytest.mark.parametrize(
    "latex", ["\\href{javascript:alert(1)}{x}", "\\style{color:red}{x}", "\\class{a}{x}"]
)
def test_math_refuses_links_and_styles(latex: str) -> None:
    (problem,) = problems(f"${latex}$")
    assert problem.endswith("\\href, \\class e \\style não valem")


@pytest.mark.parametrize(
    "latex", ["\\frac{a}{b} < c", "\\operatorname{arg\\,max}_x f(x)", "\\text{se } x \\geq 0"]
)
def test_plain_math_is_what_latex2mathml_gives(latex: str) -> None:
    assert md(f"${latex}$").html == f"<p>{convert(latex, display='inline')}</p>\n"


def test_code_is_highlighted_by_class() -> None:
    html = md('```python\nif x < 1:\n    print("a")\n```\n').html
    assert html.startswith('<pre class="code" tabindex="0"><code class="language-python">')
    assert '<span class="k">if</span>' in html and "&lt;" in html
    assert "style=" not in html


def test_code_with_a_title_is_a_figure() -> None:
    html = md("```python cobertura.py\nx = 1\n```\n").html
    assert html.startswith('<figure class="codecell">\n<figcaption class="out-head">')
    assert '<span class="cap">cobertura.py</span>' in html


def test_code_without_language_is_escaped() -> None:
    assert (
        md("```\n<b>\n```\n").html
        == '<pre class="code" tabindex="0"><code>&lt;b&gt;</code></pre>\n'
    )
    assert "linguagem que o Pygments não conhece" in problems("```pyton\nx\n```\n")[0]


def test_lone_image_is_a_numbered_figure_with_caption(tmp_path: Path) -> None:
    Image.new("RGB", (8, 8)).save(tmp_path / "a.png")
    Image.new("RGB", (8, 8)).save(tmp_path / "b.jpg")
    html = md('![Barras](a.png "Antes")\n\n![Linhas](b.jpg "Depois")\n', tmp_path).html
    assert (
        '<figure class="out" id="fig-1">\n<figcaption class="out-head"><span class="cap">'
        "<b>Figura 1.</b> Antes</span></figcaption>\n<picture>a.png|Barras</picture>\n</figure>"
    ) in html
    assert 'id="fig-2"' in html and "<b>Figura 2.</b> Depois" in html


def test_code_right_after_a_figure_goes_inside_it(tmp_path: Path) -> None:
    Image.new("RGB", (8, 8)).save(tmp_path / "a.png")
    text = '![Barras](a.png "Erro por mês")\n\n```python figura\nplot(x)\n```\n\nDepois.\n'
    html = md(text, tmp_path).html
    assert html.startswith('<figure class="out out--code" id="fig-1">')
    assert (
        '<button type="button" class="out__reveal" aria-expanded="false" aria-controls="fig-1-src">'
    ) in html
    assert '<span class="out__show">Ver código</span>' in html
    src = html.split('<div class="out__src" id="fig-1-src"><div>', 1)[1]
    assert src.startswith('<pre class="code" tabindex="0"><code class="language-python">')
    assert src.index("</pre>") < src.index("<picture>") < src.index("</figure>")
    assert html.count("<pre") == 1 and "<p>Depois.</p>" in html


def test_figure_code_needs_a_figure_before_it() -> None:
    assert "sem uma figura logo antes" in problems("Texto.\n\n```python figura\nx\n```\n")[0]


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("![Barras](a.png)", "figura 1 sem legenda"),
        ('![](a.png "Legenda")', "imagem a.png sem texto alternativo"),
        ('Veja ![Barras](a.png "L") aqui.', "imagem a.png no meio do texto"),
        ('![Barras](https://x.org/a.png "L")', "use um arquivo da pasta do texto"),
        ('![Barras](../a.png "L")', "use um arquivo da pasta do texto"),
        ('![Barras](nada.png "L")', "arquivo não encontrado"),
        ('![Barras](a.gif "L")', "arquivo não encontrado"),
    ],
)
def test_figure_problems(tmp_path: Path, text: str, problem: str) -> None:
    Image.new("RGB", (8, 8)).save(tmp_path / "a.png")
    assert any(problem in p for p in problems(text, tmp_path))


def test_footnotes_come_apart_with_a_way_back() -> None:
    rendered = md("Um.[^a] Dois.[^b] Um de novo.[^a]\n\n[^a]: Primeira.\n[^b]: Segunda.\n")
    refs = re.findall(
        r'<a class="fn" id="([^"]+)" href="#(ref-\d)" aria-label="([^"]+)">', rendered.html
    )
    assert refs == [
        ("fn-1", "ref-1", "Nota 1"),
        ("fn-2", "ref-2", "Nota 2"),
        ("fn-1-2", "ref-1", "Nota 1"),
    ]
    assert "<ol" not in rendered.html
    assert rendered.notes.startswith(
        '<ol class="refs">\n<li id="ref-1" tabindex="-1"><span class="sec-num">1</span>'
    )
    assert re.findall(r'<a class="back" href="#([^"]+)"', rendered.notes) == [
        "fn-1",
        "fn-1-2",
        "fn-2",
    ]
    assert md("Sem notas.").notes == ""


def test_only_links_out_of_the_site_get_rel() -> None:
    html = md(
        "[a](https://doi.org/1) [b](https://exemplo.github.io/portfolio/x/) [c](#fig-1) [d](/x)"
    ).html
    assert re.findall(r'<a href="([^"]+)"( rel="noopener")?>', html) == [
        ("https://doi.org/1", ' rel="noopener"'),
        ("https://exemplo.github.io/portfolio/x/", ""),
        ("#fig-1", ""),
        ("/x", ""),
    ]
    assert "<a" not in md("[x](javascript:alert(1))").html


def test_headings_get_ids_and_feed_the_summary() -> None:
    rendered = md("## O *que* é\n\n### Detalhe\n\n## O que é\n")
    assert '<h2 id="o-que-e">O <em>que</em> é</h2>' in rendered.html
    assert '<h3 id="detalhe">' in rendered.html and '<h2 id="o-que-e-2">' in rendered.html
    assert rendered.headings == (Heading("o-que-e", "O que é"), Heading("o-que-e-2", "O que é"))
    assert "o texto começa no ##" in problems("# Título\n")[0]


POST = """---
title: Nota de teste
summary: Um resumo.
date: 2026-03-14
kind: note
---
{body}
"""


def test_renderer_uses_the_image_pipeline_and_names_the_file(content: Path, tmp_path: Path) -> None:
    folder = write(
        content, "posts/2026-03-14-nota/pt.md", POST.format(body='![Barras](a.png "Antes")')
    )
    Image.new("RGB", (600, 300)).save(folder.parent / "a.png")
    renderer = make_renderer(content, tmp_path / "dist")
    doc = load_site(content).posts[0].versions["pt"]
    html = renderer.markdown(doc).html
    assert re.search(
        r'<source type="image/webp" srcset="/portfolio/img/a-480\.\w+\.webp 480w', html
    )
    assert 'alt="Barras"' in html and 'width="600" height="300"' in html

    write(content, "posts/2026-03-14-nota/pt.md", POST.format(body="# Título"))
    doc = load_site(content).posts[0].versions["pt"]
    with pytest.raises(ContentError) as error:
        renderer.markdown(doc)
    assert error.value.problems[0].startswith("posts/2026-03-14-nota/pt.md: título de nível 1")


def test_folder_of_pages_is_a_scrolling_figure(tmp_path: Path) -> None:
    text = '[![O artigo](artigo/ "Role para ler")](https://anais.exemplo.org/1)\n'
    assert "a pasta não tem imagens" in problems(text, tmp_path)[0]
    (tmp_path / "artigo").mkdir()
    for n in (10, 2, 1):
        (tmp_path / "artigo" / f"p-{n}.png").touch()
    html = md(text, tmp_path).html
    assert '<a class="out__pdf" href="https://anais.exemplo.org/1" rel="noopener">' in html
    box = '<div class="pages" role="region" aria-label="O artigo" tabindex="0" '
    assert box + 'data-behavior="pages">' in html
    assert re.findall(r"<picture>([^<]+)</picture>", html) == [
        "p-1.png|Página 1 de 3",
        "p-2.png|Página 2 de 3",
        "p-10.png|Página 3 de 3",
    ]
