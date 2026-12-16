
"""Stage 2: reject rows with missing fields or invalid values."""
import math

import config
from services.psgc import LocationError, get_directory
from pipeline.base import PipelineStage
from pipeline.exceptions import (
    InvalidGWAError,
    InvalidIncomeError,
    InvalidScholarshipError,
    InvalidScoreError,
    MissingFieldError,
    PipelineError,
)


def check_row(row):
    """Return a typed copy of the row or raise a PipelineError subclass."""
    if row.get("locality_code"):
        directory = get_directory()
        try:
            place = directory.lookup(row["locality_code"], "city", "municipality")
            province, town = directory.labels(place)
            if row.get("province") or row.get("municipality"):
                directory.check_names(place, row.get("province", ""), row.get("municipality", ""))
        except LocationError as exc:
            raise PipelineError(str(exc)) from exc
        row = dict(row, locality_code=place["code"], province=row.get("province") or province,
                   municipality=row.get("municipality") or town)
    for field in config.REQUIRED_FIELDS:
        if field == "province" and row.get("locality_code") and not row["province"]:
            continue  # A verified direct regional child has no province.
        if str(row.get(field) or "").strip() == "":
            raise MissingFieldError(f"Missing required field: {field}")

    try:
        gwa = float(row["gwa"])
    except (TypeError, ValueError) as exc:
        raise InvalidGWAError("GWA must be a number") from exc

    if not math.isfinite(gwa) or not config.GWA_MIN <= gwa <= config.GWA_MAX:
        raise InvalidGWAError(
            f"GWA must be {config.GWA_MIN:.2f} to {config.GWA_MAX:.2f}"
        )

    try:
        income = float(row["income"])
    except (TypeError, ValueError) as exc:
        raise InvalidIncomeError("Income must be a number") from exc

    if not math.isfinite(income) or income < 0:
        raise InvalidIncomeError("Income must be a valid non-negative number")

    raw_essay = row.get("essay_score")

    if raw_essay is None or str(raw_essay).strip() == "":
        essay = None
    else:
        try:
            essay = float(raw_essay)
        except (TypeError, ValueError) as exc:
            raise InvalidScoreError("Essay score must be a number") from exc

        if not math.isfinite(essay) or not 0 <= essay <= 100:
            raise InvalidScoreError("Essay score must be 0 to 100")

    clean = dict(row)
    clean.update(
        gwa=gwa,
        income=income,
        essay_score=essay,
        scholarship_id=parse_scholarship_id(row.get("scholarship_id")),
    )
    return clean


def parse_scholarship_id(raw):
    """Blank means "not given" (the Clean stage fills the default); otherwise a positive int."""
    if raw is None or str(raw).strip() == "":
        return None
    text = str(raw).strip()
    if not text.isdigit() or int(text) < 1:
        raise InvalidScholarshipError("Scholarship ID must be a positive whole number")
    return int(text)


class ValidateStage(PipelineStage):
    name = "Validate"

    def run(self, records):
        valid = []

        for row in records:
            try:
                typed = check_row(row)
            except PipelineError as exc:
                self.reject(row, str(exc))
            else:
                valid.append(typed)

        return valid
