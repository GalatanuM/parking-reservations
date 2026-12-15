"""SQLite data access for the desktop parking reservation app."""

import hashlib
import hmac
import secrets
import sqlite3
from pathlib import Path


def password_digest(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)


def interval(start, end):
    if start.tzinfo or end.tzinfo:
        raise ValueError("Use local times without time zones.")
    if end <= start:
        raise ValueError("Departure must be after arrival.")
    return start.isoformat(" "), end.isoformat(" ")


class Parking:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.executescript(
            Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        )
        with self.db:
            self.db.executemany(
                "INSERT OR IGNORE INTO parking VALUES (?)",
                [(number,) for number in range(1, 101)],
            )

    def close(self):
        self.db.close()

    def register_user(self, username, password, first_name, last_name, email):
        username, first_name, last_name, email = [
            text.strip() for text in (username, first_name, last_name, email)
        ]
        if not all([username, password, first_name, last_name, email]):
            raise ValueError("Complete all the fields.")
        if "@" not in email or email.startswith("@") or email.endswith("@"):
            raise ValueError("Enter an email address.")
        if len(password) < 8:
            raise ValueError("Use at least eight characters for your password.")
        salt = secrets.token_bytes(16)
        digest = password_digest(password, salt)
        try:
            with self.db:
                user_id = self.db.execute(
                    "INSERT INTO users (username, salt, password_hash) VALUES (?, ?, ?)",
                    (username, salt, digest),
                ).lastrowid
                self.db.execute(
                    "INSERT INTO user_details VALUES (?, ?, ?, ?)",
                    (user_id, first_name, last_name, email),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError("Choose a different username.") from exc
        return user_id

    def login(self, username, password):
        row = self.db.execute(
            "SELECT id, salt, password_hash FROM users WHERE username=?",
            (username.strip(),),
        ).fetchone()
        if row and hmac.compare_digest(password_digest(password, row[1]), row[2]):
            return row[0]
        raise ValueError("The username or password is incorrect.")

    def available(self, start, end):
        checkin, checkout = interval(start, end)
        rows = self.db.execute(
            """
            SELECT parking_no FROM parking AS p
            WHERE NOT EXISTS (
                SELECT 1 FROM reservations AS r
                WHERE r.parking_number = p.parking_no
                  AND r.checkin < ? AND r.checkout > ?
            ) ORDER BY parking_no
        """,
            (checkout, checkin),
        )
        return [row[0] for row in rows]

    def reserve(self, user_id, number, start, end):
        checkin, checkout = interval(start, end)
        try:
            with self.db:
                return self.db.execute(
                    """
                    INSERT INTO reservations (user_id, parking_number, checkin, checkout)
                    VALUES (?, ?, ?, ?)
                """,
                    (user_id, number, checkin, checkout),
                ).lastrowid
        except sqlite3.IntegrityError as exc:
            if "space already reserved" in str(exc):
                raise ValueError("This space was just taken. Choose another.") from exc
            raise ValueError("Unknown account or parking space.") from exc

    def get_user_reservations(self, user_id):
        return self.db.execute(
            """
            SELECT id, parking_number, checkin, checkout
            FROM reservations WHERE user_id = ? ORDER BY checkin, parking_number
        """,
            (user_id,),
        ).fetchall()

    def cancel(self, user_id, reservation_id):
        with self.db:
            result = self.db.execute(
                "DELETE FROM reservations WHERE user_id=? AND id=?",
                (user_id, reservation_id),
            )
            return result.rowcount == 1
