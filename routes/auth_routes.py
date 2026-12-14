"""Register, login, logout (Zheena)."""
import sqlite3

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

import config
from auth import roles
from db import open_db
from routes.util import error
from services.email import valid_address
from services.verification import confirm_link, issue_link

bp = Blueprint("auth", __name__)


def _public(user_row):
    return {"id": user_row["id"], "name": user_row["name"],
            "email": user_row["email"], "role": user_row["role"],
            "email_verified": bool(user_row["email_verified_at"])}


@bp.post("/api/auth/register")
def register():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return error("Request body must be JSON", 400)
    name = " ".join(str(body.get("name", "")).split())
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    if len(name) < 2:
        return error("Name must be at least 2 characters", 400)
    if not valid_address(email):
        return error("Enter a valid email address", 400)
    if len(password) < 8:
        return error("Password must be at least 8 characters", 400)
    if body.get("policy_accepted") is not True:
        return error("Acknowledge the Privacy Notice and agree to the Terms of Use.", 400)
    if body.get("policy_version", config.POLICY_VERSION) != config.POLICY_VERSION:
        return error("The policies have changed. Reload and review them before registering.", 400)
    conn = open_db()
    try:
        cur = conn.execute(
            "INSERT INTO users (name, email, role, password_hash, policy_accepted_at, policy_version)"
            " VALUES (?,?,'applicant',?,CURRENT_TIMESTAMP,?)",
            (name, email, generate_password_hash(password), config.POLICY_VERSION))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return error("An account with this email already exists", 409)
    row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    conn.close()
    session["user"] = _public(row)
    verification = issue_link(row["id"])
    return jsonify(**session["user"], verification=verification), 201


@bp.post("/api/auth/verify-email")
def verify_email():
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or not confirm_link(body.get("token")):
        return error("Invalid, expired or already used link. Sign in and request a new link.", 400)
    return jsonify({"message": "Email verified. Sign in or refresh My applications to continue."})


@bp.post("/api/auth/resend-verification")
@roles("applicant")
def resend_verification():
    result = issue_link(session["user"]["id"])
    if result["mode"] == "unavailable":
        return error("Verification is no longer needed. Refresh your dashboard.", 409)
    if result["mode"] == "limited":
        delay = result["retry_after"]
        return jsonify(error=f"Please wait {delay} seconds before requesting a new link."), 429, {
            "Retry-After": str(delay)}
    return jsonify(result)


@bp.post("/api/auth/login")
def login():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return error("Request body must be JSON", 400)
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    if not email or not password:
        return error("Email and password are required", 400)
    conn = open_db()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    if row is None or not check_password_hash(row["password_hash"], password):
        return error("Wrong email or password", 401)
    session["user"] = _public(row)
    return jsonify(session["user"])


@bp.post("/api/auth/logout")
def logout():
    session.clear()
    return "", 204


@bp.get("/api/auth/me")
def me():
    user = session.get("user")
    if not user:
        return error("Login required", 401)
    conn = open_db()
    row = conn.execute("SELECT * FROM users WHERE id=?", (user["id"],)).fetchone()
    conn.close()
    if not row:
        session.clear()
        return error("Login required", 401)
    return jsonify(_public(row))
