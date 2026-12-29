import os
import unittest
from datetime import timedelta
from unittest.mock import MagicMock, patch

import jwt
from fastapi.testclient import TestClient

from app.auth import create_token
from app.database import get_db
from app.main import app

SECRET = "test-secret-0123456789abcdefghijklmnop"


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"JWT_SECRET": SECRET}))
        self.enterContext(patch("app.main.initialize_database"))
        self.enterContext(patch("app.routers.healthz.connect_db"))
        db = MagicMock()
        cursor = db.cursor.return_value.__enter__.return_value
        cursor.execute.return_value.fetchall.return_value = []
        app.dependency_overrides[get_db] = lambda: db
        self.addCleanup(app.dependency_overrides.clear)
        self.client = self.enterContext(TestClient(app))

    def get_books(self, token):
        return self.client.get("/books", headers={"Authorization": f"Bearer {token}"})

    def assertUnauthorized(self, response, message):
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")
        self.assertIn("X-Invocation-ID", response.headers)
        self.assertEqual(response.json()["error"]["message"], message)
        self.assertEqual(response.json()["endpoint"], "/books")

    def test_public_paths_do_not_need_a_token(self):
        for path in ("/healthz/", "/healthz/ready", "/docs", "/openapi.json"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_openapi_documents_bearer_auth(self):
        spec = self.client.get("/openapi.json").json()

        self.assertEqual(spec["components"]["securitySchemes"]["HTTPBearer"]["scheme"], "bearer")
        for method in ("get", "post"):
            operation = spec["paths"]["/books"][method]
            self.assertEqual(operation["security"], [{"HTTPBearer": []}])
            self.assertIn("401", operation["responses"])
            self.assertIn("403", operation["responses"])
        self.assertNotIn("security", spec["paths"]["/healthz/"]["get"])

    def test_missing_token_is_rejected(self):
        for headers in ({}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer"}):
            with self.subTest(headers=headers):
                response = self.client.get("/books", headers=headers)
                self.assertUnauthorized(response, "Missing bearer token")

    def test_invalid_tokens_are_rejected(self):
        no_exp = jwt.encode({"sub": "tester", "roles": ["writer"]}, SECRET, algorithm="HS256")
        wrong_secret = jwt.encode(
            {"sub": "tester", "roles": ["writer"], "exp": 9999999999}, "another-secret-0123456789abcdefghij", algorithm="HS256"
        )
        expired = create_token("tester", ["writer"], timedelta(seconds=-1))
        for token in ("not-a-jwt", no_exp, wrong_secret, expired):
            with self.subTest(token=token):
                self.assertUnauthorized(self.get_books(token), "Invalid or expired token")

    def test_roles_control_access(self):
        reader = {"Authorization": f"Bearer {create_token('r', ['reader'])}"}
        writer = {"Authorization": f"Bearer {create_token('w', ['writer'])}"}
        nobody = {"Authorization": f"Bearer {create_token('n', [])}"}
        body = {"title": "A book", "author": "An author"}

        self.assertEqual(self.client.get("/books", headers=reader).status_code, 200)
        self.assertEqual(self.client.get("/books", headers=writer).status_code, 200)
        self.assertEqual(self.client.get("/books", headers=nobody).status_code, 403)

        response = self.client.post("/books", json=body, headers=reader)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["message"], "Insufficient role")
        self.assertEqual(self.client.delete("/books/1", headers=reader).status_code, 403)


if __name__ == "__main__":
    unittest.main()
