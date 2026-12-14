"""Committee decisions with slot monitoring, audit log, and in-system notifications."""
import sqlite3

from flask import Blueprint, jsonify, request, session

import config
from auth import roles
from db import open_db
from models.status import tracking_status
from pipeline.exceptions import EmailServiceError
from routes.common import STAFF, audit, load_scholarship, public_award_conflict
from routes.util import error
from services.email import send_result_email

bp = Blueprint("evaluations", __name__)


@bp.get("/api/evaluations")
@roles(*STAFF)
def list_evaluations():
    conn = open_db()
    rows = conn.execute("SELECT * FROM evaluations ORDER BY id DESC LIMIT 100").fetchall()
    conn.close()
    return jsonify({"evaluations": [dict(r) for r in rows]})


@bp.get("/api/audit-log")
@roles(*STAFF)
def list_audit_log():
    conn = open_db()
    rows = conn.execute(
        """
        SELECT audit_log.id, users.name AS performed_by, users.role AS role,
               audit_log.action, audit_log.detail, audit_log.created_at
        FROM audit_log
        LEFT JOIN users ON audit_log.user_id = users.id
        ORDER BY audit_log.id DESC
        LIMIT 200
        """
    ).fetchall()
    conn.close()
    return jsonify({"audit_logs": [dict(row) for row in rows]})


def _decision_problem(status, decision):
    """Rules for which decision fits which screening status (None = allowed)."""
    if status == "pending" and decision != "hold":
        return "Pending applications cannot be approved or rejected before screening."
    if status == "ineligible" and decision == "approve":
        return "Ineligible applications cannot be approved."
    if status == "ineligible" and decision == "waitlist":
        return "Ineligible applications cannot be waitlisted."
    return None


@bp.post("/api/evaluations")
@roles("committee")
def create_evaluation():
    body = request.get_json(silent=True)

    if not isinstance(body, dict):
        return error("Request body must be JSON", 400)

    decision = str(body.get("decision", "")).lower()

    if decision not in config.DECISIONS:
        return error("Decision must be approve, reject, hold or waitlist", 400)

    try:
        app_id = int(body.get("application_id"))
    except (TypeError, ValueError):
        return error("application_id must be a number", 400)

    remarks = str(body.get("remarks", "")).strip()[:300]

    conn = open_db()
    # Serialize both capacity and student checks with the decision and audit writes.
    conn.execute("BEGIN IMMEDIATE")
    application = conn.execute(
        "SELECT a.id, a.status, a.scholarship_id, a.user_id, a.student_no,"
        " (SELECT decision FROM latest_decisions WHERE application_id = a.id) AS decision"
        " FROM applications a WHERE a.id = ?", (app_id,)).fetchone()

    if application is None:
        conn.close()
        return error("Application not found", 404)

    problem = _decision_problem(application["status"], decision)
    if problem:
        conn.close()
        return error(problem, 409)

    if decision == "approve" and application["decision"] != "approve":
        program, counts = load_scholarship(conn, application["scholarship_id"])
        if program is None or not program.funding_type:
            conn.close()
            return error("Ask the coordinator to confirm the program's funding type first.", 409)
        if program.funding_type == "public":
            problem = public_award_conflict(conn, application)
            if problem:
                conn.close()
                return error(problem, 409)
        if counts["approved"] >= program.slots:
            conn.close()
            return error(f"All {program.slots} slots of {program.title} are filled. "
                         "Waitlist this applicant instead.", 409)

    user_id = session["user"]["id"]

    try:
        cur = conn.execute(
            "INSERT INTO evaluations (application_id, committee_id, decision, remarks)"
            " VALUES (?,?,?,?)",
            (app_id, user_id, decision, remarks))
        audit(conn, "evaluation", f"application {app_id}: {decision}")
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
        "decision": decision,
        "tracking_status": tracking_status(application["status"], decision),
    }), 201


