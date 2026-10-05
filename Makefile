.PHONY: up down seed test lint typecheck eval eval-smoke eval-ablation eval-regression migrate demo

eval-regression:
	cd backend && uv run python -m nexus.evals.runner --check-regression || python -m nexus.evals.runner --check-regression

up:
	docker compose up -d --build
down:
	docker compose down -v
logs:
	docker compose logs -f api

migrate:
	cd backend && uv run alembic upgrade head || python -m alembic upgrade head

seed:
	cd backend && uv run python -m nexus.seed_demo --seed 42 || python -m nexus.seed_demo --seed 42

test:
	cd backend && uv run pytest -q || python -m pytest -q

lint:
	cd backend && uv run ruff check src tests || python -m ruff check src tests
	cd backend && uv run ruff format --check src tests || true

typecheck:
	cd backend && uv run mypy --strict src/nexus/sql_safety src/nexus/governance src/nexus/domain || python -m mypy --strict src/nexus/sql_safety src/nexus/governance src/nexus/domain

eval:
	cd backend && uv run python -m nexus.evals.runner --suite golden --config full || python -m nexus.evals.runner --suite golden --config full

eval-smoke:
	cd backend && uv run python -m nexus.evals.runner --suite golden --limit 10 --config full || python -m nexus.evals.runner --suite golden --limit 10 --config full

eval-ablation:
	cd backend && uv run python -m nexus.evals.runner --ablation || python -m nexus.evals.runner --ablation

demo:
	@echo "Run scenarios in demo/scenarios.md against http://localhost:3000/ask"

evidence:
	cd backend && uv run python scripts/final_evidence.py || python scripts/final_evidence.py
