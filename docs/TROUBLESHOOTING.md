# CardioPal Troubleshooting Guide

## 1. Backend fails to connect to PostgreSQL
By default, `USE_SQLITE_FALLBACK=true` automatically falls back to `backend/cardiopal.db` if PostgreSQL is unreachable. Ensure `DATABASE_URL` in `.env` is valid if you want PostgreSQL, or start Postgres via `docker compose up postgres -d`.

## 2. Missing `OPENAI_API_KEY`
No action required for demonstration: CardioPal automatically activates **Demo AI Mode (Deterministic Fallback)** and indicates this in the top bar and Settings page.

## 3. WebSocket shows "Polling" instead of "Live"
Ensure the backend is running on port `8000` and `NEXT_PUBLIC_WS_URL=ws://localhost:8000`. Even when WebSocket is disconnected, the frontend automatically polls REST endpoints every 8 seconds and reconnects when the backend returns.

## 4. Database appears empty
Run the migration and seed command from `backend/`:
```powershell
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m scripts.seed_db
```

## 5. Playwright E2E browsers missing
Install Chromium once from `frontend/`:
```powershell
npx playwright install chromium
```
