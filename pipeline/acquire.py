"""Stage 1: read applications from a CSV file (file I/O) and from the database."""
import csv

from pipeline.base import PipelineStage
from pipeline.exceptions import AcquireError


def _key(scholarship_id, student_no):
    return (str(scholarship_id or "").strip(), str(student_no or "").strip().lower())


class AcquireStage(PipelineStage):
    name = "Acquire"

    def __init__(self, csv_path, conn=None, default_scholarship_id=None):
        super().__init__()
        self.csv_path = csv_path     # optional CSV upload
        self.conn = conn             # optional: also re-read applications already in the database
        self.default_scholarship_id = default_scholarship_id

    def read_csv(self):
        try:
            with open(self.csv_path, newline="", encoding="utf-8-sig") as handle:
                rows = [dict(row) for row in csv.DictReader(handle)]
        except FileNotFoundError as exc:
            raise AcquireError(f"Input file not found: {self.csv_path}") from exc
        except (UnicodeDecodeError, csv.Error) as exc:
            raise AcquireError("The CSV file could not be read") from exc
        for row in rows:
            row["documents"] = None          # paper submission: documents checked offline
            if not str(row.get("scholarship_id") or "").strip() and self.default_scholarship_id:
                row["scholarship_id"] = self.default_scholarship_id
        return rows

    def documents_by_application(self):
        found = {}
        for doc in self.conn.execute("SELECT application_id, doc_type FROM documents"):
            found.setdefault(doc["application_id"], set()).add(doc["doc_type"])
        return found

    def run(self, records):
        rows = self.read_csv() if self.csv_path else []
        if self.conn is not None:
            have = {_key(r.get("scholarship_id"), r.get("student_no")) for r in rows}
            docs = self.documents_by_application()
            cursor = self.conn.execute(
                "SELECT id, scholarship_id, user_id, student_no, name, gwa, income, province,"
                " municipality, essay_score, locality_code FROM applications ORDER BY id")
            while True:                          # read the database 100 rows at a time
                batch = cursor.fetchmany(100)
                if not batch:
                    break                        # no more rows, stop the loop
                for r in batch:
                    if _key(r["scholarship_id"], r["student_no"]) in have:
                        continue                 # CSV row wins over the stored one
                    row = dict(r)
                    # Online applications must upload documents; imported ones were checked on paper.
                    row["documents"] = docs.get(r["id"], set()) if r["user_id"] else None
                    rows.append(row)
        return rows
