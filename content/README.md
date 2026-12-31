# Dados do site

Tudo que o site mostra sobre mim sai daqui. O build valida cada arquivo e, se algo estiver errado, para e diz o arquivo e o campo.

| Arquivo | O que guarda |
|---|---|
| `site.yaml` | endereço do site, seções publicadas e a ordem do menu e da barra de abas |
| `profile.yaml` | nome, cargo, cidade, foto, apresentação, cartão "Agora", o que busco, contato, idiomas |
| `path.yaml` | experiência e formação, com a faixa: `research` ou `industry` |
| `tools.yaml` | ferramentas (nível e ano em que comecei), métodos e áreas |
| `awards.yaml` | prêmios; `publication` liga o prêmio a uma chave do `.bib`; sem artigo, `kind: competition` põe o prêmio em "Em competições" (o padrão é "Outras distinções") |
| `publications.bib` | as publicações, em BibTeX |
| `publications.yaml` | o que o BibTeX não diz, pela chave: `kind`, `highlight`, `venue`, `why`, `pdf` (`https://…` ou um `.pdf` de `static/`, ex.: `pdf/artigo.pdf`) |
| `projects/<slug>/` | `pt.md` e/ou `en.md`, com frontmatter, e as imagens do projeto |
| `posts/<AAAA-MM-DD-slug>/` | `pt.md` e/ou `en.md`, com frontmatter, e as figuras |

## Como escrever

