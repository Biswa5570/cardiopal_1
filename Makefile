.PHONY: help setup backend frontend test docker-up docker-down seed

help:
	@echo "CardioPal Development Commands"
	@echo "  make setup      - Install backend & frontend dependencies"
	@echo "  make seed       - Initialize & seed database"
	@echo "  make backend    - Start FastAPI backend server"
	@echo "  make frontend   - Start Next.js frontend server"
	@echo "  make test       - Run backend and frontend tests"
	@echo "  make docker-up  - Start full stack with Docker Compose"
	@echo "  make docker-down- Stop Docker Compose stack"

setup:
	cd backend && uv venv .venv && uv pip install --python .venv -r requirements.txt
	cd frontend && npm install

seed:
	cd backend && .venv/Scripts/python -m scripts.seed_db

backend:
	cd backend && .venv/Scripts/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend:
	cd frontend && npm run dev

test:
	cd backend && .venv/Scripts/pytest -v
	cd frontend && npm run test

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
