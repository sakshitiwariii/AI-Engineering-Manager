# AI Engineering Manager

Production-grade SaaS for autonomous repository analysis. Upload a repo or connect GitHub, run multi-agent analysis, and generate engineering reports.

## Prerequisites

- Docker & Docker Compose
- OpenAI API key (for agent analysis) or Gemini-compatible OpenAI model access

## Quick Start

1. **Copy environment variables**

   ```bash
   cp .env.example .env
   ```

   Edit `.env` and set `OPENAI_API_KEY` and optionally `OPENAI_MODEL=gemini-1.5`.

2. **Start all services**

   ```bash
   docker compose up --build
   ```

   | Service  | URL                          |
   |----------|------------------------------|
   | Frontend | http://localhost:3000        |
   | Backend  | http://localhost:8000        |
   | API docs | http://localhost:8000/docs   |
   | Health   | http://localhost:8000/api/v1/health |

3. **Register & use**

   Open the frontend, create an account, create a project, add a repository, and start an analysis.

## Local Development (without Docker)

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Start PostgreSQL locally, then:
export DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/ai_engineering_manager
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1` in `.env.local`.

## Project Structure

```
├── backend/          # FastAPI + SQLAlchemy async API
│   ├── app/
│   │   ├── api/      # Route handlers
│   │   ├── core/     # Config, security, logging
│   │   ├── models/   # SQLAlchemy ORM models
│   │   ├── schemas/  # Pydantic v2 schemas
│   │   ├── services/ # Business logic
│   │   └── repositories/
│   └── alembic/      # Database migrations
├── frontend/         # Next.js 15 + React 19 UI
└── docker-compose.yml
```

## Running Tests

```bash
cd backend
pytest
```
