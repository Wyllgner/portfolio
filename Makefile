# Atalhos do projeto. Precisa do uv: https://docs.astral.sh/uv/
.PHONY: setup tools dev build test lint check site-check cv-check og clean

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

check: lint build cv-check test site-check  ## tudo o que o CI confere

site-check: build  ## links, orçamento, HTML, axe e Lighthouse do dist/; precisa de make tools
	uv run python -m builder check
	java -jar tools/checks/node_modules/vnu-jar/build/dist/vnu.jar --errors-only --skip-non-html dist/
	uv run pytest -m browser
	uv run python -m scripts.lighthouse

cv-check:  ## avisa se os dados do CV mudaram depois dos PDFs (não falha)
	uv run python -m builder cv-check

og:  ## fotografa o cartão de compartilhamento em static/img/og-pt.jpg e og-en.jpg; precisa de make tools
	uv run python -m scripts.og

clean:  ## apaga dist/
	rm -rf dist
