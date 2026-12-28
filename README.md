# FastAPI application

## PostgreSQL

`app.database.get_db` provides an on-demand PostgreSQL connection for FastAPI
dependencies. The connection is closed after the request; successful operations
are committed and failed operations are rolled back.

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
