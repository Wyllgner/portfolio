# Atalhos do projeto. Precisa do uv: https://docs.astral.sh/uv/
.PHONY: setup tools dev build test lint check clean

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

check: lint build test  ## por enquanto estilo, build e testes; as checagens do site gerado entram na etapa 1.9

clean:  ## apaga dist/
	rm -rf dist
