PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    salt BLOB NOT NULL,
    password_hash BLOB NOT NULL
);

CREATE TABLE IF NOT EXISTS user_details (
    id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    email_address TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS parking (
    parking_no INTEGER PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    parking_number INTEGER NOT NULL REFERENCES parking(parking_no),
    checkin TEXT NOT NULL,
    checkout TEXT NOT NULL,
    CHECK (checkout > checkin)
);

CREATE INDEX IF NOT EXISTS reservation_times
    ON reservations (parking_number, checkin, checkout);
CREATE INDEX IF NOT EXISTS user_bookings
    ON reservations (user_id, checkin);

CREATE TRIGGER IF NOT EXISTS prevent_overlap
BEFORE INSERT ON reservations
WHEN EXISTS (
    SELECT 1 FROM reservations
    WHERE parking_number = NEW.parking_number
      AND checkin < NEW.checkout AND checkout > NEW.checkin
)
BEGIN
    SELECT RAISE(ABORT, 'space already reserved');
END;
