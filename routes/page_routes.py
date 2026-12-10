
"""HTML page routes."""

from flask import Blueprint, render_template

from auth import roles

bp = Blueprint("pages", __name__)


@bp.get("/")
def index():
    # Keep the landing page accessible to everyone,
    # including users who are already logged in.
    return render_template("index.html")


# Pages that use the shared base.html template.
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
        lambda page=_name: render_template(f"{page}.html")
    )


@bp.get("/notifications")
@roles("applicant")
def notifications():
    return render_template("notifications.html")


@bp.get("/audit-trail")
@roles("committee", "coordinator")
def audit_trail():
    return render_template("audit-trail.html")


@bp.get("/architecture")
def architecture():
    return render_template("architecture.html")
