# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies (project venv lives in .venv)
pip install -r requirements.txt

# Run all tests (stdlib unittest; no database needed — psycopg is mocked)
python -m unittest discover tests

# Run a single test file / class / method
python -m unittest tests.test_books
python -m unittest tests.test_books.BooksRouterTests.test_create_and_list_books

# Run locally with reload (requires PostgreSQL and POSTGRES_* env vars exported from .env)
uvicorn app.main:app --reload

# Full stack (PostgreSQL 18 + app under Gunicorn/Uvicorn workers) via Docker Compose
docker compose up --build -d

# Validate Gunicorn config
gunicorn --check-config --config gunicorn_conf.py app.main:app

# HTTP smoke test against a running app (health, readiness, books CRUD)
BASE_URL=http://127.0.0.1:8000 ./scripts/http_smoke_test.sh
```

No linter or formatter is configured.

## Configuration

Copy `.env.example` to `.env` and set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`. `POSTGRES_HOST` defaults to `localhost` and `POSTGRES_PORT` to `5432`; Compose sets `POSTGRES_HOST=db`. Credentials are only applied when the `pgdata` volume is first initialized — changing `.env` later does not change an existing volume.

## Architecture

FastAPI app using **raw SQL via psycopg 3** (no ORM, sync route handlers).

- `app/database.py` — `connect_db()` opens a new connection per call (no pool). `get_db()` is a generator dependency wrapping `with connect_db()`, so psycopg commits on clean exit and rolls back on exception. Routers declare it as `Annotated[psycopg.Connection, Depends(get_db, scope="function")]`; **function scope is deliberate** so commit failures surface before the response is sent (covered by `test_commit_failure_does_not_return_success`).
- `app/main.py` — the lifespan hook calls `initialize_database()`, which takes a Postgres advisory transaction lock (safe with multiple Gunicorn workers) and executes `app/schema/books.sql`. Startup fails if the DB is unreachable. The schema uses `CREATE TABLE IF NOT EXISTS` only — there is no migration tool, so altering existing tables requires a manual migration.
- `app/routers/` — `books.py` (CRUD at `/books`, page/page_size pagination, `PUT` is a full replace that clears omitted optional fields) and `healthz.py` (`/healthz/` and `/healthz/ready`, both call `connect_db(connect_timeout=3)` directly rather than via `get_db`, returning 503 on `psycopg.Error`).
- `app/request_context.py` — pure ASGI `RequestContextMiddleware` builds a `RequestContext` (correlation_id from `X-Correlation-ID` or a new UUID, a fresh invocation_id, endpoint, method), stores it in `scope["state"]`, and echoes both IDs as response headers. Routes get it via the `Context` dependency.
- `app/models/responses.py` + `app/errors.py` — every response body is the `ApiResponse[T]` envelope (`correlation_id`, `invocation_id`, `endpoint`, `method`, `data`, `error`). Routes declare `response_model=ApiResponse[...]` and return `success(context, data)`; exception handlers for `HTTPException`, `RequestValidationError` and `Exception` return `failure(...)` envelopes. The 500 handler runs outside the middleware (Starlette's `ServerErrorMiddleware`), which is why the context lives in scope state and `error_response` sets the ID headers itself. `DELETE` returns 200 instead of 204 so it can carry the envelope.
- `app/models/` — Pydantic models; `BookInput` for request bodies, `Book` (adds `id`) for responses. Rows are fetched with `dict_row` and passed to `Book.model_validate`.

## Testing conventions

Tests never touch a real database:
- Patch `app.main.initialize_database` (or `app.database.connect_db`) so the `TestClient` lifespan doesn't connect.
- Override `get_db` via `app.dependency_overrides[get_db]` with a `MagicMock`; the cursor mock is `db.cursor.return_value.__enter__.return_value`.
- Health tests patch `app.routers.healthz.connect_db` (the name imported into that module).
