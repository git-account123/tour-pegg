import json
import os
import tempfile
import threading
import unittest
from datetime import date, timedelta
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from function.app.dev_server import create_server, seed_demo_data
from function.app.db import connect


class DevelopmentAPITests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.environment = patch.dict(
            os.environ,
            {
                "DB_PATH": os.path.join(self.temp_dir.name, "test-api.db"),
                "DEMO_MODE": "1",
                "APP_SECRET": "test-secret",
                "USERS": (
                    "manager@example.test:manager:1111,"
                    "guide@example.test:guide:2222,"
                    "driver@example.test:driver:3333,"
                    "visitor@example.test:visitor:4444"
                ),
            },
        )
        self.environment.start()
        self.server = create_server(0)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.thread.join(timeout=3)
        self.server.server_close()
        self.environment.stop()
        self.temp_dir.cleanup()

    def request(self, path, payload=None, headers=None, raw_body=None):
        request_headers = dict(headers or {})
        body = raw_body
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
        request = Request(
            self.url + path,
            data=body,
            headers=request_headers,
            method="POST" if body is not None else "GET",
        )
        try:
            response = urlopen(request, timeout=3)
        except HTTPError as error:
            response = error
        with response:
            content = response.read()
            return response.status, response.headers, json.loads(content)

    def test_health_endpoint_is_available(self):
        request = Request(self.url + "/health")
        with urlopen(request, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"ok": True})

    def test_seeded_tour_uses_demo_accounts(self):
        seed_demo_data()
        db = connect()
        try:
            tour = db.execute(
                "SELECT guide, driver FROM tours"
            ).fetchone()
            ticket = db.execute(
                "SELECT visitor FROM tickets"
            ).fetchone()
        finally:
            db.close()

        self.assertEqual(tour["guide"], "guide@example.test")
        self.assertEqual(tour["driver"], "driver@example.test")
        self.assertEqual(ticket["visitor"], "visitor@example.test")

    def test_manager_login_token_authorizes_tour_creation(self):
        status, _, login = self.request("/api", {
            "action": "login",
            "name": "manager@example.test",
            "pin": "1111",
        })
        self.assertEqual(status, 200)

        payload = {
            "action": "create_tour",
            "title": "Test tour",
            "date": (date.today() + timedelta(days=1)).isoformat(),
            "time": "09:00",
            "meeting_point": "Test point",
            "price": 2500,
            "capacity": 4,
            "guide": "guide@example.test",
            "driver": "driver@example.test",
        }
        status, _, created = self.request(
            "/api",
            payload,
            headers={"Authorization": f"Bearer {login['data']['token']}"},
        )

        self.assertEqual(status, 200)
        self.assertTrue(created["ok"])
        self.assertGreater(created["data"]["tour_id"], 0)

    def test_missing_bearer_token_is_rejected(self):
        status, _, result = self.request("/api", {"action": "schedule"})

        self.assertEqual(status, 401)
        self.assertFalse(result["ok"])

    def test_disallowed_origin_is_rejected(self):
        status, headers, result = self.request(
            "/api",
            {"action": "login", "name": "manager", "pin": "1111"},
            headers={"Origin": "https://not-local.example"},
        )

        self.assertEqual(status, 403)
        self.assertFalse(result["ok"])
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))

    def test_local_origin_preflight_is_allowed(self):
        request = Request(
            self.url + "/api",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
            method="OPTIONS",
        )
        with urlopen(request, timeout=3) as response:
            self.assertEqual(response.status, 204)
            self.assertEqual(
                response.headers.get("Access-Control-Allow-Origin"),
                "http://localhost:5173",
            )
            self.assertEqual(
                response.headers.get("Access-Control-Allow-Credentials"),
                "true",
            )

    def test_invalid_json_is_rejected(self):
        status, _, result = self.request(
            "/api",
            headers={"Content-Type": "application/json"},
            raw_body=b"not-json",
        )

        self.assertEqual(status, 400)
        self.assertEqual(result["error"], "Invalid JSON")


if __name__ == "__main__":
    unittest.main()
