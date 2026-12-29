import os
import unittest
from datetime import date
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.auth import create_token
from app.database import get_db
from app.main import app


class BooksRouterTests(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        self.cursor = self.db.cursor.return_value.__enter__.return_value
        self.row = {
            "id": 1,
            "title": "A book",
            "author": "An author",
            "isbn": None,
            "published_date": date(2020, 1, 2),
        }
        self.enterContext(patch.dict(os.environ, {"JWT_SECRET": "test-secret-0123456789abcdefghijklmnop"}))
        self.auth = {"Authorization": f"Bearer {create_token('tester', ['writer'])}"}
        app.dependency_overrides[get_db] = lambda: self.db
        self.startup = patch("app.main.initialize_database")
        self.startup.start()
        self.client = TestClient(app, headers=self.auth)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.addCleanup(self.startup.stop)
        self.addCleanup(app.dependency_overrides.clear)

    def test_create_and_list_books(self):
        self.cursor.execute.return_value.fetchone.return_value = self.row
        response = self.client.post(
            "/books", json={"title": "A book", "author": "An author", "published_date": "2020-01-02"}
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["data"], {**self.row, "published_date": "2020-01-02"})
        self.assertEqual(
            self.cursor.execute.call_args.args[1],
            ("A book", "An author", None, date(2020, 1, 2)),
        )

        self.cursor.execute.return_value.fetchall.return_value = [self.row]
        response = self.client.get("/books")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"], [{**self.row, "published_date": "2020-01-02"}])
        self.assertEqual(self.cursor.execute.call_args.args[1], (20, 0))

    def test_list_books_paginates_results(self):
        self.cursor.execute.return_value.fetchall.return_value = [self.row]

        response = self.client.get("/books?page=3&page_size=10")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.cursor.execute.call_args.args[1], (10, 20))

    def test_list_books_rejects_invalid_pagination(self):
        for query in ("page=0", "page_size=0", "page_size=101", "page=invalid"):
            with self.subTest(query=query):
                response = self.client.get(f"/books?{query}")
                self.assertEqual(response.status_code, 422)
        self.cursor.execute.assert_not_called()

    def test_get_replace_and_delete_book(self):
        self.cursor.execute.return_value.fetchone.return_value = self.row
        self.assertEqual(self.client.get("/books/1").json()["data"]["title"], "A book")

        response = self.client.put("/books/1", json={"title": "New", "author": "Writer"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.cursor.execute.call_args.args[1], ("New", "Writer", None, None, 1))

        response = self.client.delete("/books/1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"], None)
        self.assertIsNone(response.json()["error"])

    def test_missing_books_return_404(self):
        self.cursor.execute.return_value.fetchone.return_value = None
        for method, kwargs in (
            ("get", {}),
            ("put", {"json": {"title": "New", "author": "Writer"}}),
            ("delete", {}),
        ):
            with self.subTest(method=method):
                response = getattr(self.client, method)("/books/42", **kwargs)
                self.assertEqual(response.status_code, 404)

    def test_invalid_input_is_rejected_without_querying(self):
        for path, body in (
            ("/books", {"title": "Missing author"}),
            ("/books", {"title": "Book", "author": "Author", "published_date": "not-a-date"}),
        ):
            with self.subTest(body=body):
                self.assertEqual(self.client.post(path, json=body).status_code, 422)
        self.assertEqual(self.client.get("/books/9223372036854775808").status_code, 422)
        self.cursor.execute.assert_not_called()

    @patch("app.database.connect_db")
    def test_commit_failure_does_not_return_success(self, connect_db):
        app.dependency_overrides.pop(get_db)
        connection = connect_db.return_value.__enter__.return_value
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.execute.return_value.fetchone.return_value = self.row
        connect_db.return_value.__exit__.side_effect = RuntimeError("commit failed")
        with TestClient(app, headers=self.auth, raise_server_exceptions=False) as client:
            response = client.post("/books", json={"title": "A book", "author": "An author"})
        self.assertEqual(response.status_code, 500)


if __name__ == "__main__":
    unittest.main()
