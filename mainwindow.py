"""A local PySide6 parking reservation desk."""

import argparse
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDateTimeEdit,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from parking import Parking


def label(text, style=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(style)
    return widget


def button(text, target, style="primary"):
    widget = QPushButton(text)
    widget.setObjectName(style)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.clicked.connect(target)
    return widget


def panel():
    box = QFrame()
    box.setObjectName("panel")
    layout = QVBoxLayout(box)
    layout.setContentsMargins(26, 24, 26, 24)
    layout.setSpacing(12)
    return box, layout


class MainWindow(QMainWindow):
    def __init__(self, parking):
        super().__init__()
        self.parking = parking
        self.current_user_id = None
        self.setWindowTitle("Parking reservations")
        self.setStyleSheet(
            Path(__file__).with_name("style.qss").read_text(encoding="utf-8")
        )
        self.resize(1020, 715)
        self.pages = QStackedWidget()
        self.setCentralWidget(self.pages)
        self.login_page = self.account_form(False)
        self.register_page = self.account_form(True)
        self.booking_page = self.parking_form()
        self.reservations_page = self.reservations_form()
        self.status = label("", "feedback")
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addWidget(self.status, 1)
        self.show_page(self.login_page)

    def show_page(self, page):
        self.status.clear()
        self.pages.setCurrentWidget(page)

    def account_form(self, register):
        page = QWidget()
        outer = QVBoxLayout(page)
        card, form = panel()
        card.setFixedWidth(410)
        form.addWidget(label("P   /   PARKING RESERVATIONS", "kicker"))
        form.addWidget(label("Create account" if register else "Welcome back", "title"))
        fields = {}
        names = ["Username", "Password"]
        if register:
            names = [
                "First name",
                "Last name",
                "Email address",
                *names,
                "Repeat password",
            ]
        for name in names:
            edit = QLineEdit()
            edit.setPlaceholderText(name)
            edit.setAccessibleName(name)
            if "password" in name.lower():
                edit.setEchoMode(QLineEdit.EchoMode.Password)
            form.addWidget(edit)
            fields[name] = edit
        if register:
            self.registration = fields
            form.addWidget(button("Create account", self.register_user))
            form.addWidget(
                button(
                    "Back to sign in", lambda: self.show_page(self.login_page), "quiet"
                )
            )
        else:
            self.credentials = fields
            fields["Password"].returnPressed.connect(self.login)
            form.addWidget(button("Sign in", self.login))
            form.addWidget(
                button(
                    "Create account",
                    lambda: self.show_page(self.register_page),
                    "quiet",
                )
            )
        outer.addWidget(card, alignment=Qt.AlignmentFlag.AlignCenter)
        self.pages.addWidget(page)
        return page

    def header(self, title, action, callback):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 24, 36, 12)
        layout.setSpacing(18)
        bar = QHBoxLayout()
        bar.addWidget(label("P   /   PARKING RESERVATIONS", "kicker"))
        bar.addStretch()
        bar.addWidget(button(action, callback, "quiet"))
        bar.addWidget(button("Sign out", self.logout, "quiet"))
        layout.addLayout(bar)
        layout.addWidget(label(title, "title"))
        self.pages.addWidget(page)
        return page, layout

    def parking_form(self):
        page, layout = self.header(
            "Find a space", "My reservations", self.my_reservations
        )
        body = QHBoxLayout()
        body.setSpacing(20)
        settings, form = panel()
        settings.setFixedWidth(305)
        form.addWidget(label("Your stay", "subhead"))
        self.arrival, self.departure = QDateTimeEdit(), QDateTimeEdit()
        for title, field in (("Arrival", self.arrival), ("Departure", self.departure)):
            field.setAccessibleName(title)
            field.setCalendarPopup(True)
            field.setDisplayFormat("dd MMM yyyy   HH:mm")
            form.addWidget(label(title, "muted"))
            form.addWidget(field)
        form.addWidget(button("Check availability", self.check_availability))
        form.addStretch()
        self.selection = label("Select a space", "subhead")
        form.addWidget(self.selection)
        self.reserve_button = button("Reserve space", self.reserve)
        form.addWidget(self.reserve_button)
        body.addWidget(settings)

        lot, lot_layout = panel()
        self.count = label("Available spaces", "subhead")
        lot_layout.addWidget(self.count)
        grid = QGridLayout()
        grid.setSpacing(6)
        self.group = QButtonGroup(self)
        self.spaces = {}
        for n in range(1, 101):
            space = QPushButton(f"{n:02}")
            space.setObjectName("space")
            space.setCheckable(True)
            space.setCursor(Qt.CursorShape.PointingHandCursor)
            space.setAccessibleName(f"Space {n}")
            self.group.addButton(space, n)
            self.spaces[n] = space
            grid.addWidget(space, (n - 1) // 10, (n - 1) % 10)
        self.group.idClicked.connect(self.select_space)
        lot_layout.addLayout(grid)
        legend = QHBoxLayout()
        for name, kind in [
            ("Available", "open"),
            ("Selected", "chosen"),
            ("Reserved", "busy"),
        ]:
            legend.addWidget(label(name, kind))
        legend.addStretch()
        lot_layout.addLayout(legend)
        body.addWidget(lot, 1)
        layout.addLayout(body, 1)
        self.arrival.dateTimeChanged.connect(self.invalidate)
        self.departure.dateTimeChanged.connect(self.invalidate)
        self.reset_dates()
        return page

    def reset_dates(self):
        start = datetime.now().replace(second=0, microsecond=0) + timedelta(minutes=5)
        self.arrival.setDateTime(QDateTime(start))
        self.departure.setDateTime(QDateTime(start + timedelta(hours=2)))

    def reservations_form(self):
        page, layout = self.header("My reservations", "Find a space", self.find_space)
        box, content = panel()
        self.reservations = QListWidget()
        content.addWidget(self.reservations)
        content.addWidget(
            button("Cancel selected reservation", self.delete_reservation, "cancel")
        )
        layout.addWidget(box)
        return page

    def register_user(self):
        values = {key: field.text() for key, field in self.registration.items()}
        if values["Password"] != values["Repeat password"]:
            self.status.setText("The passwords must match.")
            return
        try:
            self.parking.register_user(
                values["Username"],
                values["Password"],
                values["First name"],
                values["Last name"],
                values["Email address"],
            )
        except (ValueError, sqlite3.Error) as error:
            self.status.setText(str(error))
            return
        for field in self.registration.values():
            field.clear()
        self.credentials["Username"].setText(values["Username"])
        self.show_page(self.login_page)
        self.status.setText("Account created. Sign in to book a space.")

    def login(self):
        try:
            self.current_user_id = self.parking.login(
                self.credentials["Username"].text(), self.credentials["Password"].text()
            )
        except (ValueError, sqlite3.Error) as error:
            self.status.setText(str(error))
            return
        finally:
            self.credentials["Password"].clear()
        self.reset_dates()
        self.find_space()

    def logout(self):
        self.current_user_id = None
        self.credentials["Username"].clear()
        self.reservations.clear()
        self.invalidate()
        self.show_page(self.login_page)

    def times(self):
        return self.arrival.dateTime().toPython(), self.departure.dateTime().toPython()

    def invalidate(self):
        self.reserve_button.setEnabled(False)
        self.selection.setText("Select a space")
        self.count.setText("Check the new dates to see spaces")
        self.group.setExclusive(False)
        for space in self.spaces.values():
            space.setChecked(False)
            space.setEnabled(False)
        self.group.setExclusive(True)
        if hasattr(self, "status"):
            self.status.clear()

    def find_space(self):
        self.show_page(self.booking_page)
        self.check_availability()

    def check_availability(self):
        self.invalidate()
        try:
            available = self.parking.available(*self.times())
        except (ValueError, sqlite3.Error) as error:
            self.status.setText(str(error))
            return
        for n in available:
            self.spaces[n].setEnabled(True)
        self.count.setText(f"{len(available)} of 100 spaces available")

    def select_space(self, n):
        self.selection.setText(f"Space {n:02}")
        self.reserve_button.setEnabled(True)

    def reserve(self):
        number = self.group.checkedId()
        if number < 1:
            return
        try:
            self.parking.reserve(self.current_user_id, number, *self.times())
        except (ValueError, sqlite3.Error) as error:
            self.check_availability()
            self.status.setText(str(error))
            return
        self.my_reservations()
        self.status.setText(f"Space {number:02} reserved.")

    def my_reservations(self):
        self.show_page(self.reservations_page)
        self.reservations.clear()
        for booking_id, number, start, end in self.parking.get_user_reservations(
            self.current_user_id
        ):
            item = QListWidgetItem(
                f"Space {number:02}       {start[:16]}    →    {end[:16]}"
            )
            item.setData(Qt.ItemDataRole.UserRole, booking_id)
            self.reservations.addItem(item)
        if not self.reservations.count():
            self.status.setText("You have no reservations.")

    def delete_reservation(self):
        item = self.reservations.currentItem()
        if item is None:
            self.status.setText("Select the reservation to cancel.")
            return
        self.parking.cancel(self.current_user_id, item.data(Qt.ItemDataRole.UserRole))
        self.my_reservations()
        self.status.setText("Reservation cancelled.")


def demo_account(parking):
    user = parking.register_user(
        "demo", "local-demo", "Demo", "Driver", "demo@example.org"
    )
    start = datetime.now().replace(second=0, microsecond=0)
    for n in (
        2,
        5,
        6,
        12,
        14,
        21,
        22,
        23,
        30,
        34,
        36,
        48,
        49,
        55,
        60,
        67,
        75,
        76,
        80,
        84,
        95,
        98,
    ):
        parking.reserve(user, n, start, start + timedelta(hours=4))
    return parking.register_user(
        "guest", "local-demo", "Guest", "Driver", "guest@example.org"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--demo", action="store_true", help="Run with temporary example data"
    )
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    if args.demo:
        database = Parking()
    else:
        folder = Path.home() / ".parking-reservations"
        folder.mkdir(exist_ok=True)
        database = Parking(folder / "parking.db")
    window = MainWindow(database)
    if args.demo:
        window.current_user_id = demo_account(database)
        window.find_space()
    window.show()
    try:
        sys.exit(app.exec())
    finally:
        database.close()
