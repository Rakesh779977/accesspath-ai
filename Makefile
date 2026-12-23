.PHONY: api web test lint

api:
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

web:
	cd frontend && npm run dev -- --host 0.0.0.0

test:
	cd backend && python -m pytest -q

lint:
	cd backend && ruff check app tests scripts
