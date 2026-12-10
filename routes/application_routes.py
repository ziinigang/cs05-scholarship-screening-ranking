
"""Applications, rankings, evaluations, PSGC and in-system notifications (Zheena)."""
import sqlite3

from flask import Blueprint, jsonify, request, session

from auth import roles
from db import open_db
from models.applicant import Applicant
from models.criteria import weighted_breakdown
from pipeline.exceptions import PSGCServiceError, PipelineError
from pipeline.validate import check_row
from routes.util import error
from services.psgc import get_provinces

bp = Blueprint("applications", __name__)
STAFF = ("committee", "coordinator")
DECISIONS = {"approve", "reject", "hold"}


def _score_breakdown(row):
    if row["essay_score"] is None:
        return {}

    applicant = Applicant(
        row["student_no"],
        row["name"],
        row["gwa"],
        row["income"],
        row["province"],
        row["municipality"],
        row["essay_score"],
    )

    return weighted_breakdown(applicant)


def _clean_fields(body):
    if not isinstance(body, dict):
        return None, error("Request body must be JSON", 400)

    try:
        row = check_row(body)
    except PipelineError as exc:
        return None, error(str(exc), 400)

    province = row["province"].strip().title()

    try:
        known = {p.lower() for p in get_provinces()}
        if province.lower() not in known:
            return None, error(f"Unknown province: {province}", 400)
    except PSGCServiceError:
        pass

    fields = (
        row["student_no"].strip(),
        " ".join(row["name"].split()).title(),
        row["gwa"],
        row["income"],
        province,
        row["municipality"].strip().title(),
        row["essay_score"]
    )

    return fields, None


def _decision_query():
    return """
        (
            SELECT e.decision
            FROM evaluations e
            WHERE e.application_id = applications.id
            ORDER BY e.id DESC
            LIMIT 1
        ) AS decision
    """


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
    status = request.args.get("status")
    conn = open_db()
    query = "SELECT applications.*, " + _decision_query() + " FROM applications"

    if status:
        rows = conn.execute(
            query + " WHERE applications.status = ? ORDER BY applications.id",
            (status,)
        )
    else:
        rows = conn.execute(query + " ORDER BY applications.id")

    data = [dict(r) for r in rows]
    conn.close()
    return jsonify({"applications": data})


@bp.get("/api/applications/<int:app_id>")
@roles(*STAFF)
def get_application(app_id):
    conn = open_db()
    row = conn.execute(
        "SELECT applications.*, " + _decision_query()
        + " FROM applications WHERE applications.id = ?",
        (app_id,)
    ).fetchone()
    conn.close()

    if row is None:
        return error("Application not found", 404)

    return jsonify(dict(row))


@bp.get("/api/my-application")
@roles("applicant")
def my_application():
    conn = open_db()
    row = conn.execute(
        "SELECT applications.*, " + _decision_query()
        + " FROM applications WHERE applications.user_id = ?",
        (session["user"]["id"],)
    ).fetchone()
    conn.close()

    if row is None:
        return error("You have not applied yet", 404)

    data = dict(row)
    data["score_breakdown"] = (
        _score_breakdown(row) if row["status"] == "eligible" else None
    )

    return jsonify(data)


@bp.post("/api/applications")
@roles("applicant")
def create_application():
    fields, problem = _clean_fields(request.get_json(silent=True))
    if problem:
        return problem

    conn = open_db()

    if conn.execute(
        "SELECT 1 FROM applications WHERE user_id = ?",
        (session["user"]["id"],)
    ).fetchone():
        conn.close()
        return error("You already submitted an application", 409)

    try:
        cur = conn.execute(
            "INSERT INTO applications (student_no, name, gwa, income, province, municipality,"
            " essay_score, status, user_id) VALUES (?,?,?,?,?,?,?, 'pending', ?)",
            fields + (session["user"]["id"],)
        )
        conn.commit()

    except sqlite3.IntegrityError:
        conn.close()
        return error("An application with this student number already exists", 409)

    new_id = cur.lastrowid
    conn.close()

    return jsonify({"id": new_id, "status": "pending"}), 201


