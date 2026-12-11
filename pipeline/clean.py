"""Stage 3: trim and normalize text, fill a missing scholarship, drop duplicates (set)."""
import config
from pipeline.base import PipelineStage
from pipeline.exceptions import DuplicateApplicationError


def check_duplicate(key, seen):
    """Raise DuplicateApplicationError when key was already seen, otherwise remember it."""
    if key in seen:
        raise DuplicateApplicationError(
            f"Duplicate student number: {key[1]} (scholarship {key[0]})")
    seen.add(key)


class CleanStage(PipelineStage):
    name = "Clean"

    def __init__(self, default_scholarship_id=None):
        super().__init__()
        self.default_scholarship_id = default_scholarship_id or config.DEFAULT_SCHOLARSHIP_ID

    def run(self, records):
        seen = set()                 # (scholarship_id, student_no) pairs already kept
        cleaned = []
        for row in records:
            row = dict(row)
            row["student_no"] = row["student_no"].strip()
            row["name"] = " ".join(row["name"].split()).title()
            row["province"] = row["province"].strip().title()
            row["municipality"] = row["municipality"].strip().title()
            row["scholarship_id"] = row.get("scholarship_id") or self.default_scholarship_id
            key = (row["scholarship_id"], row["student_no"].lower())
            try:
                check_duplicate(key, seen)
            except DuplicateApplicationError as exc:
                self.reject(row, str(exc))
                continue
            cleaned.append(row)
        return cleaned
