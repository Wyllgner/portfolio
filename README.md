# portfolio

Código do meu site pessoal, sobre pesquisa e indústria em IA, em português e em inglês.

Um gerador pequeno em Python (`builder/`) lê os dados e os textos e grava o site em `dist/`, que o GitHub Pages publica. Quem visita recebe só HTML, CSS e JavaScript estáticos: sem framework, sem rastreamento e sem nada carregado de terceiros.

**Situação:** em construção. O build valida os dados de `content/` e gera a página "Em breve" em português e em inglês; as outras seções entram conforme ficam prontas.

## Rodar no seu computador

Precisa do [uv](https://docs.astral.sh/uv/) e do Python 3.12.

```sh
make setup   # instala as dependências travadas e o pre-commit
make dev     # serve em http://127.0.0.1:8000/portfolio/ e regenera ao salvar
             # e mostra as amostras em /portfolio/_kit/, que nunca vão para o site
make build   # gera dist/
make test    # testes
make tools   # uma vez: Lighthouse, axe, Nu Html Checker e o Chromium (precisa de Node e Java)
make check   # tudo o que o CI confere: estilo, build, testes e as checagens do site gerado
make visual  # compara as páginas com as referências aprovadas (precisa de Docker)
```

A comparação visual fotografa cada tipo de página em 390, 820, 1024 e 1440 px no contêiner do Playwright, a partir de uma cópia congelada do conteúdo (`tests/visual/content/`), e compara com `tests/visual/refs/`. Se uma mudança visual for de propósito, rode `make visual-update`, confira as imagens no diff do PR e faça commit delas. Quando falha, abra `test-results/visual/index.html`: ele mostra a referência, a imagem atual e a diferença (pixels mudados em vermelho) lado a lado. No CI, a mesma pasta vai para o artefato `comparacao-visual`.

Para comparar com o protótipo, aponte para a pasta dele: `PROTOTIPOS=/caminho/para/design make dev`. A página `/_kit/` mostra cores, tipos, botões, raios, espaços e sombras ao lado do protótipo do celular.

## Pastas

| Pasta | O que tem |
|---|---|
| `content/` | os dados e os textos do site; as regras estão em [`content/README.md`](content/README.md) |
| `templates/` | as páginas, em Jinja; todo link passa por `url()`, nunca começa com `/` |
| `static/` | CSS (por camadas), JS, fontes com as licenças, ícones e imagens originais; o build põe hash nos nomes |
| `static/cv/` | `cv-pt.pdf` e `cv-en.pdf`, compilados do LaTeX (que fica fora deste repositório); o build deixa só título e autor nos metadados e publica em `cv/<nome>-cv-<idioma>.pdf`. `make cv-check` avisa se os dados mudaram depois deles |
| `i18n/` | os textos da interface, `pt.yaml` e `en.yaml`, com as mesmas chaves |
| `builder/` | o gerador: `python -m builder build`, `serve`, `check` ou `cv-check` |
| `tests/` | testes do gerador e dos hooks |
| `scripts/` | hooks do pre-commit |
| `dist/` | o site gerado; não vai para o git |

## Segurança

- Uma política de segurança (CSP) em toda página permite só arquivos do próprio site. Nada de script, estilo ou evento escrito dentro do HTML.
- As dependências ficam travadas por hash no `uv.lock`.
- Antes de cada commit, o pre-commit procura segredos (gitleaks) e chaves privadas, recusa arquivos acima de 5 MB e recusa imagens com localização (GPS) nos metadados.

## Licenças

| O quê | Licença |
|---|---|
| Código | MIT, em [`LICENSE`](LICENSE) |
| Textos do site | CC BY 4.0, em [`LICENSE-CONTENT.md`](LICENSE-CONTENT.md) |
| Fontes | SIL Open Font License 1.1, ao lado de cada fonte |
| Fotos e CV | todos os direitos reservados |
