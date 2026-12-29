# FastAPI application

## PostgreSQL

`app.database.get_db` provides an on-demand PostgreSQL connection for FastAPI
dependencies. The connection is closed after the request; successful operations
are committed and failed operations are rolled back.

On startup, the app executes `app/schema/books.sql` to create the `books` table if it
does not exist. The database user must have permission to create tables; startup
fails if the database is unavailable or schema initialization fails. Existing
tables are not modified, so subsequent schema changes require a migration.

Copy `.env.example` to `.env` and set `POSTGRES_DB`, `POSTGRES_USER`,
`POSTGRES_PASSWORD`, and `JWT_SECRET`. The local `.env` is ignored by Git and excluded from the
Docker build. Docker Compose passes these settings to the app and uses `db` as
the host. For a locally run app, export the variables from `.env` into its
environment; `POSTGRES_HOST` defaults to `localhost` and `POSTGRES_PORT`
defaults to `5432`.

The PostgreSQL image uses these settings to initialize a new database volume.
Changing them in `.env` later does not change credentials already stored in an
existing volume.

Example dependency:

```python
from typing import Annotated

import psycopg
from fastapi import Depends

from app.database import get_db

Database = Annotated[psycopg.Connection, Depends(get_db, scope="function")]
```

Add a parameter annotated as `Database` to a route to obtain a connection.
Function scope ensures that commit failures occur before the response is sent.

## Response format and request IDs

Every response, including validation errors (422), HTTP errors such as 404 and
405, and unhandled errors (500), uses the same JSON envelope:

```json
{
  "correlation_id": "client-trace-1",
  "invocation_id": "0a36f1af-829c-4766-9096-3b4b21f04fa9",
  "endpoint": "/books/1",
  "method": "GET",
  "data": {"id": 1, "title": "A book", "author": "An author", "isbn": null, "published_date": null},
  "error": null
}
```

On errors `data` is null (except for health checks) and `error` contains a
`message` plus optional `details` (for 422, the list of validation errors).

`X-Correlation-ID` is taken from the request header when present and valid (1–128
characters of letters, digits, `.`, `_`, `:` or `-`); otherwise a UUID is
generated. A new UUID `X-Invocation-ID` is generated for every request. Both IDs
are returned as response headers.

## Authentication and authorization

All endpoints except `/healthz/`, `/healthz/ready`, `/docs`, `/redoc` and
`/openapi.json` require `Authorization: Bearer <token>`. Tokens are HS256 JWTs
signed with `JWT_SECRET` (set it in `.env`; use at least 32 random characters)
and must contain `sub`, `exp` and a `roles` list:

- `reader` may call `GET` endpoints.
- `writer` may call every endpoint.

A missing, invalid or expired token returns 401; a token without the needed role
returns 403. Create a token with the command below; `JWT_SECRET` is read from the
environment or, if not set there, from `.env`:

```bash
python scripts/create_token.py alice writer --hours 8
# or inside the running container:
docker compose exec app python scripts/create_token.py alice reader
```

## Version

The application version is read from the `VERSION` file at the repository root.
It is shown in the OpenAPI docs (`/docs`) and in the health check responses.
Edit `VERSION` to release a new version.

## Health and readiness

`GET /healthz/` and `GET /healthz/ready` check PostgreSQL connectivity. They
return `data: {"status": "ok", "database": "connected", "version": "1.0.1"}` with HTTP 200 on
success, or `data: {"status": "unavailable", "database": "unavailable", "version": "1.0.1"}` and an
`error` with HTTP 503 on database errors. The database connection attempt has a three-second timeout.

## Books API

- `GET /books?page=1&page_size=20` lists books using page-based pagination.
  `page` defaults to 1 and `page_size` defaults to 20, with a maximum of 100.
- `POST /books` creates a book.
- `GET /books/{id}` retrieves a book.
- `PUT /books/{id}` replaces a book.
- `DELETE /books/{id}` deletes a book (HTTP 200 with `data: null`).

For create and replace, send JSON containing `title` and `author`; `isbn` and
`published_date` (ISO date, `YYYY-MM-DD`) are optional. A replace request clears
optional fields that are omitted. Missing books return 404. Interactive API
documentation is available at `/docs`.

## HTTP smoke test

With the application running, test health, readiness, authentication, and the
books CRUD endpoints. `TOKEN` must be a `writer` token:

```bash
TOKEN=$(docker compose exec -T app python scripts/create_token.py smoke-test writer) \
  BASE_URL=http://127.0.0.1:8000 bash scripts/http_smoke_test.sh
```

`BASE_URL` defaults to `http://127.0.0.1:8000` when omitted.
