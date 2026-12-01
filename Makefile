.PHONY: install run dev worker migrate migration frontend-install frontend-dev frontend-build test clean

install:
	poetry install

run:
	poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000

dev:
	poetry run uvicorn app.main:app --reload

test:
	poetry run pytest

clean:
	find . -type d -name __pycache__ -not -path "./.venv/*" -prune -exec rm -rf {} +
	rm -rf .pytest_cache

worker:
	poetry run celery -A app.worker.celery_app worker --loglevel=info

frontend-install:
	cd frontend && npm install

frontend-dev:
	cd frontend && npm run dev

frontend-build:
	cd frontend && npm run build

migrate:
	poetry run alembic upgrade head

# Usage: make migration m="add foo column"
migration:
	poetry run alembic revision --autogenerate -m "$(m)"
