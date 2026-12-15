"""Applications, rankings, CSV export and PSGC provinces (Zheena)."""
import csv
import io
import sqlite3

from flask import Blueprint, Response, jsonify, request, session

from auth import roles
from db import open_db
from models.scholarship import AVAILABLE
from pipeline.exceptions import PSGCServiceError, PipelineError
from pipeline.validate import check_row
from routes.common import (APPLICATION_SELECT, STAFF, audit, decorate,
                           delete_application_files, load_scholarship, owned_or_staff,
                           score_breakdown)
from routes.util import error
from services import psgc
from services.psgc import get_provinces

bp = Blueprint("applications", __name__)


def _clean_fields(body, existing=None):
    """Validate an applicant's form. Returns (fields tuple, scholarship_id, None) or an error."""
    if not isinstance(body, dict):
        return None, None, error("Request body must be JSON", 400)

    try:
        if (existing and not existing["locality_code"] and body.get("keep_location") is True
                and not any(body.get(k) for k in ("region_code", "province_code", "locality_code",
                                                  "province", "municipality"))):
            body = dict(body, province=existing["province"], municipality=existing["municipality"])
        else:
            directory = psgc.get_directory()
            town = directory.selection(body)
            if not town or town["kind"] not in ("city", "municipality"):
                raise psgc.LocationError("Choose your city or municipality.")
            province, name = directory.labels(town)
            body = dict(body, province=province, municipality=name, locality_code=town["code"])
        row = check_row(body)
    except (PipelineError, psgc.LocationError) as exc:
        return None, None, error(str(exc), 400)

    fields = (
        row["student_no"].strip(),
        " ".join(row["name"].split()).title(),
        row["gwa"],
        row["income"],
        row["province"],
        row["municipality"],
        row.get("locality_code") or None,
        row["essay_score"],
    )
    return fields, row["scholarship_id"], None


def _with_breakdown(conn, row):
    data = decorate(row)
    program, _ = load_scholarship(conn, row["scholarship_id"])
    data["score_breakdown"] = score_breakdown(row, program)
    return data


@bp.get("/api/psgc/directory")
def geographic_directory():
    """The same public hierarchy backs browsing, management and application forms."""
    try:
        directory = psgc.get_directory()
    except PSGCServiceError as exc:
        return error(str(exc), 503)
    response = jsonify(release=psgc.RELEASE, as_of=psgc.AS_OF, published=psgc.PUBLISHED,
                       source=psgc.SOURCE, counts=psgc.COUNTS, places=directory.places)
    response.cache_control.public = True
    response.cache_control.max_age = 86400
    response.add_etag()
    return response.make_conditional(request)


@bp.get("/api/psgc/provinces")
@roles()
def provinces():
    try:
        return jsonify({"provinces": get_provinces()})
    except PSGCServiceError as exc:
        return error(str(exc), 503)


@bp.get("/api/applications")
@roles(*STAFF)
def list_applications():
    """All applications. Optional filters: ?status=eligible|ineligible|pending, ?scholarship_id=."""
    where, params = [], []
    if request.args.get("status"):
        where.append("applications.status = ?")
        params.append(request.args["status"])
    if request.args.get("scholarship_id", "").isdigit():
        where.append("applications.scholarship_id = ?")
        params.append(int(request.args["scholarship_id"]))

    sql = APPLICATION_SELECT
    if where:
        sql += " WHERE " + " AND ".join(where)
    conn = open_db()
    rows = conn.execute(sql + " ORDER BY applications.id", params).fetchall()
    conn.close()
    return jsonify({"applications": [decorate(r) for r in rows]})


@bp.get("/api/applications/<int:app_id>")
@roles(*STAFF)
def get_application(app_id):
    conn = open_db()
    row = conn.execute(APPLICATION_SELECT + " WHERE applications.id = ?", (app_id,)).fetchone()
    if row is None:
        conn.close()
        return error("Application not found", 404)
    data = _with_breakdown(conn, row)
    conn.close()
    return jsonify(data)


@bp.get("/api/my-applications")
@roles("applicant")
def my_applications():
    """Every application of the signed-in applicant, newest first."""
    conn = open_db()
    rows = conn.execute(APPLICATION_SELECT + " WHERE applications.user_id = ?"
                        " ORDER BY applications.id DESC", (session["user"]["id"],)).fetchall()
    data = [_with_breakdown(conn, r) for r in rows]
    conn.close()
    return jsonify({"applications": data})


@bp.get("/api/my-application")
@roles("applicant")
def my_application():
    """The applicant's most recent application (kept for older pages and clients)."""
    conn = open_db()
    row = conn.execute(APPLICATION_SELECT + " WHERE applications.user_id = ?"
                       " ORDER BY applications.id DESC LIMIT 1",
                       (session["user"]["id"],)).fetchone()
    if row is None:
        conn.close()
        return error("You have not applied yet", 404)
    data = _with_breakdown(conn, row)
    conn.close()
    return jsonify(data)


