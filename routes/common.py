
"""Queries and helpers shared by the API blueprints."""
from flask import current_app, session

import config
from models.applicant import Applicant
from models.criteria import build_criteria, weighted_breakdown
from models.scholarship import Scholarship
from models.status import tracking_status
from routes.util import error
from services.documents import remove_file

STAFF = ("committee", "coordinator")

# Latest committee decision of each application (see the latest_decisions view in db.py).
DECISION_SQL = (
    "(SELECT d.decision FROM latest_decisions d"
    " WHERE d.application_id = applications.id) AS decision"
)

APPLICATION_SELECT = (
    "SELECT applications.*, " + DECISION_SQL + ","
    " scholarships.title AS scholarship_title,"
    " scholarships.funding_type AS funding_type,"
    " scholarships.slots AS scholarship_slots,"
    " (SELECT GROUP_CONCAT(doc_type) FROM documents"
    "  WHERE documents.application_id = applications.id) AS document_types"
    " FROM applications"
    " LEFT JOIN scholarships ON scholarships.id = applications.scholarship_id"
)

SCHOLARSHIP_SELECT = """
SELECT s.*,
    (SELECT COUNT(*) FROM applications a
     JOIN latest_decisions d ON d.application_id = a.id
     WHERE a.scholarship_id = s.id AND d.decision = 'approve') AS approved,
    (SELECT COUNT(*) FROM applications a WHERE a.scholarship_id = s.id) AS applicants
FROM scholarships s
"""


def public_award_conflict(conn, applicant, *, reclassifying=None):
    """Check current awards inside the caller's write transaction, including paper records."""
    number = applicant["student_no"].strip().casefold()
    for other in conn.execute(
        "SELECT a.user_id, a.student_no, a.scholarship_id, s.funding_type"
        " FROM applications a JOIN latest_decisions d ON d.application_id = a.id"
        " JOIN scholarships s ON s.id = a.scholarship_id"
        " WHERE d.decision='approve' AND a.id != ?"
        " AND (s.funding_type IS NULL OR s.funding_type='public' OR s.id=?)",
        (applicant["id"], reclassifying),
    ):
        same_account = applicant["user_id"] is not None and other["user_id"] == applicant["user_id"]
        if same_account or (number and other["student_no"].strip().casefold() == number):
            if not other["funding_type"] and other["scholarship_id"] != reclassifying:
                return "Ask the coordinator to classify this student's existing award first."
            return "This student already has an approved public scholarship in this system."
    return None


def upload_folder():
    return current_app.config["UPLOAD_DIR"]


def scholarship_dict(row):
    program = Scholarship.from_row(row)
    return program.to_dict(row["approved"], row["applicants"])


def load_scholarship(conn, scholarship_id):
    """(Scholarship, row with counts) or (None, None) when it does not exist."""
    row = conn.execute(
        SCHOLARSHIP_SELECT + " WHERE s.id = ?",
        (scholarship_id,),
    ).fetchone()

    if row is None:
        return None, None

    return Scholarship.from_row(row), row


def score_breakdown(row, program=None):
    """Weighted points per criterion for an eligible application."""
    if row["status"] != "eligible":
        return None

    applicant = Applicant(
        row["student_no"],
        row["name"],
        row["gwa"],
        row["income"],
        row["province"],
        row["municipality"],
        row["essay_score"],
    )

    if program is None:
        return weighted_breakdown(applicant)

    criteria = build_criteria(
        program.target_provinces,
        program.income_ceiling,
    )

    return weighted_breakdown(applicant, criteria)


def decorate(row):
    """Application row -> JSON-ready dict with tracking status and document checklist."""
    data = dict(row)

    uploaded = set(
        filter(
            None,
            (data.pop("document_types", None) or "").split(","),
        )
    )

    data["documents_uploaded"] = sorted(uploaded)

    online = data.get("user_id") is not None

    data["documents_missing"] = (
        sorted(config.REQUIRED_DOCUMENTS - uploaded)
        if online else []
    )

    data["decision_label"] = config.DECISION_LABELS.get(
        data.get("decision")
    )

    data["tracking_status"] = tracking_status(
        data["status"],
        data.get("decision"),
    )

    slots = data.pop("scholarship_slots", None)

    if data.get("rank") and slots:
        data["slot_zone"] = (
            "Within slots"
            if data["rank"] <= slots
            else "Waitlist zone"
        )
    else:
        data["slot_zone"] = None

    return data


def owned_or_staff(conn, app_id):
    row = conn.execute(
        "SELECT * FROM applications WHERE id = ?",
        (app_id,),
    ).fetchone()

    if row is None:
        return None, error("Application not found", 404)

    user = session["user"]

    if user["role"] == "applicant" and row["user_id"] != user["id"]:
        return None, error(
            "You can only change your own application",
            403,
        )

    return row, None


def delete_application_files(conn, app_id):
    for doc in conn.execute(
        "SELECT stored_name FROM documents WHERE application_id = ?",
        (app_id,),
    ).fetchall():
        remove_file(upload_folder(), doc["stored_name"])


def audit(conn, action, detail):
    conn.execute(
        "INSERT INTO audit_log (user_id, action, detail) VALUES (?,?,?)",
        (session["user"]["id"], action, detail),
    )
