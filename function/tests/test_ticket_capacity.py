import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from unittest.mock import patch

from function.app.auth import login
from function.app.db import connect
from function.app.main import main


class TicketCapacityTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test-tours.db")
        self.environment = patch.dict(
            os.environ,
            {"DB_PATH": self.db_path, "DEMO_MODE": "1", "APP_SECRET": "test-secret"},
        )
        self.environment.start()

        db = connect()
        db.execute(
            "INSERT INTO tours(title,date,time,meeting_point,price,capacity,guide,driver) "
            "VALUES(?,?,?,?,?,?,?,?)",
            ("Test tour", date.today().isoformat(), "09:00", "Test point", 2500, 1,
             "grace", "eric"),
        )
        db.close()
        self.tour_id = 1
        self.visitor_token = login(
            "visitor@example.test", "4444"
        )["token"]

    def tearDown(self):
        self.environment.stop()
        self.temp_dir.cleanup()

    def buy_ticket(self, qty=1):
        return main(None, {
            "action": "buy_ticket",
            "token": self.visitor_token,
            "tour_id": self.tour_id,
            "qty": qty,
            "name": "Test visitor",
            "phone": "555-0100",
        })

    def ticket_totals(self):
        db = connect()
        try:
            row = db.execute(
                "SELECT COUNT(*) AS tickets, COALESCE(SUM(qty), 0) AS seats FROM tickets"
            ).fetchone()
            return row["tickets"], row["seats"]
        finally:
            db.close()

    def test_booking_reserves_seats_and_returns_total(self):
        result = self.buy_ticket()

        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["total"], 2500)
        self.assertEqual(result["data"]["status"], "reserved")
        self.assertTrue(result["data"]["code"])
        self.assertEqual(self.ticket_totals(), (1, 1))
        tours = main(None, {"action": "list_tours"})
        self.assertEqual(tours["data"][0]["seats_left"], 0)

    def test_booking_over_capacity_is_rejected_without_writing_ticket(self):
        self.assertTrue(self.buy_ticket()["ok"])

        result = self.buy_ticket()

        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "Tour unavailable or not enough seats")
        self.assertEqual(self.ticket_totals(), (1, 1))

    def test_request_larger_than_capacity_is_rejected_without_writing_ticket(self):
        result = self.buy_ticket(qty=2)

        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "Tour unavailable or not enough seats")
        self.assertEqual(self.ticket_totals(), (0, 0))

    def test_concurrent_requests_for_last_seat_allow_only_one_booking(self):
        barrier = Barrier(2)

        def simultaneous_purchase():
            barrier.wait()
            return self.buy_ticket()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(
                lambda _: simultaneous_purchase(), range(2)
            ))

        self.assertEqual(sum(result["ok"] for result in results), 1)
        self.assertEqual(self.ticket_totals(), (1, 1))


if __name__ == "__main__":
    unittest.main()
