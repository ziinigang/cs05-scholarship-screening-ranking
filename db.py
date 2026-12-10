
"""SQLite helpers and schema."""
import os
import sqlite3

from flask import current_app


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK (role IN ('applicant','committee','coordinator')),
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scholarships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    sponsor TEXT NOT NULL,
    slots INTEGER NOT NULL,
    max_gwa REAL NOT NULL,
    income_ceiling REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    student_no TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    gwa REAL NOT NULL,
    income REAL NOT NULL,
    province TEXT NOT NULL,
    municipality TEXT NOT NULL,
    essay_score REAL DEFAULT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    score REAL,
    rank INTEGER,
    reason TEXT DEFAULT '',
    submitted_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id),
    committee_id INTEGER NOT NULL REFERENCES users(id),
    decision TEXT NOT NULL CHECK (decision IN ('approve','reject','hold')),
    remarks TEXT DEFAULT '',
    decided_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    action TEXT NOT NULL,
    detail TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    application_id INTEGER NOT NULL REFERENCES applications(id),
    decision TEXT NOT NULL CHECK (decision IN ('approve','reject','hold')),
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    stage TEXT NOT NULL,
    status TEXT NOT NULL,
    records_in INTEGER,
    records_out INTEGER,
    rejected INTEGER,
    seconds REAL,
    started_at TEXT
);
"""


def get_connection(db_path):
    folder = os.path.dirname(db_path)
    if folder:
        os.makedirs(folder, exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _migrate_nullable_essay_score(conn):
    """Allow essay_score to be NULL in existing databases."""
    columns = conn.execute(
        "PRAGMA table_info(applications)"
    ).fetchall()

    essay_column = next(
        (column for column in columns if column["name"] == "essay_score"),
        None,
    )

    if essay_column is None or essay_column["notnull"] == 0:
        return

    foreign_keys_were_enabled = conn.execute(
        "PRAGMA foreign_keys"
    ).fetchone()[0]

    try:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("BEGIN IMMEDIATE")

        conn.execute("""
            CREATE TABLE applications_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id),
                student_no TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                gwa REAL NOT NULL,
                income REAL NOT NULL,
                province TEXT NOT NULL,
                municipality TEXT NOT NULL,
                essay_score REAL DEFAULT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                score REAL,
                rank INTEGER,
                reason TEXT DEFAULT '',
                submitted_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            INSERT INTO applications_new (
                id, user_id, student_no, name, gwa, income,
                province, municipality, essay_score, status,
                score, rank, reason, submitted_at
            )
            SELECT
                id, user_id, student_no, name, gwa, income,
                province, municipality, essay_score, status,
                score, rank, reason, submitted_at
            FROM applications
        """)

        conn.execute("DROP TABLE applications")
        conn.execute(
            "ALTER TABLE applications_new RENAME TO applications"
        )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        if foreign_keys_were_enabled:
            conn.execute("PRAGMA foreign_keys = ON")


def init_db(conn):
    conn.executescript(SCHEMA)
    _migrate_nullable_essay_score(conn)
    conn.commit()


def open_db():
    """Open a connection to the database of the running Flask app."""
    return get_connection(current_app.config["DB_PATH"])
