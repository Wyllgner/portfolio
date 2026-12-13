# Atalhos do projeto. Precisa do uv: https://docs.astral.sh/uv/
.PHONY: setup tools dev build test lint check site-check cv-check visual visual-update links clean

# Contêiner da comparação visual: o navegador desenha igual aqui e no CI. A versão é a do
# playwright do uv.lock; ao atualizar um, atualize o outro (tag e digest) e rode make visual-update.
VISUAL_IMAGE := mcr.microsoft.com/playwright/python:v1.65.3-noble@sha256:480ed4660a817474a498c4d4f8cd58871a6d4354e57aa048d8ed53c3f2cc17f6
VISUAL = docker run --rm --init --ipc=host --user "$$(id -u):$$(id -g)" \
	-e HOME=/tmp -e UV_PROJECT_ENVIRONMENT=/tmp/venv -e UV_CACHE_DIR=/uv-cache -e UV_LINK_MODE=copy \
	-e VISUAL_IMAGE=$(VISUAL_IMAGE) -e VISUAL_UPDATE \
	-v "$$(uv cache dir)":/uv-cache -v "$$(command -v uv)":/usr/local/bin/uv:ro -v "$(CURDIR)":/work -w /work \
	$(VISUAL_IMAGE) sh -c 'uv sync --locked --quiet && uv run --frozen pytest -m visual -p no:cacheprovider -q'

setup:  ## instala as dependências travadas e o pre-commit
	uv sync --locked
	uv run pre-commit install

tools:  ## ferramentas das checagens do site (Lighthouse, axe, Nu Html Checker) e o Chromium
	npm ci --ignore-scripts --no-audit --no-fund --prefix tools/checks
	uv run playwright install chromium

dev:  ## gera e serve em http://127.0.0.1:8000, regenerando ao salvar
	uv run python -m builder serve

build:  ## gera dist/
	uv run python -m builder build

test:  ## testes Python
	uv run pytest

lint:  ## estilo e formatação
	uv run ruff check .
	uv run ruff format --check .

check: lint build cv-check test site-check visual  ## tudo o que o CI confere

site-check: build  ## links, orçamento, HTML, axe e Lighthouse do dist/; precisa de make tools
	uv run python -m builder check
	java -jar tools/checks/node_modules/vnu-jar/build/dist/vnu.jar --errors-only --skip-non-html dist/
	uv run pytest -m browser
	uv run python -m scripts.lighthouse

cv-check:  ## avisa se os dados do CV mudaram depois dos PDFs (não falha)
	uv run python -m builder cv-check

links: build  ## confere se os links para fora do site ainda respondem (precisa de internet)
	uv run python -m scripts.links dist

visual:  ## compara as páginas com as referências aprovadas (tests/visual/refs), no contêiner; precisa de Docker
	$(VISUAL)

visual-update:  ## fotografa as páginas de novo como referência; confira as imagens antes do commit
	VISUAL_UPDATE=1 $(VISUAL)

clean:  ## apaga dist/
	rm -rf dist