- **Dois idiomas:** todo texto aceita uma string, igual nos dois, ou `{ pt: …, en: … }`.
- **Datas:** `2022` ou `2022-03`; `end` vazio significa "atual". Nos posts, `date: 2026-03-14`, igual ao começo da pasta.
- **Formatação:** só *itálico* e [links](https://exemplo.com) em Markdown. HTML é recusado.
- **Aspas:** texto com `:` ou vírgula dentro de `{ }` vai entre aspas.
- **Números:** nada de digitar contagens ou anos de experiência; o build calcula.
- **Público:** este repositório é público. Nada de telefone, endereço, documento ou e-mail pessoal.
- **Foto:** o arquivo fica em `static/img/` e `photo.file` aponta para ele (`img/retrato.jpg`). O build gera as versões menores e tira os metadados delas, mas o arquivo em si também vai para o repositório: confira antes que ele não tem GPS (o pre-commit recusa).

## Endereço e seções

`url` é o endereço completo, terminado em `/`. O caminho dele (`/portfolio/` hoje, `/` com domínio próprio) vira o prefixo de todo link. Uma seção só ganha página, entra no menu e recebe links quando está em `published`.

No Início, cada seção publicada ganha seu bloco: os três projetos mais novos (o primeiro em destaque, com o link do estudo de caso), as quatro publicações revisadas mais recentes com os prêmios ao lado, a Trajetória e os três posts mais novos.

## Tipos de publicação

`kind` vem do tipo do BibTeX (`@article` → `journal`, `@inproceedings` → `conference`, `@incollection` → `chapter`). Use `publications.yaml` para `workshop`, `symposium` ou `abstract`. Contam como revisados por pares `journal`, `conference`, `workshop` e `symposium`; `pubstate = {accepted}` no `.bib` marca um artigo aceito, contado à parte.

## Projetos

Cada projeto é uma pasta `projects/slug/` com `pt.md`, `en.md` ou os dois, e as figuras. A pasta `projects/progsinais/` serve de modelo.

```markdown
---
title: Previsão de demanda
summary: O resultado em uma frase, com o número; aparece na descrição da página.
card: O que o projeto faz, em uma frase curta   # opcional; a frase do cartão no índice e no Início (sem ela, vale o summary)
scene: previsao       # opcional; a animação do cartão no índice e no Início, em templates/scenes/previsao.html
art: capa.png         # opcional; uma imagem de 1440×810 no lugar da animação
date: 2025-06-01      # ordena o índice; o ano aparece ao lado da área
area: Previsão        # aparece no cartão, por idioma
lane: research        # research ou industry
code: https://github.com/voce/repositorio   # opcional; mostra "Código no GitHub" e "Rode você mesmo"
paper: chave2025      # opcional; a chave do artigo em publications.bib; com `pdf` em publications.yaml, a página ganha o link do PDF
cover: grafico.png    # opcional; a figura do cartão quando não há scene, sempre com cover_alt
cover_alt: O que o gráfico mostra
---
```

- **Estudo de caso:** o texto abaixo do frontmatter. Sem texto, o projeto fica só no índice, sem página própria.
- **Animação (`scene`):** o que o sistema faz de verdade, em uns três segundos, em loop: um rastro, uma tabela, uma árvore. Texto e linhas finas sobre fundo escuro, sem ícones nem personagens; verde, vermelho e âmbar só para resultado. Parta de uma das cenas de `templates/scenes/`: as classes `b0` a `b8` dizem em que tempo cada peça entra. O desenho cabe entre 80 e 560 na horizontal e entre 36 e 324 na vertical, com letras de 26 ou mais. O estilo de cada peça é o do quadro final, que é o que aparece com movimento reduzido.
- **Capa (`art`):** a imagem do assunto do projeto, sem gráficos, para quando ainda não há animação. As bordas esquerda e direita somem nos cartões menores: deixe o que importa nos 1080 px do meio, com letras de 60 px ou mais. Se tiver texto, faça uma por idioma. Sem `scene` nem `art`, o cartão mostra a figura de `cover`.
- **Nome no cartão:** o título até os dois-pontos.
- **Resumo:** o que vem antes do primeiro `##` abre a página, com letra maior; ponha ali o resultado com o número.
- **Código de uma figura:** um bloco ```` ```python figura ```` logo depois da figura fica recolhido nela, atrás de "Ver código" (no celular, abre numa folha).
- **Tabela de resultados:** a primeira coluna é a métrica, a última é o seu método, em destaque; ponha as métricas em que ele perde também.
- **Limites:** uma lista no fim, com o que o método não resolve.

O resto do Markdown é o mesmo dos posts, abaixo.

## Posts

Cada post é uma pasta `posts/AAAA-MM-DD-slug/` com `pt.md`, `en.md` ou os dois. O endereço é o `slug` da pasta (`blog/intervalos/`, `en/blog/intervalos/`); um post sem tradução fica só no blog do seu idioma.

```markdown
---
title: Por que o intervalo de previsão mente
summary: Uma frase; vira o resumo do ensaio, a linha do índice, a descrição da página e o item do RSS.
date: 2026-03-14
kind: essay            # essay (ensaio), note (nota) ou activity (atividade)
keywords: [incerteza, calibração]   # opcional; só os ensaios mostram
cover: figura.png      # opcional; a capa do índice, sempre com cover_alt
cover_alt: Cobertura prometida contra cobertura real
---
```

No texto:

- **Seções:** `## Título` vira uma seção numerada; com duas ou mais, o post ganha sumário.
- **Figura:** uma imagem sozinha no parágrafo, com legenda: `![texto alternativo](figura.png "Legenda")`.
- **Artigo em páginas:** `[![Título](artigo/ "Legenda")](https://…)` mostra numa caixa que rola as imagens da pasta `artigo/`, uma por página, com o botão "Abrir PDF". Para gerar as imagens: `pdftoppm -png -scale-to-x 1440 -scale-to-y -1 artigo.pdf artigo/artigo`.
- **Notas:** `texto.[^1]` e, no fim, `[^1]: A nota.` Abrem no lugar e ficam listadas no fim do post.
- **Matemática:** `$c$` no meio da frase; `$$ … $$` em linhas próprias vira uma equação numerada, e `$$ (nome)` no fim dá a ela o endereço `#eq-nome`. `\href`, `\class` e `\style` não valem dentro da fórmula.
- **Código:** ```` ```python cobertura.py ```` com o nome do arquivo ganha cabeçalho e botão de copiar.
- **Tabelas:** a tabela do Markdown; a última coluna sai em destaque.

O tempo de leitura é calculado (200 palavras por minuto). O ensaio mais novo vira a capa do blog.

### Atividades

Minicurso, palestra, oficina ou evento: `kind: activity`. O post ganha uma ficha no topo e entra no filtro "Atividades" (`blog/#atividades`). Só `event` é obrigatório; os outros tipos de post não aceitam estes campos.

```markdown
---
title: Minicurso de agentes de IA
summary: O que ensinei, o que funcionou e o material para quem quiser repetir.
date: 2026-03-20                # a do post, igual à da pasta
kind: activity
event: Semana da Computação     # onde aconteceu
place: Porto Velho, RO
held: 2026-03-18                # o dia da atividade
hours: 4                        # carga horária, em horas inteiras
slides: https://…               # ou um .pdf de static/, ex.: pdf/minicurso.pdf
---
```
