.PHONY: help install dev-install parse download prepare_plans dedup prepare lint typecheck test precommit run bot

# You can override PY on the command line, e.g.: make PY=./venv/Scripts/python.exe run
PY ?= python
PIP := $(PY) -m pip

help:
	@echo "Targets:"
	@echo "  install        - install runtime dependencies"
	@echo "  dev-install    - install dev deps (linters, pytest)"
	@echo "  parse          - parse example ITMO program pages into data/parsed"
	@echo "  download       - download study plan PDFs from .env into data/studyplans"
	@echo "  prepare_plans  - extract tables from PDFs into data/prepared"
	@echo "  dedup          - deduplicate parsed markdown into data/prepared"
	@echo "  prepare        - run: parse + download + prepare_plans + dedup"
	@echo "  lint           - ruff format check + ruff lint"
	@echo "  typecheck      - mypy type checking"
	@echo "  test           - run pytest"
	@echo "  precommit      - run all pre-commit hooks on repo"
	@echo "  run|bot        - start telegram bot"
	@echo "\nUsage: make prepare run   (full pipeline then launch bot)"

install:
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

dev-install:
	$(PIP) install -r requirements-dev.txt

parse:
	$(PY) -m src.parsing_clean

download:
	$(PY) -m src.download_plan

prepare_plans:
	$(PY) -m src.prepare_study_plans

dedup:
	$(PY) -m src.deduplicate

prepare: parse download prepare_plans dedup

lint:
	$(PY) -m ruff format --check .
	$(PY) -m ruff check .

typecheck:
	$(PY) -m mypy src

test:
	$(PY) -m pytest -q

precommit:
	$(PY) -m pre_commit run --all-files

bot run:
	$(PY) -m src.bot
