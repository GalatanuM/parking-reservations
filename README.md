<h1 align="center">Parking reservations</h1>
<p align="center"><strong>Find a space, reserve a time window and manage bookings in one desktop app.</strong></p>
<p align="center"><a href="#try-the-demo">Try the demo</a> · <a href="schema.sql">Explore the SQL</a> · <a href="#can-two-drivers-book-the-same-space">How booking works</a> · <a href="#contributing">Contribute</a></p>

![The running PySide6 application showing 78 available spaces, occupied spaces in gray and space 37 selected](docs/availability.png)

I built this as a relational database project. It uses **Python, PySide6 and SQLite** to manage 100 parking spaces. The desktop interface shows which spaces are free for a selected interval. SQLite applies the same rule again when the reservation is written.

## Try the demo

Use Python 3.12 and a desktop environment. The Qt bindings in this project are PySide6.

```sh
git clone https://github.com/GalatanuM/parking-reservations.git
cd parking-reservations
python -m venv .venv
```

Activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash. Then run

```sh
python -m pip install -r requirements.txt
python mainwindow.py --demo
```

The demo signs you in as a guest and creates 22 example bookings in memory. Select **37**, click **Reserve space**, then look under **My reservations**. Select the booking and cancel it. Return to **Find a space** and check that 37 is available again. Closing the demo discards its data.

Run `python mainwindow.py` without the flag to use a persistent database. Create a local account, sign in, set your arrival and departure and click **Check availability**. Changing either time clears the previous selection.

## Can two drivers book the same space?

Two people can see the same space in their search results. The first reservation wins. A SQLite trigger rejects the second insert if the two time windows overlap. A driver leaving at 10:00 and another arriving at 10:00 can share the space.

```sql
existing.checkin < requested.checkout
AND existing.checkout > requested.checkin
```

The [availability query](parking.py) and [insert trigger](schema.sql) use this comparison across calendar days. The [tests](tests/test_parking.py) include a stale result from a second database connection, adjacent bookings, a stay across midnight and cancellation by the wrong account.

## Project structure

| File | Responsibility |
| --- | --- |
| [mainwindow.py](mainwindow.py) | Account forms, date selection, space grid and reservation list |
| [style.qss](style.qss) | Qt styles and availability colors |
| [parking.py](parking.py) | Login, registration, availability, reservation and cancellation |
| [schema.sql](schema.sql) | Users, profiles, spaces, reservations, indexes and conflict handling |
| [tests/test_window.py](tests/test_window.py) | Offscreen tests for registration, selection, booking and cancellation |

This edition adapts the original four-screen Qt project into a resizable interface with a separate data layer, a visual space grid and an isolated demo. The persistent database lives in `~/.parking-reservations/parking.db` under your home directory. No personal records or prebuilt database are included.

The app is a local coursework project. Times use a single local clock. Passwords are stored as salted PBKDF2 hashes. Profile fields and booking times are stored locally in plain text. Use fictional details for testing.

## Contributing

Run `python -m unittest discover -s tests -v`. The UI tests use Qt's offscreen platform. On Linux, install the system libraries required by Qt if the platform plugin cannot load.

For a change to the booking rules, include a test showing the interval that should succeed or fail. For a UI change, include a screenshot using demo data. Pull requests are welcome.

[MIT license](LICENSE) · [Marco's portfolio](https://galatanum.github.io/#work)