@bp.post("/api/applications")
@roles("applicant")
def create_application():
    user_id = session["user"]["id"]
    conn = open_db()
    verified = conn.execute("SELECT 1 FROM users WHERE id=? AND role='applicant'"
                            " AND email_verified_at IS NOT NULL", (user_id,)).fetchone()
    conn.close()
    if not verified:
        return error("Verify your email before submitting a new application. "
                     "Request a link from My applications.", 403)
    fields, scholarship_id, problem = _clean_fields(request.get_json(silent=True))
    if problem:
        return problem
    if scholarship_id is None:
        return error("Choose a scholarship to apply for", 400)

    conn = open_db()
    program, row = load_scholarship(conn, scholarship_id)
    if program is None:
        conn.close()
        return error("Scholarship not found", 404)

    status = program.display_status(row["approved"])
    if status != AVAILABLE:
        conn.close()
        return error(f"{program.title} is {status.lower()} and is not accepting "
                     "applications", 409)

    if conn.execute("SELECT 1 FROM applications WHERE user_id = ? AND scholarship_id = ?",
                    (user_id, scholarship_id)).fetchone():
        conn.close()
        return error("You already applied for this scholarship", 409)

    try:
        cur = conn.execute(
            "INSERT INTO applications (student_no, name, gwa, income, province, municipality,"
            " locality_code, essay_score, status, user_id, scholarship_id)"
            " VALUES (?,?,?,?,?,?,?,?, 'pending', ?, ?)",
            fields + (user_id, scholarship_id))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return error("An application with this student number already exists for this "
                     "scholarship", 409)

    new_id = cur.lastrowid
    conn.close()
    return jsonify({"id": new_id, "status": "pending", "scholarship_id": scholarship_id,
                    "tracking_status": "Pending"}), 201


@bp.put("/api/applications/<int:app_id>")
@roles("applicant")
def update_application(app_id):
    conn = open_db()
    row, problem = owned_or_staff(conn, app_id)

    if problem:
        conn.close()
        return problem

    if row["status"] != "pending":
        conn.close()
        return error("Only pending applications can be edited", 409)

    fields, _, problem = _clean_fields(request.get_json(silent=True), existing=row)

    if problem:
        conn.close()
        return problem

    try:
        conn.execute(
            "UPDATE applications SET student_no=?, name=?, gwa=?, income=?, province=?,"
            " municipality=?, locality_code=?, essay_score=? WHERE id = ?",
            fields + (app_id,))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return error("An application with this student number already exists for this "
                     "scholarship", 409)

    conn.close()
    return jsonify({"id": app_id, "status": "pending"})


@bp.delete("/api/applications/<int:app_id>")
@roles("applicant", "coordinator")
def delete_application(app_id):
    conn = open_db()
    row, problem = owned_or_staff(conn, app_id)

    if problem:
        conn.close()
        return problem

    if session["user"]["role"] == "applicant" and row["status"] != "pending":
        conn.close()
        return error("Only pending applications can be withdrawn", 409)
    delete_application_files(conn, app_id)
    for table in ("documents", "notifications", "evaluations"):   # fixed names, not user input
        conn.execute(f"DELETE FROM {table} WHERE application_id = ?", (app_id,))
    conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
    audit(conn, "delete_application", f"application {app_id}")
    conn.commit()
    conn.close()
    return "", 204


def _ranking_rows(conn, scholarship_id=None):
    sql = APPLICATION_SELECT + " WHERE applications.status = 'eligible'"
    params = ()
    if scholarship_id is not None:
        sql += " AND applications.scholarship_id = ?"
        params = (scholarship_id,)
    return conn.execute(sql + " ORDER BY applications.scholarship_id, applications.rank",
                        params).fetchall()


def _scholarship_arg():
    raw = request.args.get("scholarship_id", "")
    return int(raw) if raw.isdigit() else None


@bp.get("/api/rankings")
@roles(*STAFF)
def rankings():
    """Ranked eligible applicants. With ?scholarship_id= the list is one program's ranking."""
    scholarship_id = _scholarship_arg()
    conn = open_db()
    program, row = (load_scholarship(conn, scholarship_id) if scholarship_id
                    else (None, None))
    if scholarship_id and program is None:
        conn.close()
        return error("Scholarship not found", 404)

    programs = {}
    data = []
    for item in _ranking_rows(conn, scholarship_id):
        sid = item["scholarship_id"]
        if sid not in programs:
            programs[sid] = load_scholarship(conn, sid)[0]
        entry = decorate(item)
        entry["score_breakdown"] = score_breakdown(item, programs[sid])
        data.append(entry)
    conn.close()

    payload = {"rankings": data}
    if program is not None:
        payload["scholarship"] = program.to_dict(row["approved"], row["applicants"])
    return jsonify(payload)


@bp.get("/api/rankings/export")
@roles(*STAFF)
def export_rankings():
    """Downloadable CSV report of the ranking (one program with ?scholarship_id=)."""
    conn = open_db()
    rows = [decorate(r) for r in _ranking_rows(conn, _scholarship_arg())]
    conn.close()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["scholarship", "rank", "student_no", "name", "gwa", "income",
                     "province", "score", "slot_zone", "decision"])
    for r in rows:
        writer.writerow([r["scholarship_title"], r["rank"], r["student_no"], r["name"],
                         r["gwa"], r["income"], r["province"], r["score"], r["slot_zone"],
                         r["decision_label"] or "No decision yet"])
    return Response(buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=rankings.csv"})
