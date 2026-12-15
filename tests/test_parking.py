import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from parking import Parking


class ParkingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        path = Path(cls.scratch.name) / "scratch.db"
        cls.store = Parking(path)
        cls.other = Parking(path)
        cls.driver = cls.store.register_user(
            "guest", "local-demo", "A", "B", "a@example.org"
        )
        cls.second = cls.store.register_user(
            "second", "local-demo", "C", "D", "b@example.org"
        )
        cls.start = datetime(2030, 7, 5, 23)
        cls.end = cls.start + timedelta(hours=2)

    @classmethod
    def tearDownClass(cls):
        cls.other.close()
        cls.store.close()
        cls.scratch.cleanup()

    def setUp(self):
        with self.store.db:
            self.store.db.execute("DELETE FROM reservations")

    def test_login(self):
        self.assertEqual(self.store.login("GUEST", "local-demo"), self.driver)
        with self.assertRaises(ValueError):
            self.store.login("guest", "wrong")
        self.assertEqual(
            self.store.db.execute("SELECT COUNT(DISTINCT salt) FROM users").fetchone()[
                0
            ],
            2,
        )

    def test_registration_is_atomic(self):
        with self.assertRaises(ValueError):
            self.store.register_user("guest", "new-password", "A", "Z", "z@example.org")
        self.assertEqual(
            self.store.db.execute("SELECT COUNT(*) FROM user_details").fetchone()[0], 2
        )

    def test_no_overlaps_across_midnight(self):
        self.store.reserve(self.driver, 12, self.start, self.end)
        for minutes in [-119, -1, 0, 1, 119]:
            delta = timedelta(minutes=minutes)
            self.assertNotIn(
                12, self.store.available(self.start + delta, self.end + delta)
            )
        self.assertNotIn(
            12,
            self.store.available(
                self.start - timedelta(days=1), self.end + timedelta(days=1)
            ),
        )
        self.assertNotIn(
            12,
            self.store.available(
                self.start + timedelta(minutes=1), self.end - timedelta(minutes=1)
            ),
        )

    def test_adjacent_bookings(self):
        self.store.reserve(self.driver, 7, self.start, self.end)
        later = self.end + timedelta(hours=1)
        self.assertIn(7, self.store.available(self.end, later))
        self.store.reserve(self.second, 7, self.end, later)

    def test_stale_search(self):
        self.assertEqual(len(self.other.available(self.start, self.end)), 100)
        self.store.reserve(self.driver, 5, self.start, self.end)
        with self.assertRaisesRegex(ValueError, "taken"):
            self.other.reserve(self.second, 5, self.start, self.end)
        self.assertIn(6, self.other.available(self.start, self.end))

    def test_owner_only_cancellation(self):
        booking = self.store.reserve(self.driver, 3, self.start, self.end)
        self.assertFalse(self.store.cancel(self.second, booking))
        self.assertEqual(self.store.get_user_reservations(self.second), [])
        self.assertTrue(self.store.cancel(self.driver, booking))
        self.assertIn(3, self.store.available(self.start, self.end))

    def test_invalid_times_and_spaces(self):
        for start in [self.end, self.end + timedelta(minutes=5)]:
            with self.assertRaises(ValueError):
                self.store.reserve(self.driver, 1, start, self.end)
        with self.assertRaises(ValueError):
            self.store.reserve(self.driver, 101, self.start, self.end)
