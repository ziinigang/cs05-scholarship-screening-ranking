
"""Versioned SQLite database migrations."""

LATEST_SCHEMA_VERSION = 1


def _columns(conn, table):
    return {
        row["name"]
        for row in conn.execute(f'PRAGMA table_info("{table}")')
    }


def _add_column(conn, table, definition):
    column_name = definition.split()[0]

    if column_name not in _columns(conn, table):
        conn.execute(
            f'ALTER TABLE "{table}" ADD COLUMN {definition}'
        )


def migrate_to_v1(conn):
    """Add multi-scholarship support while preserving existing records."""

    foreign_keys_were_enabled = conn.execute(
        "PRAGMA foreign_keys"
    ).fetchone()[0]

    # Foreign-key enforcement can only be changed outside a transaction.
    conn.execute("PRAGMA foreign_keys = OFF")

    try:
        conn.execute("BEGIN IMMEDIATE")

        # 1. Add configuration fields to existing scholarships.
        scholarship_columns = (
            "description TEXT NOT NULL DEFAULT ''",
            "benefits TEXT NOT NULL DEFAULT ''",
            "deadline TEXT",
            "is_archived INTEGER NOT NULL DEFAULT 0",
            "is_published INTEGER NOT NULL DEFAULT 0",
            "accepting_applications INTEGER NOT NULL DEFAULT 0",
            """weights_json TEXT NOT NULL DEFAULT
            '{"gwa":0.5,"income":0.3,"residency":0.1,"essay":0.1}'""",
        )

        for definition in scholarship_columns:
            _add_column(conn, "scholarships", definition)

        # 2. Create an archived scholarship for old applications.
        application_count = conn.execute(
            "SELECT COUNT(*) FROM applications"
        ).fetchone()[0]

        legacy_id = None

        if application_count:
            conn.execute("""
                INSERT INTO scholarships (
                    title,
                    sponsor,
                    slots,
                    max_gwa,
                    income_ceiling,
                    description,
                    benefits,
                    deadline,
                    is_archived,
                    is_published,
                    accepting_applications
                )
                VALUES (
                    'Legacy / Imported Demo Applications',
                    'System Archive',
                    0,
                    2.0,
                    250000.0,
                    'Archived applications imported from the previous system.',
                    '',
                    NULL,
                    1,
                    0,
                    0
                )
            """)

            legacy_id = conn.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]

        # 3. Rebuild applications with scholarship-specific uniqueness.
        conn.execute("""
            CREATE TABLE applications_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id),
                scholarship_id INTEGER NOT NULL
                    REFERENCES scholarships(id),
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
            )
        """)

        if application_count:
            conn.execute("""
                INSERT INTO applications_new (
                    id,
                    user_id,
                    scholarship_id,
                    student_no,
                    name,
                    gwa,
                    income,
                    province,
                    municipality,
                    essay_score,
                    status,
                    score,
                    rank,
                    reason,
                    submitted_at
                )
                SELECT
                    id,
                    user_id,
                    ?,
                    student_no,
                    name,
                    gwa,
                    income,
                    province,
                    municipality,
                    essay_score,
                    status,
                    score,
                    rank,
                    reason,
                    submitted_at
                FROM applications
            """, (legacy_id,))

        conn.execute("DROP TABLE applications")

        conn.execute("""
            ALTER TABLE applications_new
            RENAME TO applications
        """)

        # 4. Create scholarship-specific document requirements.
        conn.execute("""
            CREATE TABLE scholarship_requirements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scholarship_id INTEGER NOT NULL
                    REFERENCES scholarships(id) ON DELETE CASCADE,
                document_key TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                is_required INTEGER NOT NULL DEFAULT 1,
                group_key TEXT,
                accepted_types TEXT NOT NULL DEFAULT '',
                UNIQUE (scholarship_id, document_key)
            )
        """)

        # 5. Create application document records.
        conn.execute("""
            CREATE TABLE application_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                application_id INTEGER NOT NULL
                    REFERENCES applications(id) ON DELETE CASCADE,
                requirement_id INTEGER
                    REFERENCES scholarship_requirements(id),
                document_key TEXT NOT NULL,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL UNIQUE,
                mime_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 6. Add indexes for common queries.
        conn.execute("""
            CREATE INDEX idx_applications_scholarship
            ON applications(scholarship_id)
        """)

        conn.execute("""
            CREATE INDEX idx_applications_user
            ON applications(user_id)
        """)

        conn.execute("""
            CREATE INDEX idx_documents_application
            ON application_documents(application_id)
        """)

        # 7. Record the completed migration.
        conn.execute("PRAGMA user_version = 1")

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        if foreign_keys_were_enabled:
            conn.execute("PRAGMA foreign_keys = ON")


def migrate(conn):
    """Apply any database migrations that have not run yet."""

    version = conn.execute(
        "PRAGMA user_version"
    ).fetchone()[0]

    if version < 1:
        migrate_to_v1(conn)

    version = conn.execute(
        "PRAGMA user_version"
    ).fetchone()[0]

    if version != LATEST_SCHEMA_VERSION:
        raise RuntimeError(
            f"Unsupported database version: {version}"
        )
