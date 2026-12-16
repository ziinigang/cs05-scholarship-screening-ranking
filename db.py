"""SQLite helpers and schema."""
import os
import sqlite3

from flask import current_app

SCHEMA_VERSION = 7

# Additive upgrades after v2. Keep old programs visible without guessing their coverage.
ADDITIONS = {
    "users": {
        "policy_accepted_at": "TEXT",
        "policy_version": "TEXT",
        "email_verified_at": "TEXT",
        "verification_token_hash": "TEXT",
        "verification_expires_at": "INTEGER",
        "verification_sent_at": "INTEGER",
        "verification_window_at": "INTEGER",
        "verification_count": "INTEGER NOT NULL DEFAULT 0",
    },
    "notifications": {
        "evaluation_id": "INTEGER REFERENCES evaluations(id)",
        "email_status": "TEXT NOT NULL DEFAULT 'unknown'",
        "email_provider_id": "TEXT",
    },
    "applications": {"locality_code": "TEXT"},
    "scholarships": {
        "funding_type": "TEXT CHECK (funding_type IN ('public','private'))",
        "coverage": "TEXT NOT NULL DEFAULT 'unspecified' CHECK (coverage IN "
                    "('unspecified','nationwide','province','municipality'))",
        "coverage_province": "TEXT NOT NULL DEFAULT ''",
        "coverage_municipality": "TEXT NOT NULL DEFAULT ''",
        "coverage_code": "TEXT",
    },
}

TABLES = {
    "users": """
CREATE TABLE IF NOT EXISTS {name} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK (role IN ('applicant','committee','coordinator')),
    password_hash TEXT NOT NULL
)""",
    "scholarships": """
CREATE TABLE IF NOT EXISTS {name} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    sponsor TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    slots INTEGER NOT NULL CHECK (slots >= 1),
    max_gwa REAL NOT NULL DEFAULT 2.0,
    income_ceiling REAL NOT NULL DEFAULT 250000,
    target_province TEXT NOT NULL DEFAULT 'Pangasinan',
    deadline TEXT DEFAULT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','closed')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)""",
    "applications": """
CREATE TABLE IF NOT EXISTS {name} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scholarship_id INTEGER NOT NULL DEFAULT 1 REFERENCES scholarships(id),
    user_id INTEGER REFERENCES users(id),
    student_no TEXT NOT NULL,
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
    submitted_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (scholarship_id, student_no)
)""",
    "documents": """
CREATE TABLE IF NOT EXISTS {name} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id),
    doc_type TEXT NOT NULL CHECK (doc_type IN ('gwa_proof','residency_proof','income_proof')),
    stored_name TEXT NOT NULL,
    original_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (application_id, doc_type)
)""",
    "evaluations": """
CREATE TABLE IF NOT EXISTS {name} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id),
    committee_id INTEGER NOT NULL REFERENCES users(id),
    decision TEXT NOT NULL CHECK (decision IN ('approve','reject','hold','waitlist')),
    remarks TEXT DEFAULT '',
    decided_at TEXT DEFAULT CURRENT_TIMESTAMP
)""",
    "audit_log": """
CREATE TABLE IF NOT EXISTS {name} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    action TEXT NOT NULL,
    detail TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)""",
    "notifications": """
CREATE TABLE IF NOT EXISTS {name} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    application_id INTEGER NOT NULL REFERENCES applications(id),
    decision TEXT NOT NULL CHECK (decision IN ('approve','reject','hold','waitlist')),
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)""",
    "pipeline_runs": """
CREATE TABLE IF NOT EXISTS {name} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    stage TEXT NOT NULL,
    status TEXT NOT NULL,
    records_in INTEGER,
    records_out INTEGER,
    rejected INTEGER,
    seconds REAL,
    started_at TEXT
)""",
}

EXTRAS = """
CREATE INDEX IF NOT EXISTS idx_applications_user ON applications(user_id);
CREATE INDEX IF NOT EXISTS idx_applications_scholarship ON applications(scholarship_id, rank);
CREATE INDEX IF NOT EXISTS idx_evaluations_application ON evaluations(application_id, id);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id);
CREATE VIEW IF NOT EXISTS latest_decisions AS
    SELECT e.application_id, e.decision
    FROM evaluations e
    WHERE e.id = (SELECT MAX(id) FROM evaluations WHERE application_id = e.application_id);
"""