def _owned_or_staff(conn, app_id):
    row = conn.execute(
        "SELECT * FROM applications WHERE id = ?", (app_id,)
    ).fetchone()

    if row is None:
        return None, error("Application not found", 404)

    user = session["user"]

    if user["role"] == "applicant" and row["user_id"] != user["id"]:
        return None, error("You can only change your own application", 403)

    return row, None


@bp.put("/api/applications/<int:app_id>")
@roles("applicant")
def update_application(app_id):
    conn = open_db()
    row, problem = _owned_or_staff(conn, app_id)

    if problem:
        conn.close()
        return problem

    if row["status"] != "pending":
        conn.close()
        return error("Only pending applications can be edited", 409)

    fields, problem = _clean_fields(request.get_json(silent=True))

    if problem:
        conn.close()
        return problem

    try:
        conn.execute(
            "UPDATE applications SET student_no=?, name=?, gwa=?, income=?, province=?,"
            " municipality=?, essay_score=? WHERE id = ?",
            fields + (app_id,)
        )
        conn.commit()

    except sqlite3.IntegrityError:
        conn.close()
        return error("An application with this student number already exists", 409)

    conn.close()

    return jsonify({"id": app_id, "status": "pending"})


@bp.delete("/api/applications/<int:app_id>")
@roles("applicant", "coordinator")
def delete_application(app_id):
    conn = open_db()
    row, problem = _owned_or_staff(conn, app_id)

    if problem:
        conn.close()
        return problem

    conn.execute(
        "DELETE FROM evaluations WHERE application_id = ?", (app_id,)
    )
    conn.execute(
        "DELETE FROM notifications WHERE application_id = ?", (app_id,)
    )
    conn.execute(
        "DELETE FROM applications WHERE id = ?", (app_id,)
    )
    conn.execute(
        "INSERT INTO audit_log (user_id, action, detail) VALUES (?,?,?)",
        (session["user"]["id"], "delete_application", f"application {app_id}")
    )

    conn.commit()
    conn.close()

    return "", 204


@bp.get("/api/rankings")
@roles(*STAFF)
def rankings():
    conn = open_db()
    rows = conn.execute(
        "SELECT applications.id, applications.rank, applications.student_no, "
        "applications.name, applications.gwa, applications.income, "
        "applications.province, applications.municipality, "
        "applications.essay_score, applications.score, "
        + _decision_query()
        + " FROM applications "
        "WHERE applications.status = 'eligible' "
        "ORDER BY applications.rank"
    ).fetchall()

    conn.close()

    data = []

    for row in rows:
        item = dict(row)
        item["score_breakdown"] = _score_breakdown(row)
        data.append(item)

    return jsonify({"rankings": data})


@bp.get("/api/evaluations")
@roles(*STAFF)
def list_evaluations():
    conn = open_db()
    rows = conn.execute(
        "SELECT * FROM evaluations ORDER BY id DESC LIMIT 100"
    ).fetchall()

    conn.close()

    return jsonify({"evaluations": [dict(r) for r in rows]})


@bp.get("/api/audit-log")
@roles(*STAFF)
def list_audit_log():
    conn = open_db()

    rows = conn.execute(
        """
        SELECT
            audit_log.id,
            users.name AS performed_by,
            audit_log.action,
            audit_log.detail,
            audit_log.created_at
        FROM audit_log
        LEFT JOIN users ON audit_log.user_id = users.id
        ORDER BY audit_log.id DESC
        LIMIT 200
        """
    ).fetchall()

    conn.close()

    return jsonify({
        "audit_logs": [dict(row) for row in rows]
    })


