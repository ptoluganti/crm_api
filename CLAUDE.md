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
TOKEN=$(docker compose exec -T app python scripts/create_token.py smoke-test writer) BASE_URL=http://127.0.0.1:8000 bash scripts/http_smoke_test.sh
```

No linter or formatter is configured.

## Configuration

Copy `.env.example` to `.env` and set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `JWT_SECRET`. `POSTGRES_HOST` defaults to `localhost` and `POSTGRES_PORT` to `5432`; Compose sets `POSTGRES_HOST=db`. Credentials are only applied when the `pgdata` volume is first initialized — changing `.env` later does not change an existing volume.

## Architecture

FastAPI app using **raw SQL via psycopg 3** (no ORM, sync route handlers).

- `app/database.py` — `connect_db()` opens a new connection per call (no pool). `get_db()` is a generator dependency wrapping `with connect_db()`, so psycopg commits on clean exit and rolls back on exception. Routers declare it as `Annotated[psycopg.Connection, Depends(get_db, scope="function")]`; **function scope is deliberate** so commit failures surface before the response is sent (covered by `test_commit_failure_does_not_return_success`).
- `app/main.py` — app version comes from the root `VERSION` file via `app/version.py` (also returned by the health checks); the lifespan hook calls `initialize_database()`, which takes a Postgres advisory transaction lock (safe with multiple Gunicorn workers) and executes `app/schema/books.sql`. Startup fails if the DB is unreachable. The schema uses `CREATE TABLE IF NOT EXISTS` only — there is no migration tool, so altering existing tables requires a manual migration.
- `app/routers/` — `books.py` (CRUD at `/books`, page/page_size pagination, `PUT` is a full replace that clears omitted optional fields) and `healthz.py` (`/healthz/` and `/healthz/ready`, both call `connect_db(connect_timeout=3)` directly rather than via `get_db`, returning 503 on `psycopg.Error`).
- `app/middleware.py` — `add_request_ids` (registered with `app.middleware("http")`) sets `request.state.correlation_id` (from a valid `X-Correlation-ID` header, else a new UUID) and a fresh `request.state.invocation_id`, and returns both as response headers.
- `app/auth.py` — `authenticate` middleware: skips `PUBLIC_PATHS` (health checks and docs), otherwise requires an HS256 JWT signed with `JWT_SECRET` (must contain `sub` and `exp`). Role check: `writer` can call any method, `reader` only GET/HEAD/OPTIONS; failures return 401/403 error envelopes. Middleware order in `main.py` matters: `add_request_ids` is added last so it runs first and the IDs exist for auth errors. `scripts/create_token.py` mints tokens. Middleware is invisible to OpenAPI, so protected routers also declare `dependencies=[Depends(bearer_scheme)]` and `responses=AUTH_RESPONSES` (documentation only; `auto_error=False`). New protected routers need the same, and public paths must also be added to `PUBLIC_PATHS`.
- `app/models/responses.py` + `app/errors.py` — every response body is the `ApiResponse[T]` envelope (`correlation_id`, `invocation_id`, `endpoint`, `method`, `data`, `error`). Routes take `request: Request`, declare `response_model=ApiResponse[...]` and return `api_response(request, data)`. Exception handlers for `HTTPException`, `RequestValidationError` and `Exception` return error envelopes; the 500 handler runs outside the middleware, so `error_response` adds the ID headers itself. `DELETE` returns 200 instead of 204 so it can carry the envelope.
- `app/models/` — Pydantic models; `BookInput` for request bodies, `Book` (adds `id`) for responses. Rows are fetched with `dict_row` and passed to `Book.model_validate`.

## Testing conventions

Tests never touch a real database:
- Patch `app.main.initialize_database` (or `app.database.connect_db`) so the `TestClient` lifespan doesn't connect.
- Authenticated requests need `JWT_SECRET` in the environment (`patch.dict(os.environ, ...)`) and a token from `app.auth.create_token`, passed via `TestClient(app, headers=...)`.
- Override `get_db` via `app.dependency_overrides[get_db]` with a `MagicMock`; the cursor mock is `db.cursor.return_value.__enter__.return_value`.
- Health tests patch `app.routers.healthz.connect_db` (the name imported into that module).
