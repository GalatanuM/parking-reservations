import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from mainwindow import MainWindow, demo_account
from parking import Parking


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        self.parking = Parking()
        self.window = MainWindow(self.parking)
        self.addCleanup(self.parking.close)
        self.addCleanup(self.window.close)

    def test_book_and_cancel(self):
        w = self.window
        w.current_user_id = demo_account(self.parking)
        w.find_space()
        self.assertFalse(w.spaces[2].isEnabled())
        w.spaces[18].click()
        self.assertTrue(w.reserve_button.isEnabled())
        w.reserve_button.click()
        self.assertEqual(w.reservations.count(), 1)
        w.reservations.setCurrentRow(0)
        w.delete_reservation()
        self.assertEqual(w.reservations.count(), 0)
        w.find_space()
        self.assertTrue(w.spaces[18].isEnabled())

    def test_date_edits_clear_selection(self):
        w = self.window
        w.current_user_id = demo_account(self.parking)
        w.find_space()
        w.spaces[18].click()
        w.departure.setDateTime(w.arrival.dateTime())
        self.assertFalse(w.reserve_button.isEnabled())
        self.assertEqual(w.group.checkedId(), -1)
        w.check_availability()
        self.assertIn("Departure", w.status.text())

    def test_account_flow(self):
        w = self.window
        for field, value in zip(
            w.registration.values(),
            ["A", "Driver", "a@example.org", "newuser", "demo-pass", "demo-pass"],
        ):
            field.setText(value)
        w.register_user()
        w.credentials["Password"].setText("demo-pass")
        w.login()
        self.assertEqual(w.pages.currentWidget(), w.booking_page)
        w.logout()
        self.assertIsNone(w.current_user_id)
        self.assertEqual(w.pages.currentWidget(), w.login_page)
