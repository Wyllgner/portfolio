"""Markdown de posts e projetos em HTML (seção 3.9 do plano).

HTML bruto desligado; matemática em MathML; código realçado pelo Pygments, por classes;
imagem sozinha num parágrafo vira figura numerada com legenda; notas de rodapé saem à parte,
para o template pôr no fim; links para fora do site levam rel="noopener".
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from html import escape
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlsplit
from xml.etree.ElementTree import tostring
from xml.sax.saxutils import unescape

from latex2mathml.converter import convert_to_element
from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML
from markdown_it.rules_core import StateCore
from markdown_it.token import Token
from markdown_it.utils import EnvType, OptionsDict
from markupsafe import Markup
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.footnote import footnote_plugin
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

from builder.assets import PAGE_QUALITY
from builder.career import slug

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
FIGURE_CODE = {"figura", "figure"}  # ```python figura logo após a figura: o código dela
# Só \href, \class e \style geram estes atributos: link e estilo ficam fora da fórmula
MATH_REFUSED = ("href", "class", "style", "id")
LOOSE_AMP = re.compile(r"&(?!#x?[0-9a-fA-F]+;)")


class MarkdownError(Exception):
    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("\n".join(problems))


@dataclass(frozen=True)
class Labels:
    """Textos que o HTML gerado precisa, no idioma do documento."""

    figure: str  # "Figura": a legenda começa por "Figura 1."
    note: str  # "Nota {n}": o nome do link da nota para o leitor de tela
    back: str  # "Voltar ao texto"
    show_code: str  # "Ver código": o código que fez a figura
    hide_code: str  # "Ocultar código"
    page: str  # "Página {n} de {total}": o texto alternativo de cada página de um PDF
    open_pdf: str  # "Abrir PDF"


@dataclass(frozen=True)
class Heading:
    id: str
    text: str


@dataclass(frozen=True)
class Rendered:
    html: Markup
    notes: Markup  # vazio quando não há notas
    headings: tuple[Heading, ...]  # os ## do texto, para o sumário


@dataclass
class _Env:
    folder: Path
    picture: Callable[..., str]
    labels: Labels
    icons: str
    site_host: str
    problems: list[str]
    headings: list[Heading]
    ids: set[str]
    figures: int = 0
    equations: int = 0


def render(
    text: str,
    *,
    folder: Path,
    picture: Callable[..., str],
    labels: Labels,
    icons: str,
    site_url: str,
) -> Rendered:
    """folder: a pasta do .md, de onde vêm as figuras. picture(arquivo, alt): o <picture> dela.
    icons: o endereço do icons.svg. site_url: links para outro endereço são externos."""
    state = _Env(folder, picture, labels, icons, urlsplit(site_url).netloc, [], [], set())
    env: EnvType = {"site": state}
    tokens = _PARSER.parse(text, env)
    split = next((i for i, t in enumerate(tokens) if t.type == "footnote_block_open"), len(tokens))
    body = _PARSER.renderer.render(tokens[:split], _PARSER.options, env)
    notes = (
        _PARSER.renderer.render(tokens[split:], _PARSER.options, env) if split < len(tokens) else ""
    )
    if state.problems:
        raise MarkdownError(state.problems)
    return Rendered(Markup(body), Markup(notes), tuple(state.headings))


def _site(env: EnvType) -> _Env:
    return env["site"]


def _unique(state: _Env, base: str) -> str:
    anchor, n = base, 1
    while anchor in state.ids:
        n += 1
        anchor = f"{base}-{n}"
    state.ids.add(anchor)
    return anchor


def _structure(core: StateCore) -> None:
    """Dá id aos títulos e transforma a imagem sozinha num parágrafo em figura."""
    state = _site(core.env)
    tokens = core.tokens
    for i, token in enumerate(tokens):
        if token.type == "heading_open":
            words = tokens[i + 1].children or []
            title = "".join(w.content for w in words if w.type in ("text", "code_inline")).strip()
            if token.tag == "h1":
                state.problems.append(f"título de nível 1 ({title!r}): o texto começa no ##")
            anchor = _unique(state, slug(title) or "secao")
            token.attrSet("id", anchor)
            if token.tag == "h2":
                state.headings.append(Heading(anchor, title))
        elif token.type == "paragraph_open" and (image := _lone_image(tokens[i + 1])):
            state.figures += 1
            pdf = _pages_link(tokens[i + 1])
            tokens[i + 1].children = [image]
            token.type, tokens[i + 2].type = "figure_open", "figure_close"
            token.meta = {
                "n": state.figures,
                "caption": str(image.attrGet("title") or ""),
                "pdf": pdf,
            }
            image.meta = {"figure": True}
            after = tokens[i + 3] if i + 3 < len(tokens) else None
            if after and after.type == "fence" and _title(after) in FIGURE_CODE:
                token.meta["code"] = after
                after.type = "figure_code"


def _lone_image(inline: Token) -> Token | None:
    children = [
        c for c in inline.children or [] if not (c.type == "text" and not c.content.strip())
    ]
    if _pages_link(inline):
        return children[1]
    return children[0] if len(children) == 1 and children[0].type == "image" else None


def _pages_link(inline: Token) -> str:
    """O endereço do PDF em [![título](pasta/ "Legenda")](https://…): as páginas numa caixa."""
    children = [
        c for c in inline.children or [] if not (c.type == "text" and not c.content.strip())
    ]
    if [c.type for c in children] != ["link_open", "image", "link_close"]:
        return ""
    if not str(children[1].attrGet("src") or "").endswith("/"):
        return ""
    return str(children[0].attrGet("href") or "")


def _figure_open(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    """Com um bloco ```python figura logo depois, a figura leva o código que a fez, recolhido."""
    state = _site(env)
    n, caption = tokens[idx].meta["n"], tokens[idx].meta["caption"].strip()
    if not caption:
        state.problems.append(f'figura {n} sem legenda: ![texto alternativo](arquivo "Legenda")')
    anchor = _unique(state, f"fig-{n}")
    cap = f'<span class="cap"><b>{escape(state.labels.figure)} {n}.</b> {escape(caption)}</span>'
    code = tokens[idx].meta.get("code")
    if pdf := tokens[idx].meta["pdf"]:
        return (
            f'<figure class="out" id="{anchor}">\n<figcaption class="out-head">{cap}'
            f'<a class="out__pdf" href="{escape(pdf)}" rel="noopener">'
            f'<svg class="icon" aria-hidden="true"><use href="{state.icons}#i-doc2"></use></svg>'
            f"{escape(state.labels.open_pdf)}</a></figcaption>\n"
        )
    if code is None:
        return (
            f'<figure class="out" id="{anchor}">\n<figcaption class="out-head">{cap}</figcaption>\n'
        )
    labels, src = state.labels, f"{anchor}-src"
    button = (
        f'<button type="button" class="out__reveal" aria-expanded="false" aria-controls="{src}">'
        f'<svg class="icon" aria-hidden="true"><use href="{state.icons}#i-code"></use></svg>'
        f'<span class="out__show">{escape(labels.show_code)}</span>'
        f'<span class="out__hide">{escape(labels.hide_code)}</span></button>'
    )
    pre = _pre(state, code.content, code.info.split()[0])
    return (
        f'<figure class="out out--code" id="{anchor}">\n<figcaption class="out-head">{cap}{button}'
        f'</figcaption>\n<div class="out__src" id="{src}"><div>{pre}</div></div>\n'
    )


def _figure_close(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    return "\n</figure>\n"


def _image(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    state = _site(env)
    token = tokens[idx]
    src = str(token.attrGet("src") or "")
    alt = self.renderInlineAsText(token.children or [], options, env).strip()
    if not token.meta.get("figure"):
        state.problems.append(f"imagem {src} no meio do texto: deixe-a sozinha num parágrafo")
        return ""
    path = PurePosixPath(src)
    if urlsplit(src).scheme or path.is_absolute() or ".." in path.parts:
        state.problems.append(f"imagem {src}: use um arquivo da pasta do texto")
        return ""
    if src.endswith("/"):
        return _pages(state, state.folder / path, src, alt)
    if path.suffix.lower() not in IMAGE_SUFFIXES or not (state.folder / path).is_file():
        state.problems.append(f"imagem {src}: arquivo não encontrado (jpg, png ou webp)")
        return ""
    if not alt:
        state.problems.append(f"imagem {src} sem texto alternativo")
    return state.picture(state.folder / path, alt)


def _pages(state: _Env, folder: Path, src: str, alt: str) -> str:
    """As páginas de um PDF, uma imagem cada, numa caixa que rola."""
    files = sorted(
        (f for f in folder.glob("*") if f.suffix.lower() in IMAGE_SUFFIXES),
        key=lambda f: (len(f.stem), f.stem),
    )
    if not files:
        state.problems.append(f"páginas {src}: a pasta não tem imagens (jpg, png ou webp)")
    if not alt:
        state.problems.append(f"páginas {src} sem texto alternativo")
    pages = "\n".join(
        state.picture(file, state.labels.page.format(n=n, total=len(files)), PAGE_QUALITY)
        for n, file in enumerate(files, 1)
    )
    return (
        f'<div class="pages" role="region" aria-label="{escape(alt)}" tabindex="0" '
        f'data-behavior="pages">{pages}</div>'
    )


def _title(token: Token) -> str:
    return token.info.strip().partition(" ")[2].strip()


def _pre(state: _Env, content: str, lang: str) -> str:
    body = escape(content)
    if lang:
        try:
            body = highlight(content, get_lexer_by_name(lang), HtmlFormatter(nowrap=True))
        except ClassNotFound:
            state.problems.append(
                f"bloco de código em {lang!r}: linguagem que o Pygments não conhece"
            )
    language = f' class="language-{escape(lang)}"' if lang else ""
    return f'<pre class="code" tabindex="0"><code{language}>{body.rstrip()}</code></pre>'


def _figure_code(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    return ""


def _code(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    state = _site(env)
    token = tokens[idx]
    lang, title = token.info.strip().partition(" ")[0], _title(token)
    if title in FIGURE_CODE:
        state.problems.append(f"bloco ```{lang} {title} sem uma figura logo antes")
    pre = _pre(state, token.content, lang)
    if not title:
        return pre + "\n"
    return (
        f'<figure class="codecell">\n<figcaption class="out-head"><span class="cap">'
        f"{escape(title)}</span></figcaption>\n{pre}\n</figure>\n"
    )


def _math_inline(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    return _mathml(_site(env), tokens[idx].content, "inline")


def _math_block(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    """Equação em destaque, numerada. Com rótulo ($$ … $$ (nome)), o id é eq-nome."""
    state = _site(env)
    state.equations += 1
    token = tokens[idx]
    label = slug(token.info) if token.type == "math_block_label" else ""
    anchor = _unique(state, f"eq-{label or state.equations}")
    math = _mathml(state, token.content, "block")
    return (
        f'<div class="eq" id="{anchor}"><div class="eq-m">{math}</div>'
        f'<span class="eq-n">({state.equations})</span></div>\n'
    )


def _mathml(state: _Env, latex: str, display: str) -> str:
    formula = latex.strip()
    try:
        math = convert_to_element(formula, display=display)
    except Exception as error:  # o latex2mathml não tem uma exceção só
        state.problems.append(f"matemática {formula!r}: {error}")
        return ""
    for element in math.iter():
        if any(name in element.attrib for name in MATH_REFUSED):
            state.problems.append(f"matemática {formula!r}: \\href, \\class e \\style não valem")
            return ""
        element.text, element.tail = _math_text(element.text), _math_text(element.tail)
        for name, value in list(element.attrib.items()):
            element.set(name, _math_text(value))
    # Como o latex2mathml: o unescape devolve as referências &#x…; que ele pôs no texto. O que
    # veio da fórmula já foi escapado acima, então "<" de um \text{} continua texto.
    return unescape(tostring(math, encoding="unicode"))


def _math_text(text: str | None) -> str | None:
    if text is None:
        return None
    return LOOSE_AMP.sub("&amp;", text).replace("<", "&lt;").replace(">", "&gt;")


def _link_open(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    token = tokens[idx]
    href = urlsplit(str(token.attrGet("href") or ""))
    if href.scheme in ("http", "https") and href.netloc != _site(env).site_host:
        token.attrSet("rel", "noopener")
    return self.renderToken(tokens, idx, options, env)


def _table_open(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    return '<div class="tabwrap" tabindex="0"><table class="data">\n'


def _table_close(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    return "</table></div>\n"


def _note_number(token: Token) -> tuple[int, str]:
    n = token.meta["id"] + 1
    sub = token.meta.get("subId", 0)
    return n, f"fn-{n}" + (f"-{sub + 1}" if sub else "")


def _footnote_ref(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    n, anchor = _note_number(tokens[idx])
    label = escape(_site(env).labels.note.format(n=n))
    return (
        f'<sup class="fn-wrap"><a class="fn" id="{anchor}" href="#ref-{n}" '
        f'aria-label="{label}">{n}</a></sup>'
    )


def _footnote_open(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    n = tokens[idx].meta["id"] + 1
    return f'<li id="ref-{n}" tabindex="-1"><span class="sec-num">{n}</span>'


def _footnote_anchor(
    self: RendererHTML, tokens: list[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    state = _site(env)
    _, anchor = _note_number(tokens[idx])
    return (
        f' <a class="back" href="#{anchor}" aria-label="{escape(state.labels.back)}">'
        f'<svg class="icon" aria-hidden="true"><use href="{state.icons}#i-up"></use></svg></a>'
    )


def _fixed(html: str) -> Callable[..., str]:
    return lambda self, tokens, idx, options, env: html


def _parser() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": False, "typographer": True})
    md.enable(["table", "strikethrough", "replacements", "smartquotes"])
    # Sem espaço depois do $ e sem número logo antes: "R$ 10 e R$ 20" continua texto
    md.use(dollarmath_plugin, allow_labels=True, allow_space=False, allow_digits=False)
    md.use(footnote_plugin)
    md.core.ruler.push("site_structure", _structure)
    rules: dict[str, Any] = {
        "figure_open": _figure_open,
        "figure_close": _figure_close,
        "image": _image,
        "fence": _code,
        "figure_code": _figure_code,
        "code_block": _code,
        "math_inline": _math_inline,
        "math_block": _math_block,
        "math_block_label": _math_block,
        "link_open": _link_open,
        "table_open": _table_open,
        "table_close": _table_close,
        "footnote_ref": _footnote_ref,
        "footnote_block_open": _fixed('<ol class="refs">\n'),
        "footnote_block_close": _fixed("</ol>\n"),
        "footnote_open": _footnote_open,
        "footnote_close": _fixed("</li>\n"),
        "footnote_anchor": _footnote_anchor,
    }
    for name, rule in rules.items():
        md.add_render_rule(name, rule)
    return md


_PARSER = _parser()
