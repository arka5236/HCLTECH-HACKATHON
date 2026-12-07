# Decisions log

Short record of choices made when the brief/prompt left something open, or when the local environment
forced an adaptation. Newest at the bottom.

## 2026-12-07 — Phase 0 setup

- **Language: Python (not Java).** The brief's one fixed rule is a Java backend. We build in Python under
  the user's explicit organizer approval. The README will state the real language and version honestly.
- **`uv` installed via pip.** `uv` was not on the machine; installed it with `python -m pip install uv`
  (v0.13.13). We use `python -m uv ...` to drive it.
- **Docker not available locally.** Docker Desktop is not installed on this machine, so `docker-compose.yml`
  and the Dockerfiles are written (they are required deliverables and the final-gate target) but cannot be
  run/verified here yet. For now the backend runs natively via uvicorn. Docker (or a local Postgres) is
  required from Phase 1 onward for the database-backed work.
- **Phase 0 dependencies kept minimal** (fastapi, uvicorn, pydantic, pydantic-settings; dev: pytest, httpx,
  ruff). Database, migration and AI libraries are added in the phases that first need them, to keep each
  phase small and reviewable.
