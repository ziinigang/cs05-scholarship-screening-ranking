
"""HTML pages (Danica serves them; Zheena owns the page templates)."""
import os

from flask import Blueprint, render_template, send_from_directory, session, redirect

import config
from auth import roles

bp = Blueprint("pages", __name__)


@bp.get("/")
def index():
    user = session.get("user")

    if user:
        role = user.get("role")

        if role == "applicant":
            return redirect("/applicant-dashboard")

        if role in ("committee", "coordinator"):
            return redirect("/dashboard")

    return render_template("index.html")


for _name in (
    "login",
    "register",
    "apply",
    "applicant-dashboard",
    "dashboard",
    "pipeline",
    "compare"
):
    bp.add_url_rule(
        f"/{_name}",
        _name,
        (lambda n: lambda: render_template(f"{n}.html"))(_name)
    )


@bp.get("/audit-trail")
@roles("committee", "coordinator")
def audit_trail():
    return render_template("audit-trail.html")


@bp.get("/architecture")
def architecture():
    return send_from_directory(
        os.path.join(config.BASE_DIR, "docs"),
        "architecture.html"
    )
