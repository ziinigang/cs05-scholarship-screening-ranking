"""Scholarship programs: public listing, coordinator (administrator) management, public stats."""
from flask import Blueprint, jsonify, request

from auth import roles
from db import open_db
from models.scholarship import AVAILABLE, CLOSED, FULL, validate_payload
from services.psgc import LocationError, get_directory
from pipeline.exceptions import ScholarshipError
from routes.common import (SCHOLARSHIP_SELECT, audit, load_scholarship, public_award_conflict,
                           scholarship_dict)
from routes.util import error

bp = Blueprint("scholarships", __name__)

COLUMNS = ("title", "sponsor", "description", "slots", "max_gwa", "income_ceiling",
           "target_province", "deadline", "status", "coverage", "coverage_province",
           "coverage_municipality", "funding_type", "coverage_code")


@bp.get("/api/scholarships")
def list_scholarships():
    """Browse coverage independently of the scoring target and eligibility rules."""
    wanted = (request.args.get("status") or "").strip().lower()
    text = (request.args.get("q") or "").strip().lower()
    coverage = request.args.get("coverage", "")
    funding = request.args.get("funding_type", "")
    if funding not in ("", "public", "private"):
        return error("Funding type must be public or private", 400)
    if wanted and wanted not in (AVAILABLE.lower(), FULL.lower(), CLOSED.lower()):
        return error("Unknown availability filter", 400)
    if coverage not in ("", "nationwide"):
        return error("Invalid coverage filter", 400)
    directory = get_directory()
    try:
        location = directory.selection(request.args)
    except LocationError as exc:
        return error(str(exc), 400)
    if coverage and location:
        return error("Choose a location or nationwide only.", 400)
    conn = open_db()
    rows = conn.execute(SCHOLARSHIP_SELECT + " ORDER BY s.id").fetchall()
    conn.close()

    items = [scholarship_dict(r) for r in rows]
    if funding:
        items = [s for s in items if s["funding_type"] == funding]
    if coverage:
        items = [s for s in items if s["coverage"] == "nationwide"]
    if location:
        items = [s for s in items if s["coverage"] == "nationwide"
                 or _covers(directory.codes.get(s["coverage_code"]), location)]
    if wanted:
        items = [s for s in items if s["status"].lower() == wanted]
    if text:
        items = [s for s in items
                 if text in s["title"].lower() or text in s["sponsor"].lower()]
    return jsonify({"scholarships": items})


def _covers(program, requested):
    if not program:
        return False
    if requested["kind"] == "region":
        return program["region_code"] == requested["code"]
    if requested["kind"] == "province":
        return requested["code"] in (program["code"], program.get("province_code"))
    return program["code"] in (requested["code"], requested["province_code"])


@bp.get("/api/scholarships/<int:scholarship_id>")
def get_scholarship(scholarship_id):
    conn = open_db()
    program, row = load_scholarship(conn, scholarship_id)
    conn.close()
    if program is None:
        return error("Scholarship not found", 404)
    return jsonify(scholarship_dict(row))


@bp.post("/api/scholarships")
@roles("coordinator")
def create_scholarship():
    try:
        values = validate_payload(request.get_json(silent=True))
    except ScholarshipError as exc:
        return error(str(exc), 400)

    conn = open_db()
    cur = conn.execute(
        f"INSERT INTO scholarships ({', '.join(COLUMNS)}) VALUES ({', '.join('?' * len(COLUMNS))})",
        tuple(values[c] for c in COLUMNS))
    audit(conn, "scholarship_created", f"scholarship {cur.lastrowid}: {values['title']}")
    conn.commit()
    _, row = load_scholarship(conn, cur.lastrowid)
    conn.close()
    return jsonify(scholarship_dict(row)), 201


@bp.put("/api/scholarships/<int:scholarship_id>")
@roles("coordinator")
def update_scholarship(scholarship_id):
    conn = open_db()
    conn.execute("BEGIN IMMEDIATE")
    program, row = load_scholarship(conn, scholarship_id)
    if program is None:
        conn.close()
        return error("Scholarship not found", 404)
    try:
        values = validate_payload(request.get_json(silent=True), existing=program)
    except ScholarshipError as exc:
        conn.close()
        return error(str(exc), 400)
    if values["slots"] < row["approved"]:
        conn.close()
        return error(f"Slots cannot be lower than the {row['approved']} applicants "
                     "already approved", 409)

    if values["funding_type"] == "public" and program.funding_type != "public":
        for applicant in conn.execute(
                "SELECT a.* FROM applications a JOIN latest_decisions d ON d.application_id=a.id"
                " WHERE a.scholarship_id=? AND d.decision='approve'", (scholarship_id,)):
            problem = public_award_conflict(conn, applicant, reclassifying=scholarship_id)
            if problem:
                conn.close()
                return error("Cannot reclassify. " + problem, 409)

    conn.execute(
        f"UPDATE scholarships SET {', '.join(c + ' = ?' for c in COLUMNS)} WHERE id = ?",
        tuple(values[c] for c in COLUMNS) + (scholarship_id,))
    audit(conn, "scholarship_updated", f"scholarship {scholarship_id}: {values['title']}")
    conn.commit()
    _, row = load_scholarship(conn, scholarship_id)
    conn.close()
    return jsonify(scholarship_dict(row))


@bp.delete("/api/scholarships/<int:scholarship_id>")
@roles("coordinator")
def delete_scholarship(scholarship_id):
    conn = open_db()
    program, row = load_scholarship(conn, scholarship_id)
    if program is None:
        conn.close()
        return error("Scholarship not found", 404)
    if row["applicants"]:
        conn.close()
        return error("This scholarship already has applications. Close it instead of "
                     "deleting it.", 409)
    conn.execute("DELETE FROM scholarships WHERE id = ?", (scholarship_id,))
    audit(conn, "scholarship_deleted", f"scholarship {scholarship_id}: {program.title}")
    conn.commit()
    conn.close()
    return "", 204


@bp.get("/api/stats")
def stats():
    """Public totals for the landing page."""
    conn = open_db()
    rows = conn.execute(SCHOLARSHIP_SELECT).fetchall()
    sponsors = sorted({r["sponsor"] for r in rows})
    applications = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
    conn.close()

    items = [scholarship_dict(r) for r in rows]
    return jsonify({
        "scholarships": len(items),
        "available": sum(1 for s in items if s["status"] == "Available"),
        "total_slots": sum(s["slots"] for s in items),
        "approved": sum(s["approved"] for s in items),
        "applications": applications,
        "sponsors": sponsors,
    })
