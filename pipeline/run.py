
"""Run the whole pipeline: python -m pipeline.run"""

import logging
from datetime import datetime

import config
from db import get_connection, init_db
from pipeline.acquire import AcquireStage
from pipeline.clean import CleanStage
from pipeline.process import ProcessStage
from pipeline.store import StoreStage
from pipeline.validate import ValidateStage


logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("pipeline")


def run_pipeline(csv_path=None, db_path=None):
    csv_path = config.RAW_CSV if csv_path is None else csv_path
    db_path = db_path or config.DB_PATH

    conn = get_connection(db_path)
    init_db(conn)

    started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    stages = [
        AcquireStage(csv_path, conn),
        ValidateStage(),
        CleanStage(),
        ProcessStage(),
        StoreStage(conn),
    ]

    records = []
    rejected = []
    ran = []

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
                        started,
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
        "run_id": started,
        "stages": [stage.summary() for stage in ran],
        "rejected": rejected,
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
