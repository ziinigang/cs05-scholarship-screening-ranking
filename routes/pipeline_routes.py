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
    last = conn.execute("SELECT run_id FROM pipeline_runs ORDER BY id DESC LIMIT 1").fetchone()
    stages = []
    if last:
        stages = [dict(r) for r in conn.execute(
            "SELECT stage, status, records_in, records_out, rejected, seconds"
            " FROM pipeline_runs WHERE run_id = ? ORDER BY id", (last["run_id"],))]
    conn.close()
    return jsonify({"run_id": last["run_id"] if last else None, "stages": stages})


@bp.post("/api/pipeline/run")
@roles("coordinator")
def run_now():
    """Re-score and re-rank every application. An optional CSV upload (field 'file') is added."""
    csv_path = ""            # "" = database only
    tmp_dir = None
    upload = request.files.get("file")
    if upload and upload.filename:
        if not upload.filename.lower().endswith(".csv"):
            return error("Only .csv files are accepted", 400)
        tmp_dir = tempfile.TemporaryDirectory()
        csv_path = os.path.join(tmp_dir.name, "upload.csv")
        upload.save(csv_path)
    try:
        result = run_pipeline(csv_path, current_app.config["DB_PATH"])
    except AcquireError as exc:
        return error(str(exc), 400)
    finally:
        if tmp_dir:
            tmp_dir.cleanup()
    rejected = [{"stage": r["stage"], "student_no": r["row"].get("student_no"),
                 "reason": r["reason"]} for r in result["rejected"]]
    return jsonify({"run_id": result["run_id"], "stages": result["stages"],
                    "rejected": rejected[:50]})
