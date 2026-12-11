# Meridian Tower — FastAPI Backend (Step 1)

European Supply Chain Control Tower API built with **FastAPI**, **SQLAlchemy**, and **PostgreSQL (`pgvector`)** (with automatic local SQLite fallback for quick testing).

## 1. Create Python Virtual Environment & Install Dependencies

```bash
cd /home/jiya/Downloads/demo-project/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## 2. Database Options

### Option A: Zero-setup SQLite (default in `.env.example`)
Nothing extra needed—`meridian_local.db` is created and seeded with European supply chain data automatically on startup.

### Option B: PostgreSQL 16 + `pgvector` (via Docker)
```bash
docker compose up -d
```
Then update `DATABASE_URL` in `backend/.env`:
```env
DATABASE_URL=postgresql+psycopg2://meridian:meridian_dev@localhost:5432/meridian_tower
```

## 3. Run FastAPI Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Interactive API docs will be available at `http://localhost:8000/docs`.
