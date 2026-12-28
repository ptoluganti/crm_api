# FastAPI application

## PostgreSQL

`app.database.get_db` provides an on-demand PostgreSQL connection for FastAPI
dependencies. The connection is closed after the request; successful operations
are committed and failed operations are rolled back.

On startup, the app executes `app/schema/books.sql` to create the `books` table if it
does not exist. The database user must have permission to create tables; startup
fails if the database is unavailable or schema initialization fails. Existing
tables are not modified, so subsequent schema changes require a migration.

Copy `.env.example` to `.env` and set `POSTGRES_DB`, `POSTGRES_USER`, and
`POSTGRES_PASSWORD`. The local `.env` is ignored by Git and excluded from the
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

## Health and readiness

`GET /healthz/` and `GET /healthz/ready` check PostgreSQL connectivity. They
return `{"status": "ok", "database": "connected"}` with HTTP 200 on success,
or `{"status": "unavailable", "database": "unavailable"}` with HTTP 503 on
database errors. The database connection attempt has a three-second timeout.

## Books API

- `GET /books?page=1&page_size=20` lists books using page-based pagination.
  `page` defaults to 1 and `page_size` defaults to 20, with a maximum of 100.
- `POST /books` creates a book.
- `GET /books/{id}` retrieves a book.
- `PUT /books/{id}` replaces a book.
- `DELETE /books/{id}` deletes a book.

For create and replace, send JSON containing `title` and `author`; `isbn` and
`published_date` (ISO date, `YYYY-MM-DD`) are optional. A replace request clears
optional fields that are omitted. Missing books return 404. Interactive API
documentation is available at `/docs`.

## HTTP smoke test

With the application running, test health, readiness, and the books CRUD
endpoints:

```bash
BASE_URL=http://127.0.0.1:8000 ./scripts/http_smoke_test.sh
```

`BASE_URL` defaults to `http://127.0.0.1:8000` when omitted.
