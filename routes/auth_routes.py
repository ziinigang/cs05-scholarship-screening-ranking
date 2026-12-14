"""Register, login, logout (Zheena)."""
import re
import sqlite3

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

import config
from db import open_db
from routes.util import error

bp = Blueprint("auth", __name__)
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _public(user_row):
    return {"id": user_row["id"], "name": user_row["name"],
            "email": user_row["email"], "role": user_row["role"]}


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
    if not EMAIL.match(email):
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
    return jsonify(session["user"]), 201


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
    return jsonify(user)
