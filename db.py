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
    essay_score REAL NOT NULL DEFAULT 0,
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


def init_db(conn):
    conn.executescript(SCHEMA)
    conn.commit()


def open_db():
    """Open a connection to the database of the running Flask app."""
    return get_connection(current_app.config["DB_PATH"])
