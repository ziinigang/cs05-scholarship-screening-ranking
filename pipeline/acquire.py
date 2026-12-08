"""Stage 1: read applications from a CSV file (file I/O)."""
import csv

from pipeline.base import PipelineStage
from pipeline.exceptions import AcquireError


class AcquireStage(PipelineStage):
    name = "Acquire"

    def __init__(self, csv_path, conn=None):
        super().__init__()
        self.csv_path = csv_path     # optional CSV upload
        self.conn = conn             # optional: also re-read applications already in the database

    def run(self, records):
        rows = []
        if self.csv_path:
            try:
                with open(self.csv_path, newline="", encoding="utf-8") as handle:
                    rows = [dict(row) for row in csv.DictReader(handle)]
            except FileNotFoundError as exc:
                raise AcquireError(f"Input file not found: {self.csv_path}") from exc
        if self.conn is not None:
            have = {str(r.get("student_no") or "").strip().lower() for r in rows}
            cursor = self.conn.execute(
                "SELECT student_no, name, gwa, income, province, municipality, essay_score"
                " FROM applications")
            while True:                          # read the database 100 rows at a time
                batch = cursor.fetchmany(100)
                if not batch:
                    break                        # no more rows, stop the loop
                for r in batch:
                    if r["student_no"].lower() not in have:    # CSV row wins over the stored one
                        rows.append(dict(r))
        return rows
