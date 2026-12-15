# CardioPal Setup Guide (Windows, macOS, Linux)

## Option A: Local Development (SQLite Fallback, Zero External Credentials)

### Windows (PowerShell)
```powershell
# 1. Backend
cd backend
uv venv .venv
uv pip install --python .venv -r requirements.txt
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m scripts.seed_db
.venv\Scripts\uvicorn.exe app.main:app --reload --host 0.0.0.0 --port 8000

# 2. Frontend (in a second PowerShell terminal)
cd frontend
npm install
npm run dev
```

### macOS / Linux (bash/zsh)
```bash
# 1. Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m scripts.seed_db
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 2. Frontend (in a second terminal)
cd frontend
npm install
npm run dev
```

## Option B: Full Stack with Docker Compose (PostgreSQL + pgvector + Redis)

```bash
cp .env.example .env
docker compose up --build -d
```

Open `http://localhost:3000` (Frontend) and `http://localhost:8000/docs` (Backend OpenAPI).
