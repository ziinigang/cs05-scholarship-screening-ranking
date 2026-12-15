"""Stage 5: save processed applications to SQLite (? placeholders, no string joining)."""
import config
from services.psgc import get_directory
from pipeline.base import PipelineStage

UPSERT = """
INSERT INTO applications
    (scholarship_id, student_no, name, gwa, income, province, municipality, essay_score,
     status, score, rank, reason, locality_code)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(scholarship_id, student_no) DO UPDATE SET
    name=excluded.name, gwa=excluded.gwa, income=excluded.income,
    province=excluded.province, municipality=excluded.municipality, locality_code=excluded.locality_code,
    essay_score=excluded.essay_score, status=excluded.status,
    score=excluded.score, rank=excluded.rank, reason=excluded.reason
"""


class StoreStage(PipelineStage):
    name = "Store"

    def __init__(self, conn):
        super().__init__()
        self.conn = conn

    def run(self, records):
        for r in records:
            self.conn.execute(UPSERT, (
                r.get("scholarship_id") or config.DEFAULT_SCHOLARSHIP_ID,
                r["student_no"], r["name"], r["gwa"], r["income"], r["province"],
                r["municipality"], r["essay_score"], r["status"], r["score"],
                r["rank"], r["reason"], r.get("locality_code") or
                get_directory().legacy_code(r["province"], r["municipality"])))
        self.conn.commit()
        return records
