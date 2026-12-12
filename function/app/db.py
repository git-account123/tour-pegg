import os, sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS tours(
    id INTEGER PRIMARY KEY,
    title TEXT,
    date TEXT,
    time TEXT,
    meeting_point TEXT,
    price INTEGER,
    capacity INTEGER,
    guide TEXT,
    driver TEXT,
    notes TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS tickets(
    code TEXT PRIMARY KEY,
    tour_id INTEGER,
    name TEXT,
    phone TEXT,
    qty INTEGER,
    status TEXT DEFAULT 'reserved',
    visitor TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS invites(
    email TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    invited_by TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS notifications(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    role TEXT NOT NULL,
    tour_id INTEGER,
    tour_title TEXT NOT NULL DEFAULT '',
    action TEXT NOT NULL,
    message TEXT NOT NULL,
    sent_by TEXT NOT NULL DEFAULT '',
    read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS locations(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tour_id INTEGER NOT NULL,
    user_email TEXT NOT NULL,
    role TEXT NOT NULL,
    lat REAL NOT NULL,
    lng REAL NOT NULL,
    accuracy REAL DEFAULT 0,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


def connect():
    # SQLite is for local development. Use persistent storage when deployed.
    con = sqlite3.connect(os.getenv("DB_PATH", "tours.db"), isolation_level=None)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    columns = {row["name"] for row in con.execute("PRAGMA table_info(tickets)")}
    if "visitor" not in columns:
        con.execute("ALTER TABLE tickets ADD COLUMN visitor TEXT NOT NULL DEFAULT ''")
    con.execute("CREATE INDEX IF NOT EXISTS tickets_visitor_idx ON tickets(visitor)")
    # Columns added for cancellation and the meeting-point pin.
    tour_columns = {row["name"] for row in con.execute("PRAGMA table_info(tours)")}
    for name, ddl in (
        ("status", "TEXT NOT NULL DEFAULT 'active'"),
        ("cancel_reason", "TEXT NOT NULL DEFAULT ''"),
        ("lat", "REAL"),
        ("lng", "REAL"),
    ):
        if name not in tour_columns:
            con.execute(f"ALTER TABLE tours ADD COLUMN {name} {ddl}")
    con.execute("CREATE INDEX IF NOT EXISTS notifications_recipient_idx ON notifications(recipient, read)")
    con.execute("CREATE INDEX IF NOT EXISTS locations_tour_user_idx ON locations(tour_id, user_email)")
    return con
