# ProcureHub

ProcureHub is a B2B procurement portal built for the HCLTech AI Commerce Hackathon.

## Stack

- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16 + pgvector
- Frontend: React 19, Vite
- AI: LangGraph, a deterministic offline mock provider, optional OpenAI-compatible provider
- Infrastructure: Docker Compose

The brief suggests Java, but this repository uses Python 3.12 under the recorded organizer approval.

## Run locally

```powershell
docker compose -f docker-compose.yml up --build
```

Once running:

- Frontend: http://localhost:5173
- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/api/v1/health

Offline native test run:

```powershell
cd backend
python -m uv sync
python -m uv run pytest -q
```

PostgreSQL is seeded automatically by the backend startup path. Set `LLM_PROVIDER=mock` for the
deterministic offline demo.

For Groq chat plus local Sentence Transformers embeddings, configure `backend/.env` from the
root `.env.example`, install `python -m uv sync --extra local-embeddings`, and start the backend.
The first local embedding run downloads the selected model. Keep the Groq key only in the ignored
local `.env` file.

## Demo accounts

All passwords are `Demo@1234`.

| User | Role |
|---|---|
| rohan.mehta@meridian-ind.example | Buyer, Meridian |
| meera.pillai@meridian-ind.example | Buyer, Meridian |
| suresh.menon@meridian-ind.example | Department head |
| kavita.rao@meridian-ind.example | Finance controller |
| neeraj.bhat@meridian-ind.example | Finance |
| vikram.shah@meridian-ind.example | Procurement manager |
| anand.kulkarni@zenith-tex.example | Buyer, Zenith |

## Important folders

- `backend/app/` — API, domain models, rules, audit, and AI
- `backend/tests/` — pytest suite
- `backend/alembic/` — database migrations
- `frontend/src/` — React application
- `docs/` — roadmap, decisions, architecture, safety, evidence, and demo notes
- `docs/samples/` — AI-A and AI-B example responses

## Known limits

- Redis-backed rate limiting and background workflows are planned, not built.
- The real HTTP LLM provider is supported but the offline demo uses `MockLlm`.
- Agent stretch work is not implemented unless explicitly completed in a later phase.

## Presentation handoff

See [docs/PRESENTATION.md](docs/PRESENTATION.md) for the concise project summary, demo script,
verified status, and presenter notes.