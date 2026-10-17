# Poltektalent developer shortcuts.
# Uses a custom recipe prefix so recipes do not depend on hard tabs.
.RECIPEPREFIX = >
.DEFAULT_GOAL := help

PY ?= python
MANAGE ?= $(PY) manage.py

.PHONY: help install install-dev migrate makemigrations run test test-cov lint fmt \
        check shell superuser seed docker-build docker-up docker-down

help:
> @echo "Poltektalent - available targets:"
> @echo "  install       Install runtime dependencies"
> @echo "  install-dev   Install runtime + dev dependencies"
> @echo "  migrate       Apply database migrations"
> @echo "  makemigrations Create new migrations"
> @echo "  run           Run the development server"
> @echo "  test          Run the test suite"
> @echo "  test-cov      Run tests with coverage report"
> @echo "  lint          Lint with ruff"
> @echo "  fmt           Auto-fix/lint with ruff"
> @echo "  check         Run Django system checks"
> @echo "  shell         Open the Django shell"
> @echo "  superuser     Create a Django superuser"
> @echo "  seed          Seed demo data (requires DEBUG on)"
> @echo "  docker-build  Build the production image"
> @echo "  docker-up     Start the docker-compose stack"
> @echo "  docker-down   Stop the docker-compose stack"

install:
> $(PY) -m pip install -r requirements.txt

install-dev:
> $(PY) -m pip install -r requirements-dev.txt

migrate:
> $(MANAGE) migrate

makemigrations:
> $(MANAGE) makemigrations

run:
> $(MANAGE) runserver

test:
> $(MANAGE) test

test-cov:
> coverage run $(MANAGE) test && coverage report -m

lint:
> ruff check .

fmt:
> ruff check --fix .

check:
> $(MANAGE) check

shell:
> $(MANAGE) shell

superuser:
> $(MANAGE) createsuperuser

seed:
> $(MANAGE) seed_demo

docker-build:
> docker compose build

docker-up:
> docker compose up -d

docker-down:
> docker compose down
