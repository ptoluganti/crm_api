import unittest
from unittest.mock import patch

import psycopg
from fastapi.testclient import TestClient

from app.main import app
from app.version import VERSION


class HealthTests(unittest.TestCase):
    @patch("app.main.initialize_database")
    @patch("app.routers.healthz.connect_db")
    def test_health_and_readiness_check_database(self, connect_db, initialize_database):
        connection = connect_db.return_value.__enter__.return_value
        with TestClient(app) as client:
            for path in ("/healthz/", "/healthz/ready"):
                with self.subTest(path=path):
                    response = client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()["data"], {"status": "ok", "database": "connected", "version": VERSION})
        self.assertEqual(connect_db.call_count, 2)
        connect_db.assert_called_with(connect_timeout=3)
        self.assertEqual(connection.execute.call_count, 2)
        connection.execute.assert_called_with("SELECT 1")

    @patch("app.main.initialize_database")
    @patch("app.routers.healthz.connect_db")
    def test_health_and_readiness_report_connection_failure(self, connect_db, initialize_database):
        connect_db.side_effect = psycopg.OperationalError("database unavailable")
        with TestClient(app) as client, self.assertLogs("app.routers.healthz", level="WARNING"):
            for path in ("/healthz/", "/healthz/ready"):
                with self.subTest(path=path):
                    response = client.get(path)
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(
                        response.json()["data"], {"status": "unavailable", "database": "unavailable", "version": VERSION}
                    )
                    self.assertEqual(response.json()["error"]["message"], "Database unavailable")

    @patch("app.main.initialize_database")
    @patch("app.routers.healthz.connect_db")
    def test_query_failure_is_unhealthy(self, connect_db, initialize_database):
        connection = connect_db.return_value.__enter__.return_value
        connection.execute.side_effect = psycopg.OperationalError("query failed")
        with TestClient(app) as client, self.assertLogs("app.routers.healthz", level="WARNING"):
            self.assertEqual(client.get("/healthz/ready").status_code, 503)


if __name__ == "__main__":
    unittest.main()
