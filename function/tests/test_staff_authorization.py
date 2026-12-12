import os
import tempfile
import unittest
from datetime import date
from unittest.mock import patch

from function.app.auth import login
from function.app.db import connect
from function.app.main import main


class StaffAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test-staff.db")
        self.environment = patch.dict(
            os.environ,
            {
                "DB_PATH": self.db_path,
                "DEMO_MODE": "1",
                "APP_SECRET": "test-secret",
                "USERS": (
                    "manager@example.test:manager:1111,"
                    "guide@example.test:guide:2222,"
                    "driver@example.test:driver:3333,"
                    "other.guide@example.test:guide:4444,"
                    "visitor@example.test:visitor:5555,"
                    "other.visitor@example.test:visitor:6666"
                ),
            },
        )
        self.environment.start()

        db = connect()
        self.guide_tour_id = self.add_tour(
            db, "Guide's tour", "guide@example.test", "driver@example.test"
        )
        self.other_tour_id = self.add_tour(
            db, "Other guide's tour", "other.guide@example.test", ""
        )
        db.close()
        self.ticket = main(None, {
            "action": "buy_ticket",
            "token": login("visitor@example.test", "5555")["token"],
            "tour_id": self.guide_tour_id,
            "qty": 2,
            "name": "Private visitor",
            "phone": "555-0101",
        })["data"]

        self.manager_token = login("manager@example.test", "1111")["token"]
        self.guide_token = login("guide@example.test", "2222")["token"]
        self.driver_token = login("driver@example.test", "3333")["token"]
        self.other_guide_token = login("other.guide@example.test", "4444")["token"]
        self.visitor_token = login("visitor@example.test", "5555")["token"]
        self.other_visitor_token = login("other.visitor@example.test", "6666")["token"]

    def tearDown(self):
        self.environment.stop()
        self.temp_dir.cleanup()

    @staticmethod
    def add_tour(db, title, guide, driver):
        cursor = db.execute(
            "INSERT INTO tours(title,date,time,meeting_point,price,capacity,guide,driver) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (title, date.today().isoformat(), "09:00", "Test point", 2500, 5,
             guide, driver),
        )
        return cursor.lastrowid

    def test_guide_sees_only_assigned_tours_and_minimum_guest_fields(self):
        result = main(None, {
            "action": "schedule",
            "token": self.guide_token,
        })

        self.assertTrue(result["ok"])
        self.assertEqual(len(result["data"]), 1)
        tour = result["data"][0]
        self.assertEqual(tour["id"], self.guide_tour_id)
        self.assertEqual(tour["passengers"], 2)
        self.assertEqual(
            set(tour["guests"][0]),
            {"code", "name", "qty"},
        )
        self.assertEqual(tour["guests"][0]["name"], "Private visitor")

    def test_driver_sees_assigned_headcount_without_guest_details(self):
        result = main(None, {
            "action": "schedule",
            "token": self.driver_token,
        })

        self.assertTrue(result["ok"])
        self.assertEqual(len(result["data"]), 1)
        tour = result["data"][0]
        self.assertEqual(tour["id"], self.guide_tour_id)
        self.assertEqual(tour["passengers"], 2)
        self.assertNotIn("guests", tour)
        self.assertNotIn("Private visitor", str(tour))
        self.assertNotIn("555-0101", str(tour))

    def test_manager_can_view_all_tours_and_guest_details(self):
        result = main(None, {
            "action": "schedule",
            "token": self.manager_token,
        })

        self.assertTrue(result["ok"])
        self.assertEqual(len(result["data"]), 2)
        guide_tour = next(
            tour for tour in result["data"]
            if tour["id"] == self.guide_tour_id
        )
        self.assertEqual(guide_tour["guests"][0]["phone"], "555-0101")

    def test_guide_cannot_confirm_payment(self):
        result = main(None, {
            "action": "confirm_payment",
            "token": self.guide_token,
            "code": self.ticket["code"],
        })

        self.assertFalse(result["ok"])
        self.assertEqual(
            result["error"],
            "Please sign in with an allowed account",
        )

    def test_guide_can_add_note_only_to_assigned_tour(self):
        own_note = main(None, {
            "action": "add_note",
            "token": self.guide_token,
            "tour_id": self.guide_tour_id,
            "note": "Meet at the east entrance",
        })
        other_note = main(None, {
            "action": "add_note",
            "token": self.guide_token,
            "tour_id": self.other_tour_id,
            "note": "Unauthorized note",
        })

        self.assertTrue(own_note["ok"])
        self.assertFalse(other_note["ok"])
        self.assertEqual(
            other_note["error"],
            "That tour is not assigned to you",
        )

    def test_driver_cannot_add_notes(self):
        result = main(None, {
            "action": "add_note",
            "token": self.driver_token,
            "tour_id": self.guide_tour_id,
            "note": "Driver note",
        })

        self.assertFalse(result["ok"])
        self.assertEqual(
            result["error"],
            "Please sign in with an allowed account",
        )

    def test_visitor_sees_only_bookings_owned_by_signed_in_account(self):
        other_booking = main(None, {
            "action": "buy_ticket",
            "token": self.other_visitor_token,
            "tour_id": self.guide_tour_id,
            "qty": 1,
            "name": "Other visitor",
            "phone": "555-0102",
        })
        self.assertTrue(other_booking["ok"])

        own = main(None, {
            "action": "list_my_bookings",
            "token": self.visitor_token,
            "visitor": "other.visitor@example.test",
        })
        other = main(None, {
            "action": "list_my_bookings",
            "token": self.other_visitor_token,
        })

        self.assertTrue(own["ok"])
        self.assertTrue(other["ok"])
        self.assertEqual([row["code"] for row in own["data"]], [self.ticket["code"]])
        self.assertEqual([row["code"] for row in other["data"]], [other_booking["data"]["code"]])

    def test_visitor_cannot_read_staff_schedule(self):
        result = main(None, {
            "action": "schedule",
            "token": self.visitor_token,
        })

        self.assertFalse(result["ok"])
        self.assertEqual(
            result["error"],
            "Please sign in with an allowed account",
        )

    def test_staff_cannot_read_visitor_booking_history(self):
        result = main(None, {
            "action": "list_my_bookings",
            "token": self.guide_token,
        })

        self.assertFalse(result["ok"])
        self.assertEqual(
            result["error"],
            "Please sign in with an allowed account",
        )


if __name__ == "__main__":
    unittest.main()
