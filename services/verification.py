"""Account-bound links, stored as SHA-256 digests and consumed in one transaction."""
import hashlib
import re
import secrets
import time
from contextlib import closing

from db import open_db
from pipeline.exceptions import EmailServiceError
from services.email import send_verification_email

LIFETIME_MINUTES = 30
COOLDOWN_SECONDS = 60
HOURLY_LIMIT = 5


def _digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def issue_link(user_id):
    with closing(open_db()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM users WHERE id=? AND role='applicant'",
                           (user_id,)).fetchone()
        if not row or row["email_verified_at"]:
            return {"mode": "unavailable"}
        now = int(time.time())
        start = row["verification_window_at"] or now
        count = row["verification_count"]
        if now - start >= 3600:
            start, count = now, 0
        wait = (row["verification_sent_at"] or 0) + COOLDOWN_SECONDS - now
        if count >= HOURLY_LIMIT:
            wait = max(wait, start + 3600 - now)
        if wait > 0:
            return {"mode": "limited", "retry_after": wait}

        token = secrets.token_urlsafe(32)
        conn.execute(
            "UPDATE users SET verification_token_hash=?, verification_expires_at=?,"
            " verification_sent_at=?, verification_window_at=?, verification_count=? WHERE id=?",
            (_digest(token), now + 60 * LIFETIME_MINUTES, now, start, count + 1, user_id))

    # Release SQLite's writer lock before contacting Resend. Never return a token or provider body.
    try:
        result = send_verification_email(row["email"], token, LIFETIME_MINUTES)
        return {"mode": result["mode"]}
    except EmailServiceError:
        return {"mode": "failed"}


def confirm_link(token):
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        return False
    with closing(open_db()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        changed = conn.execute(
            "UPDATE users SET email_verified_at=CURRENT_TIMESTAMP, verification_token_hash=NULL,"
            " verification_expires_at=NULL WHERE role='applicant' AND email_verified_at IS NULL"
            " AND verification_token_hash=? AND verification_expires_at>?",
            (_digest(token), int(time.time())))
        return changed.rowcount == 1
