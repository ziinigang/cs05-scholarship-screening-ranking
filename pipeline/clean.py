"""Stage 3: trim and normalize text, drop duplicate student numbers (set)."""
from pipeline.base import PipelineStage
from pipeline.exceptions import DuplicateApplicationError


class CleanStage(PipelineStage):
    name = "Clean"

    def run(self, records):
        seen = set()
        cleaned = []
        for row in records:
            row = dict(row)
            row["student_no"] = row["student_no"].strip()
            row["name"] = " ".join(row["name"].split()).title()
            row["province"] = row["province"].strip().title()
            row["municipality"] = row["municipality"].strip().title()
            key = row["student_no"].lower()
            if key in seen:
                self.reject(row, str(DuplicateApplicationError(
                    f"Duplicate student number: {row['student_no']}")))
                continue
            seen.add(key)
            cleaned.append(row)
        return cleaned
