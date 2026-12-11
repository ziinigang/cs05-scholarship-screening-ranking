"""Stage 5: save processed applications to SQLite (? placeholders, no string joining)."""
import config
from pipeline.base import PipelineStage

UPSERT = """
INSERT INTO applications
    (scholarship_id, student_no, name, gwa, income, province, municipality, essay_score,
     status, score, rank, reason)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(scholarship_id, student_no) DO UPDATE SET
    name=excluded.name, gwa=excluded.gwa, income=excluded.income,
    province=excluded.province, municipality=excluded.municipality,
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
                r["rank"], r["reason"]))
        self.conn.commit()
        return records
