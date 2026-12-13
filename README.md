# portfolio

Código do meu site pessoal, sobre pesquisa e indústria em IA, em português e em inglês.

Um gerador pequeno em Python (`builder/`) lê os dados e os textos e grava o site em `dist/`, que o GitHub Pages publica. Quem visita recebe só HTML, CSS e JavaScript estáticos: sem framework, sem rastreamento e sem nada carregado de terceiros.

**Situação:** no ar em <https://wyllgner.github.io/portfolio/> com Início, Trajetória, Publicações e Para recrutadores, nos dois idiomas. Projetos e Blog estão prontos e entram no ar junto com o conteúdo real.

## Rodar no seu computador

Precisa do [uv](https://docs.astral.sh/uv/) e do Python 3.12; para `make check`, também de Node, Java e Docker.

```sh
make setup          # instala as dependências travadas e o pre-commit
make dev            # serve em http://127.0.0.1:8000/portfolio/ e regenera ao salvar
                    # e mostra as amostras em /portfolio/_kit/, que nunca vão para o site
make build          # gera dist/
make test           # testes
make tools          # uma vez: Lighthouse, axe, Nu Html Checker e o Chromium
make check          # tudo o que o CI confere: estilo, build, testes e as checagens do site gerado
make visual         # compara as páginas com as referências aprovadas (no Docker)
make visual-update  # aprova uma mudança visual: fotografa as páginas de novo como referência
make links          # confere se os links para fora do site ainda respondem
```

Para comparar com o protótipo, aponte para a pasta dele: `PROTOTIPOS=/caminho/para/design make dev`. A página `/_kit/` mostra cores, tipos, botões, raios, espaços e sombras ao lado do protótipo do celular.

## Como uma mudança vai ao ar

Nada entra direto na `main`. Toda mudança segue o mesmo caminho:

1. Crie uma branch: `git switch -c content/nome-curto` para conteúdo, `fix/…` ou `feat/…` para código.
2. Mude, confira com `make dev` e rode `make check` (ou pelo menos `make test`).
3. Faça commit, `git push -u origin content/nome-curto` e abra o PR.
4. O CI roda as mesmas checagens do `make check`. Com ele verde, faça o merge com **Rebase and merge**, a única opção liberada.
5. O merge publica sozinho: o workflow `deploy` gera o site e põe no ar em cerca de um minuto.

Depois de publicar uma página nova ou mudar o cartão de compartilhamento, o LinkedIn pode continuar mostrando a prévia antiga; o [Post Inspector](https://www.linkedin.com/post-inspector/) força uma leitura nova.

## Publicar um post

1. Crie a pasta `content/posts/AAAA-MM-DD-slug/` com `pt.md`, `en.md` ou os dois, e as figuras dentro dela. O frontmatter e o que o texto aceita (seções, figuras, notas, matemática, código) estão em [`content/README.md`](content/README.md#posts).
2. **No primeiro post:** ponha `blog` em `published`, no `content/site.yaml`. É o que põe o Blog no menu, no Início e no RSS.
3. Veja em `make dev` (`/portfolio/blog/slug/`) e siga o caminho acima.

O endereço, o tempo de leitura, o cartão de compartilhamento, o RSS e o sitemap saem do build; não há nada para atualizar à mão.

## Publicar um projeto

1. Crie a pasta `content/projects/slug/` com `pt.md`, `en.md` ou os dois, e as figuras. A pasta `content/projects/exemplo/` serve de modelo; o frontmatter está em [`content/README.md`](content/README.md#projetos).
2. **No primeiro projeto real:** apague `content/projects/exemplo/` e ponha `projects` em `published`.
3. Sem texto abaixo do frontmatter, o projeto fica só no índice; com texto, ganha um estudo de caso.

## Atualizar o perfil e o CV

- **Situação:** `content/profile.yaml` guarda se estou aberto a propostas (`open_to_work`), o que busco, o regime, o prazo para começar e o cartão "Agora". Ao trocar o cartão, mude também o mês em `now.month`.
- **Emprego ou formação nova:** em `content/path.yaml`; `end` vazio quer dizer "atual". Anos de experiência e contagens saem do build.
- **Ferramentas, prêmios e publicações:** `tools.yaml`, `awards.yaml`, `publications.bib` e `publications.yaml`, com as regras em [`content/README.md`](content/README.md).
- **Foto:** troque `static/img/retrato.jpg`, ou ponha outro arquivo e aponte `photo.file` para ele. O pre-commit recusa foto com localização (GPS). Os cartões de compartilhamento se refazem sozinhos.
- **CV:** o LaTeX fica fora deste repositório. Depois de mudar os dados, recompile e copie `cv-pt.pdf` e `cv-en.pdf` para `static/cv/`. O `make cv-check` (e o CI) avisam quando os dados mudaram depois dos PDFs. A data de "atualizado em" vem do último commit dos dados.

Mudar o conteúdo não mexe na comparação visual: ela usa uma cópia congelada do conteúdo.

## Comparação visual

O `make visual` fotografa cada tipo de página em 390, 820, 1024 e 1440 px no contêiner do Playwright, a partir da cópia congelada em `tests/visual/content/`, e compara com `tests/visual/refs/`. Ela só falha quando o visual muda: templates, CSS, JS ou o gerador.

- **Quando falha:** abra `test-results/visual/index.html`. Ele mostra a referência, a imagem atual e a diferença, com os pixels mudados em vermelho, lado a lado. No CI, a mesma pasta vai para o artefato `comparacao-visual`, na página da execução.
- **Se a mudança foi de propósito:** rode `make visual-update`, confira as imagens no diff do PR (o GitHub mostra o antes e o depois) e faça commit delas.

## Manutenção

- **Links externos:** toda segunda, o workflow `links` confere os links para fora do site (DOIs, perfis, repositórios). Se algum quebrar, ele abre a issue "Links externos quebrados" com a lista e as páginas onde cada link aparece; quando todos voltam a responder, ele comenta e fecha a issue. LinkedIn e outros sites que recusam robôs aparecem só no relatório da execução, como "não deu para conferir". O GitHub pausa workflows agendados depois de 60 dias sem atividade no repositório; se isso acontecer, reative o `links` na aba Actions.
- **Dependabot:** toda semana ele abre PRs das dependências Python, das ferramentas de checagem e das actions, sempre esperando 7 dias depois de cada versão nova. Com o CI verde, faça o merge.
- **Playwright:** quando o Dependabot sobe o `playwright`, a comparação visual falha até a imagem do contêiner acompanhar. Troque a tag e o digest de `VISUAL_IMAGE` no `Makefile`; o digest sai de `docker pull mcr.microsoft.com/playwright/python:vX.Y.Z-noble` seguido de `docker image inspect --format '{{index .RepoDigests 0}}' mcr.microsoft.com/playwright/python:vX.Y.Z-noble`. Depois rode `make visual-update`, caso o navegador novo desenhe diferente.
- **uv no CI:** os workflows fixam a versão do uv e o sha256 dela; mude os dois juntos.

## Pastas

| Pasta | O que tem |
|---|---|
| `content/` | os dados e os textos do site; as regras estão em [`content/README.md`](content/README.md) |
| `templates/` | as páginas, em Jinja; todo link passa por `url()`, nunca começa com `/` |
| `static/` | CSS (por camadas), JS, fontes com as licenças, ícones e imagens originais; o build põe hash nos nomes |
| `static/cv/` | `cv-pt.pdf` e `cv-en.pdf`; o build deixa só título e autor nos metadados e publica em `cv/<nome>-cv-<idioma>.pdf` |
| `i18n/` | os textos da interface, `pt.yaml` e `en.yaml`, com as mesmas chaves |
| `builder/` | o gerador: `python -m builder build`, `serve`, `check` ou `cv-check`; os cartões de compartilhamento são desenhados em `builder/og.py` |
| `tests/` | testes do gerador; `tests/browser/` no navegador (axe e comportamentos); `tests/visual/` a comparação visual |
| `scripts/` | o hook do pre-commit que recusa GPS nas imagens, o Lighthouse do CI e o relatório de links externos |
| `tools/checks/` | Lighthouse, axe e Nu Html Checker, travados no `package-lock.json` |
| `.github/` | CI, publicação, relatório semanal de links e Dependabot |
| `dist/` | o site gerado; não vai para o git |

## Segurança

- Uma política de segurança (CSP) em toda página permite só arquivos do próprio site. Nada de script, estilo ou evento escrito dentro do HTML; o único `<script>` sem arquivo é o JSON-LD, que é dado e o navegador não executa.
- As dependências ficam travadas por hash no `uv.lock` e no `package-lock.json`, e as actions, pelo SHA.
- Antes de cada commit, o pre-commit procura segredos (gitleaks) e chaves privadas, recusa arquivos acima de 5 MB e recusa imagens com localização (GPS) nos metadados.

## Licenças

| O quê | Licença |
|---|---|
| Código | MIT, em [`LICENSE`](LICENSE) |
| Textos do site | CC BY 4.0, em [`LICENSE-CONTENT.md`](LICENSE-CONTENT.md) |
| Fontes | SIL Open Font License 1.1, ao lado de cada fonte |
| Fotos e CV | todos os direitos reservados |