@bp.post("/api/applications/<int:app_id>/notify")
@roles("coordinator")
def notify(app_id):
    conn = open_db()
    # Reserve this decision's notice before attempting any external delivery.
    conn.execute("BEGIN IMMEDIATE")

    row = conn.execute(
        """
        SELECT applications.id, applications.user_id, applications.name,
               applications.status, users.email_verified_at,
               users.role AS account_role, users.email AS email,
               scholarships.title AS scholarship_title,
               e.id AS evaluation_id, e.decision
        FROM applications
        LEFT JOIN evaluations e ON e.id = (SELECT MAX(id) FROM evaluations
                                            WHERE application_id = applications.id)
        LEFT JOIN users ON users.id = applications.user_id
        LEFT JOIN scholarships ON scholarships.id = applications.scholarship_id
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
        return error("Save a committee decision before creating a notification.", 409)

    user_id = row["user_id"]
    decision = row["decision"]

    # Re-saving the same decision is not a new result. A change away and back is.
    # Older notices have no evaluation ID, so conservatively suppress an identical copy.
    existing = conn.execute(
        "SELECT email_status FROM notifications"
        " WHERE application_id=? AND user_id=? AND decision=? AND (evaluation_id IS NULL"
        " OR evaluation_id > COALESCE((SELECT MAX(id) FROM evaluations"
        " WHERE application_id=? AND decision!=?), 0)) ORDER BY id DESC LIMIT 1",
        (app_id, user_id, decision, app_id, decision)).fetchone()

    if existing:
        conn.close()
        return jsonify({
            "message": "An in-system notice already exists for this decision.",
            "email": {"mode": existing["email_status"]},
            "already_notified": True
        })

    label = config.DECISION_LABELS[decision]
    program = row["scholarship_title"] or "your scholarship"
    title = f"{program}: {label}"
    message = (
        f"Hello {row['name']}, the committee has updated your application for "
        f"{program}. Decision: {label}."
    )

    try:
        mode = "pending" if row["email_verified_at"] else "unverified"
        notice = conn.execute(
            "INSERT INTO notifications (user_id, application_id, decision, title, message,"
            " evaluation_id, email_status) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, app_id, decision, title, message, row["evaluation_id"], mode))
        notice_id = notice.lastrowid
        audit(conn, "notification_created",
              f"Application {app_id}: notified applicant of {decision}")
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        conn.close()
        return error("Could not create the notification", 500)

    conn.close()

    if mode == "pending":
        try:
            email = send_result_email(row["email"], program, decision,
                                      tracking_status(row["status"], decision))
        except EmailServiceError:
            email = {"mode": "failed"}
        mode = email["mode"]
        conn = open_db()
        try:
            with conn:
                conn.execute("UPDATE notifications SET email_status=?, email_provider_id=?"
                             " WHERE id=?", (mode, email.get("provider_id"), notice_id))
        except sqlite3.Error:
            # Keep the committed reservation if recording the outcome fails.
            mode = "unknown"
        finally:
            conn.close()

    return jsonify({
        "message": "In-system notification created successfully.",
        "already_notified": False,
        "email": {"mode": mode},
    }), 201


@bp.get("/api/my-notifications")
@roles("applicant")
def my_notifications():
    conn = open_db()
    rows = conn.execute(
        "SELECT id, application_id, title, message, is_read, created_at FROM notifications"
        " WHERE user_id = ? ORDER BY id DESC", (session["user"]["id"],)).fetchall()
    conn.close()
    return jsonify({"notifications": [dict(row) for row in rows]})


@bp.post("/api/my-notifications/<int:notification_id>/read")
@roles("applicant")
def mark_notification_read(notification_id):
    conn = open_db()
    cur = conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
                       (notification_id, session["user"]["id"]))
    conn.commit()
    conn.close()

    if cur.rowcount == 0:
        return error("Notification not found", 404)

    return jsonify({"message": "Notification marked as read."})
