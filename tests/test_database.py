import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.database import initialize_database
from app.main import app


class DatabaseStartupTests(unittest.TestCase):
    @patch("app.database.connect_db")
    def test_startup_executes_books_schema_in_a_transaction(self, connect_db):
        connection = connect_db.return_value.__enter__.return_value

        with TestClient(app):
            pass

        schema = (
            Path(__file__)
            .resolve()
            .parents[1]
            .joinpath("app/schema/books.sql")
            .read_text(encoding="utf-8")
        )
        self.assertIn("pg_advisory_xact_lock", connection.execute.call_args_list[0].args[0])
        self.assertEqual(connection.execute.call_args_list[1].args, (schema,))
        connect_db.return_value.__exit__.assert_called_once_with(None, None, None)

    @patch("app.database.connect_db", side_effect=RuntimeError("database unavailable"))
    def test_startup_fails_when_database_is_unavailable(self, connect_db):
        with self.assertRaisesRegex(RuntimeError, "database unavailable"):
            with TestClient(app):
                pass

    @patch("app.database.connect_db")
    def test_schema_failure_is_not_suppressed(self, connect_db):
        connection = connect_db.return_value.__enter__.return_value
        connection.execute.side_effect = [None, RuntimeError("schema failed")]

        with self.assertRaisesRegex(RuntimeError, "schema failed"):
            initialize_database()

        self.assertIs(
            connect_db.return_value.__exit__.call_args.args[0], RuntimeError
        )


if __name__ == "__main__":
    unittest.main()