@bp.post("/api/evaluations")
@roles("committee")
def create_evaluation():
    body = request.get_json(silent=True)

    if not isinstance(body, dict):
        return error("Request body must be JSON", 400)

    decision = str(body.get("decision", "")).lower()

    if decision not in DECISIONS:
        return error("Decision must be approve, reject or hold", 400)

    try:
        app_id = int(body.get("application_id"))
    except (TypeError, ValueError):
        return error("application_id must be a number", 400)

    remarks = str(body.get("remarks", "")).strip()[:300]

    conn = open_db()

    application = conn.execute(
        "SELECT id, status FROM applications WHERE id = ?",
        (app_id,)
    ).fetchone()

    if application is None:
        conn.close()
        return error("Application not found", 404)

    status = application["status"]

    if status == "pending" and decision != "hold":
        conn.close()
        return error(
            "Pending applications cannot be approved or rejected before screening.",
            409
        )

    if status == "ineligible" and decision == "approve":
        conn.close()
        return error(
            "Ineligible applications cannot be approved.",
            409
        )

    user_id = session["user"]["id"]

    try:
        cur = conn.execute(
            "INSERT INTO evaluations (application_id, committee_id, decision, remarks)"
            " VALUES (?,?,?,?)",
            (app_id, user_id, decision, remarks)
        )

        conn.execute(
            "INSERT INTO audit_log (user_id, action, detail) VALUES (?,?,?)",
            (user_id, "evaluation", f"application {app_id}: {decision}")
        )

        conn.commit()

    except sqlite3.Error:
        conn.rollback()
        conn.close()
        return error("Could not save the committee decision", 500)

    evaluation_id = cur.lastrowid
    conn.close()

    return jsonify({
        "id": evaluation_id,
        "application_id": app_id,
        "decision": decision
    }), 201


@bp.post("/api/applications/<int:app_id>/notify")
@roles("coordinator")
def notify(app_id):
    conn = open_db()

    row = conn.execute(
        """
        SELECT
            applications.id,
            applications.user_id,
            applications.name,
            users.role AS account_role,
            (
                SELECT e.decision
                FROM evaluations e
                WHERE e.application_id = applications.id
                ORDER BY e.id DESC
                LIMIT 1
            ) AS decision
        FROM applications
        LEFT JOIN users ON users.id = applications.user_id
        WHERE applications.id = ?
        """,
        (app_id,)
    ).fetchone()

    if row is None:
        conn.close()
        return error("Application not found", 404)

    if row["user_id"] is None or row["account_role"] != "applicant":
        conn.close()
        return error(
            "This applicant has no registered account and cannot receive an in-system notification.",
            409
        )

    if row["decision"] is None:
        conn.close()
        return error(
            "Save a committee decision before creating a notification.",
            409
        )

    user_id = row["user_id"]
    decision = row["decision"]

    existing = conn.execute(
        """
        SELECT id
        FROM notifications
        WHERE application_id = ?
          AND user_id = ?
          AND decision = ?
        LIMIT 1
        """,
        (app_id, user_id, decision)
    ).fetchone()

    if existing:
        conn.close()
        return jsonify({
            "message": "The applicant has already been notified of this decision.",
            "already_notified": True
        })

    decision_labels = {
        "approve": "Approved",
        "reject": "Rejected",
        "hold": "On Hold"
    }

    label = decision_labels[decision]
    title = "Scholarship Application Update"
    message = (
        f"Hello {row['name']}, the committee has updated your "
        f"scholarship application decision: {label}."
    )

    try:
        conn.execute(
            """
            INSERT INTO notifications
                (user_id, application_id, decision, title, message)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, app_id, decision, title, message)
        )

        conn.execute(
            """
            INSERT INTO audit_log (user_id, action, detail)
            VALUES (?, ?, ?)
            """,
            (
                session["user"]["id"],
                "notification_created",
                f"Application {app_id}: notified applicant of {decision}"
            )
        )

        conn.commit()

    except sqlite3.Error:
        conn.rollback()
        conn.close()
        return error("Could not create the notification", 500)

    conn.close()

    return jsonify({
        "message": "In-system notification created successfully.",
        "already_notified": False
    }), 201


@bp.get("/api/my-notifications")
@roles("applicant")
def my_notifications():
    conn = open_db()

    rows = conn.execute(
        """
        SELECT id, application_id, title, message, is_read, created_at
        FROM notifications
        WHERE user_id = ?
        ORDER BY id DESC
        """,
        (session["user"]["id"],)
    ).fetchall()

    conn.close()

    return jsonify({
        "notifications": [dict(row) for row in rows]
    })


@bp.post("/api/my-notifications/<int:notification_id>/read")
@roles("applicant")
def mark_notification_read(notification_id):
    conn = open_db()

    cur = conn.execute(
        """
        UPDATE notifications
        SET is_read = 1
        WHERE id = ? AND user_id = ?
        """,
        (notification_id, session["user"]["id"])
    )

    conn.commit()
    conn.close()

    if cur.rowcount == 0:
        return error("Notification not found", 404)

    return jsonify({"message": "Notification marked as read."})
