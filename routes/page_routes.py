"""HTML page routes. The pages call the JSON API; role checks also happen in the API."""
from flask import Blueprint, redirect, render_template, request, session, url_for

bp = Blueprint("pages", __name__)

# URL -> template for pages anyone can open (the page itself asks the API for data).
PUBLIC_PAGES = {
    "/": "index.html",
    "/login": "login.html",
    "/register": "register.html",
    "/privacy": "privacy.html",
    "/terms": "terms.html",
    "/verify-email": "verify-email.html",
    "/scholarships": "scholarships.html",
    "/architecture": "architecture.html",
    "/compare": "compare.html",
}

STAFF = ("committee", "coordinator")

# URL -> (template, roles allowed). Signed-out visitors go to /login, other roles to their home.
APP_PAGES = {
    "/apply": ("apply.html", ("applicant",)),
    "/applicant-dashboard": ("applicant-dashboard.html", ("applicant",)),
    "/notifications": ("notifications.html", ("applicant",)),
    "/dashboard": ("dashboard.html", STAFF),
    "/pipeline": ("pipeline.html", STAFF),
    "/audit-trail": ("audit-trail.html", STAFF),
    "/manage-scholarships": ("manage-scholarships.html", ("coordinator",)),
}


def home_for(user):
    return "/applicant-dashboard" if user["role"] == "applicant" else "/dashboard"


def _public_page(template):
    return lambda: render_template(template)


def _app_page(template, allowed):
    def view():
        user = session.get("user")
        if not user:
            return redirect(url_for("pages.login", next=request.full_path.rstrip("?")))
        if user["role"] not in allowed:
            return redirect(home_for(user))
        return render_template(template)
    return view


for _url, _template in PUBLIC_PAGES.items():
    bp.add_url_rule(_url, _template.removesuffix(".html"), _public_page(_template))

for _url, (_template, _roles) in APP_PAGES.items():
    bp.add_url_rule(_url, _template.removesuffix(".html"), _app_page(_template, _roles))


@bp.get("/scholarships/<int:scholarship_id>")
def scholarship_detail(scholarship_id):
    return render_template("scholarship-detail.html", scholarship_id=scholarship_id)