# Tables whose shape changed in version 2; older databases are rebuilt with their data kept.
UPGRADED_TABLES = ("scholarships", "applications", "evaluations", "notifications")


def schema_sql():
    def definition(name, sql):
        columns = ADDITIONS.get(name, {})
        extra = "".join(f",\n    {key} {kind}" for key, kind in columns.items())
        # New columns must precede table-level constraints such as application uniqueness.
        fields, constraint, rest = sql.format(name=name).removesuffix(")").partition(",\n    UNIQUE ")
        return fields + extra + constraint + rest + ")"

    tables = ";\n".join(definition(name, sql) for name, sql in TABLES.items())
    return tables + ";\n" + EXTRAS


def get_connection(db_path):
    folder = os.path.dirname(db_path)
    if folder:
        os.makedirs(folder, exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


# Per-column fixes applied while copying old rows into the new schema.
COPY_FIXES = {
    ("scholarships", "slots"): "MAX(COALESCE(slots, 1), 1)",
}


def _rebuild_table(conn, table):
    """Recreate one table with the current schema and copy the columns both versions share."""
    old_columns = [c["name"] for c in conn.execute(f"PRAGMA table_info({table})")]
    conn.execute(f"DROP TABLE IF EXISTS {table}__new")
    conn.execute(TABLES[table].format(name=f"{table}__new"))
    new_columns = [c["name"] for c in conn.execute(f"PRAGMA table_info({table}__new)")]
    shared = [c for c in old_columns if c in new_columns]
    cols = ", ".join(shared)
    exprs = ", ".join(COPY_FIXES.get((table, c), c) for c in shared)
    conn.execute(f"INSERT INTO {table}__new ({cols}) SELECT {exprs} FROM {table}")
    conn.execute(f"DROP TABLE {table}")
    conn.execute(f"ALTER TABLE {table}__new RENAME TO {table}")


def _upgrade(conn, existing):
    """Bring a version 0/1 database up to version 2 without losing rows."""
    conn.commit()
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DROP VIEW IF EXISTS latest_decisions")
        for table in UPGRADED_TABLES:
            if table in existing:
                _rebuild_table(conn, table)
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def _map_locations(conn):
    """Leave names, scoring inputs and uncertain rows untouched."""
    from services.psgc import get_directory
    directory = get_directory()
    for row in conn.execute("SELECT id, coverage, coverage_province, coverage_municipality"
                            " FROM scholarships WHERE coverage_code IS NULL"
                            " AND coverage IN ('province','municipality')"):
        town = row["coverage_municipality"]
        if (row["coverage"] == "municipality") != bool(town.strip()):
            continue
        code = directory.legacy_code(row["coverage_province"], town)
        if code:
            conn.execute("UPDATE scholarships SET coverage_code=? WHERE id=?", (code, row["id"]))
    for row in conn.execute("SELECT id, province, municipality FROM applications"
                            " WHERE locality_code IS NULL AND trim(municipality) != ''"):
        code = directory.legacy_code(row["province"], row["municipality"])
        if code:
            conn.execute("UPDATE applications SET locality_code=? WHERE id=?", (code, row["id"]))


def init_db(conn):
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        raise RuntimeError("Database schema is newer than this application")
    existing = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    if version < 2 and "applications" in existing:
        _upgrade(conn, existing)
    conn.executescript(schema_sql())
    if version < SCHEMA_VERSION:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            for table, additions in ADDITIONS.items():
                names = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
                for name, kind in additions.items():
                    if name not in names:
                        conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
            if version < 4:
                # Only explicit funding statements from the original fictional dataset.
                fields = {r["name"] for r in conn.execute("PRAGMA table_info(scholarships)")}
                if {"sponsor", "description"} <= fields:
                    for sponsor, funding in (("Provincial Government", "public"),
                                             ("Private Donor Fund", "private")):
                        conn.execute(
                            "UPDATE scholarships SET funding_type=? WHERE funding_type IS NULL"
                            " AND sponsor=? AND description LIKE ?",
                            (funding, sponsor, f"% Funded by the {sponsor}."))
            if version < 7:
                _map_locations(conn)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def open_db():
    """Open a connection to the database of the running Flask app."""
    return get_connection(current_app.config["DB_PATH"])
