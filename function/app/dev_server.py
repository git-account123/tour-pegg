"""Loopback-only HTTP adapter for exercising the SQLite function locally."""
import json
import logging
import os
import sqlite3
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .db import connect
from .main import main

MAX_BODY_BYTES = 1_048_576
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def _allowed_origin(origin):
    if not origin:
        return True
    configured = {
        item.strip()
        for item in os.getenv("DEV_UI_ORIGINS", "").split(",")
        if item.strip()
    }
    if origin in configured:
        return True
    parsed = urlsplit(origin)
    return parsed.scheme == "http" and parsed.hostname in LOCAL_HOSTS


class APIHandler(BaseHTTPRequestHandler):
    def _send_json(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        origin = self.headers.get("Origin", "")
        if _allowed_origin(origin) and origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Vary", "Origin")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        origin = self.headers.get("Origin", "")
        if not _allowed_origin(origin):
            self._send_json(403, {"ok": False, "error": "Origin not allowed"})
            return
        self.send_response(204)
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.end_headers()

    def do_GET(self):
        if self.path == "/health":
            self._send_json(200, {"ok": True})
        else:
            self._send_json(404, {"ok": False, "error": "Not found"})

    def do_POST(self):
        origin = self.headers.get("Origin", "")
        if not _allowed_origin(origin):
            self._send_json(403, {"ok": False, "error": "Origin not allowed"})
            return
        if self.path != "/api":
            self._send_json(404, {"ok": False, "error": "Not found"})
            return
        if self.headers.get_content_type() != "application/json":
            self._send_json(415, {"ok": False, "error": "Expected JSON"})
            return
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"ok": False, "error": "Invalid content length"})
            return
        if content_length < 1 or content_length > MAX_BODY_BYTES:
            self._send_json(413, {"ok": False, "error": "Request body is too large or empty"})
            return
        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"ok": False, "error": "Invalid JSON"})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"ok": False, "error": "Expected a JSON object"})
            return
        if payload.get("action") != "login":
            authorization = self.headers.get("Authorization", "")
            token = authorization[7:] if authorization.startswith("Bearer ") else ""
            payload["token"] = token
        try:
            result = main(None, payload)
        except sqlite3.Error:
            logging.exception("SQLite function request failed")
            self._send_json(500, {"ok": False, "error": "Service request failed"})
            return
        if result.get("ok"):
            status = 200
        elif result.get("error") == "Unknown action":
            status = 404
        elif result.get("error") == "Please sign in with an allowed account":
            status = 401
        else:
            status = 400
        self._send_json(status, result)


def create_server(port=None):
    selected_port = port if port is not None else int(os.getenv("PORT", "8765"))
    return ThreadingHTTPServer(("127.0.0.1", selected_port), APIHandler)


def seed_demo_data():
    db = connect()
    try:
        tours = db.execute("SELECT COUNT(*) FROM tours").fetchone()[0]
        tickets = db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        if tours or tickets:
            return
        cursor = db.execute(
            "INSERT INTO tours(title,date,time,meeting_point,price,capacity,guide,driver) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                "Old Town highlights",
                (date.today() + timedelta(days=1)).isoformat(),
                "09:00",
                "Central Square",
                2500,
                12,
                "guide@example.test",
                "driver@example.test",
            ),
        )
        db.execute(
            "INSERT INTO tickets(code,tour_id,name,phone,qty,status,visitor) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                "DEMO0001",
                cursor.lastrowid,
                "Sample Visitor",
                "555-0101",
                2,
                "reserved",
                "visitor@example.test",
            ),
        )
    finally:
        db.close()


def serve():
    if os.getenv("DEMO_MODE") != "1" or not os.getenv("APP_SECRET"):
        raise RuntimeError(
            "The local API requires DEMO_MODE=1 and an explicit APP_SECRET"
        )
    default_db = Path(__file__).resolve().parents[1] / "dev-tours.db"
    os.environ.setdefault("DB_PATH", str(default_db))
    seed_demo_data()
    server = create_server()
    try:
        print(f"Development API listening on http://127.0.0.1:{server.server_port}")
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    serve()
