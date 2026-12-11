"""Pipeline endpoints (Joseph)."""
import os
import tempfile

from flask import Blueprint, current_app, jsonify, request

from auth import roles
from db import open_db
from pipeline.exceptions import AcquireError
from pipeline.run import run_pipeline
from routes.util import error

bp = Blueprint("pipeline", __name__)


@bp.get("/api/pipeline/runs")
@roles("committee", "coordinator")
def last_run():
    conn = open_db()
    last = conn.execute("SELECT run_id, started_at FROM pipeline_runs"
                        " ORDER BY id DESC LIMIT 1").fetchone()
    stages = []
    if last:
        stages = [dict(r) for r in conn.execute(
            "SELECT stage, status, records_in, records_out, rejected, seconds"
            " FROM pipeline_runs WHERE run_id = ? ORDER BY id", (last["run_id"],))]
    conn.close()
    return jsonify({"run_id": last["run_id"] if last else None,
                    "started_at": last["started_at"] if last else None, "stages": stages})


@bp.post("/api/pipeline/run")
@roles("coordinator")
def run_now():
    """Re-score and re-rank every application. An optional CSV upload (field 'file') is added;
    rows without a scholarship_id column go to the scholarship chosen in field 'scholarship_id'."""
    csv_path = ""            # "" = database only
    tmp_dir = None
    upload = request.files.get("file")
    if upload and upload.filename:
        if not upload.filename.lower().endswith(".csv"):
            return error("Only .csv files are accepted", 400)
        tmp_dir = tempfile.TemporaryDirectory()
        csv_path = os.path.join(tmp_dir.name, "upload.csv")
        upload.save(csv_path)
    raw_scholarship = (request.form.get("scholarship_id") or "").strip()
    default_scholarship = int(raw_scholarship) if raw_scholarship.isdigit() else None
    try:
        result = run_pipeline(csv_path, current_app.config["DB_PATH"], default_scholarship)
    except AcquireError as exc:
        return error(str(exc), 400)
    finally:
        if tmp_dir:
            tmp_dir.cleanup()
    rejected = [{"stage": r["stage"], "student_no": r["row"].get("student_no"),
                 "reason": r["reason"]} for r in result["rejected"]]
    return jsonify({"run_id": result["run_id"], "started_at": result["started_at"],
                    "stages": result["stages"],
                    "rejected": rejected[:50]})
