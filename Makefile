.PHONY: setup backend frontend test lint

setup:            ## Install backend + frontend dependencies
	cd backend && pip install -r requirements-dev.txt
	cd frontend && npm install

backend:          ## Run FastAPI backend (http://localhost:8000)
	cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8000

frontend:         ## Run React dev server (http://localhost:5173)
	cd frontend && npm run dev

test:             ## Run backend unit tests
	cd backend && python -m pytest tests/ -v

lint:
	cd backend && ruff check app tests
