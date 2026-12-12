"""Run the whole pipeline: python -m pipeline.run"""

import csv
import logging
import os
import secrets
from datetime import datetime

import config
from db import get_connection, init_db
from models.scholarship import Scholarship
from pipeline.acquire import AcquireStage
from pipeline.clean import CleanStage
from pipeline.process import ProcessStage
from pipeline.store import StoreStage
from pipeline.validate import ValidateStage


logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("pipeline")

REPORT_FIELDS = ("scholarship_id", "rank", "student_no", "name", "gwa", "income",
                 "province", "status", "score", "reason")


def load_scholarships(conn):
    """Every scholarship's own rules, keyed by id (dictionary lookup table)."""
    return {row["id"]: Scholarship.from_row(row)
            for row in conn.execute("SELECT * FROM scholarships")}


def report_path(db_path):
    """data/processed/last_run_report.csv next to the database file."""
    folder = os.path.join(os.path.dirname(os.path.abspath(db_path)), "processed")
    return os.path.join(folder, "last_run_report.csv")


def write_report(records, path):
    """File output: the processed rows of this run, ranked rows first."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ordered = sorted(records, key=lambda r: (r.get("scholarship_id") or 0,
                                              r.get("rank") is None, r.get("rank") or 0))
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=REPORT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(ordered)
    return path


def run_pipeline(csv_path=None, db_path=None, default_scholarship_id=None):
    csv_path = config.RAW_CSV if csv_path is None else csv_path
    db_path = db_path or config.DB_PATH
    default_scholarship_id = default_scholarship_id or config.DEFAULT_SCHOLARSHIP_ID

    conn = get_connection(db_path)
    init_db(conn)

    now = datetime.now()
    started = now.strftime("%Y-%m-%d %H:%M:%S")
    run_id = f"run-{now:%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"   # unique even within a second

    stages = [
        AcquireStage(csv_path, conn, default_scholarship_id),
        ValidateStage(),
        CleanStage(default_scholarship_id),
        ProcessStage(scholarships=load_scholarships(conn)),
        StoreStage(conn),
    ]

    records = []
    rejected = []
    ran = []
    report = None

    try:
        for stage in stages:
            ran.append(stage)
            records = stage.execute(records)
            rejected.extend(stage.rejected)

            summary = stage.summary()

            log.info(
                "%-9s in=%-4s out=%-4s rejected=%-3s %ss",
                summary["stage"],
                summary["records_in"],
                summary["records_out"],
                summary["rejected"],
                summary["seconds"],
            )
        report = write_report(records, report_path(db_path))

    finally:
        try:
            for stage in ran:
                summary = stage.summary()

                conn.execute(
                    """
                    INSERT INTO pipeline_runs (
                        run_id,
                        stage,
                        status,
                        records_in,
                        records_out,
                        rejected,
                        seconds,
                        started_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        summary["stage"],
                        summary["status"],
                        summary["records_in"],
                        summary["records_out"],
                        summary["rejected"],
                        summary["seconds"],
                        started,
                    ),
                )

            conn.commit()

        finally:
            conn.close()

    return {
        "run_id": run_id,
        "started_at": started,
        "stages": [stage.summary() for stage in ran],
        "rejected": rejected,
        "report": report,
    }


if __name__ == "__main__":
    result = run_pipeline()

    for item in result["rejected"]:
        log.info(
            "REJECTED [%s] %s -> %s",
            item["stage"],
            item["row"].get("student_no"),
            item["reason"],
        )
    log.info("Report written to %s", result["report"])
