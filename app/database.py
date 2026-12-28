import os
from collections.abc import Iterator
from pathlib import Path

import psycopg


def connect_db(*, connect_timeout: int | None = None) -> psycopg.Connection:
    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=os.environ.get("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=connect_timeout,
    )


def get_db() -> Iterator[psycopg.Connection]:
    with connect_db() as connection:
        yield connection


def initialize_database() -> None:
    schema = Path(__file__).parent.joinpath("schema/books.sql").read_text(
        encoding="utf-8"
    )
    with connect_db() as connection:
        connection.execute(
            "SELECT pg_advisory_xact_lock(hashtext('crm_api'), hashtext('books_schema'))"
        )
        connection.execute(schema)
