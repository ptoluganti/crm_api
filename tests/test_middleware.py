import os
import unittest
from datetime import date
from unittest.mock import MagicMock, patch
from uuid import UUID

from fastapi.testclient import TestClient

from app.auth import create_token
from app.database import get_db
from app.main import app

ENVELOPE_KEYS = {"correlation_id", "invocation_id", "endpoint", "method", "data", "error"}


class MiddlewareTests(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        self.cursor = self.db.cursor.return_value.__enter__.return_value
        self.cursor.execute.return_value.fetchone.return_value = {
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
        self.client = TestClient(app, headers=self.auth, raise_server_exceptions=False)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.addCleanup(self.startup.stop)
        self.addCleanup(app.dependency_overrides.clear)

    def assertEnvelope(self, response, endpoint, method):
        body = response.json()
        self.assertEqual(set(body), ENVELOPE_KEYS)
        self.assertEqual(body["endpoint"], endpoint)
        self.assertEqual(body["method"], method)
        self.assertEqual(body["correlation_id"], response.headers["X-Correlation-ID"])
        self.assertEqual(body["invocation_id"], response.headers["X-Invocation-ID"])
        UUID(body["invocation_id"])
        return body

    def test_correlation_id_is_propagated_and_invocation_id_is_new(self):
        headers = {"X-Correlation-ID": "client-trace-1"}
        first = self.client.get("/books/1", headers=headers)
        second = self.client.get("/books/1", headers=headers)

        body = self.assertEnvelope(first, "/books/1", "GET")
        self.assertEqual(body["correlation_id"], "client-trace-1")
        self.assertEqual(second.json()["correlation_id"], "client-trace-1")
        self.assertNotEqual(body["invocation_id"], second.json()["invocation_id"])
        self.assertEqual(body["data"]["title"], "A book")
        self.assertIsNone(body["error"])

    def test_correlation_id_is_generated_when_missing_or_invalid(self):
        for headers in ({}, {"X-Correlation-ID": "has spaces"}, {"X-Correlation-ID": "x" * 129}):
            with self.subTest(headers=headers):
                body = self.assertEnvelope(self.client.get("/books/1", headers=headers), "/books/1", "GET")
                UUID(body["correlation_id"])

    def test_validation_errors_use_envelope(self):
        response = self.client.post("/books", json={"title": "Missing author"})

        self.assertEqual(response.status_code, 422)
        body = self.assertEnvelope(response, "/books", "POST")
        self.assertIsNone(body["data"])
        self.assertEqual(body["error"]["message"], "Request validation failed")
        self.assertEqual(body["error"]["details"][0]["loc"], ["body", "author"])

    def test_http_errors_use_envelope(self):
        self.cursor.execute.return_value.fetchone.return_value = None
        for method, path, status_code, message in (
            ("GET", "/books/42", 404, "Book not found"),
            ("GET", "/missing", 404, "Not Found"),
            ("PATCH", "/books/1", 405, "Method Not Allowed"),
        ):
            with self.subTest(method=method, path=path):
                response = self.client.request(method, path)
                self.assertEqual(response.status_code, status_code)
                body = self.assertEnvelope(response, path, method)
                self.assertEqual(body["error"]["message"], message)

    def test_unhandled_errors_use_envelope(self):
        self.cursor.execute.side_effect = RuntimeError("boom")

        with self.assertLogs("app.errors", level="ERROR"):
            response = self.client.get("/books/1", headers={"X-Correlation-ID": "trace-500"})

        self.assertEqual(response.status_code, 500)
        body = self.assertEnvelope(response, "/books/1", "GET")
        self.assertEqual(body["correlation_id"], "trace-500")
        self.assertEqual(body["error"], {"message": "Internal server error", "details": None})


if __name__ == "__main__":
    unittest.main()
