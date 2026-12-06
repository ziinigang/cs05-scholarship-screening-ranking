"""HTML pages (Danica serves them; Zheena owns the page templates)."""
import os

from flask import Blueprint, render_template, send_from_directory

import config

bp = Blueprint("pages", __name__)


@bp.get("/")
def index():
    return render_template("index.html")


for _name in ("login", "register", "apply", "dashboard", "pipeline", "compare"):
    bp.add_url_rule(f"/{_name}", _name, (lambda n: lambda: render_template(f"{n}.html"))(_name))


@bp.get("/architecture")
def architecture():
    return send_from_directory(os.path.join(config.BASE_DIR, "docs"), "architecture.html")
