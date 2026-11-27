PY ?= python3
VENV ?= .venv
PIP := $(VENV)/bin/pip
UVICORN := $(VENV)/bin/uvicorn
PYTEST := $(VENV)/bin/pytest

.RECIPEPREFIX = >

.PHONY: install dev test clean

install:
> $(PY) -m venv $(VENV)
> $(PIP) install --upgrade pip
> $(PIP) install -r requirements.txt

dev:
> $(UVICORN) app.main:app --reload --host 0.0.0.0 --port 8000

test:
> $(PYTEST) -q

clean:
> rm -rf $(VENV) .pytest_cache
> find . -type d -name __pycache__ -prune -exec rm -rf {} +
