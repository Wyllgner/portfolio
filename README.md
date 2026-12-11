# portfolio

Código do meu site pessoal, sobre pesquisa e indústria em IA, em português e em inglês.

Um gerador pequeno em Python (`builder/`) lê os dados e os textos e grava o site em `dist/`, que o GitHub Pages publica. Quem visita recebe só HTML, CSS e JavaScript estáticos: sem framework, sem rastreamento e sem nada carregado de terceiros.

**Situação:** em construção. Por enquanto o build gera só uma página "Em breve".

## Rodar no seu computador

Precisa do [uv](https://docs.astral.sh/uv/) e do Python 3.12.

```sh
make setup   # instala as dependências travadas e o pre-commit
make dev     # serve em http://127.0.0.1:8000 e regenera ao salvar
make build   # gera dist/
make test    # testes
make check   # estilo, build e testes
```

## Pastas

| Pasta | O que tem |
|---|---|
| `builder/` | o gerador: `python -m builder build` ou `serve` |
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
