"""Stage 2: reject rows with missing fields or out-of-range values."""
import config
from pipeline.base import PipelineStage
from pipeline.exceptions import (InvalidGWAError, InvalidIncomeError, InvalidScoreError,
                                 MissingFieldError, PipelineError)


def check_row(row):
    """Return a typed copy of the row or raise a PipelineError subclass."""
    for field in config.REQUIRED_FIELDS:
        if str(row.get(field) or "").strip() == "":
            raise MissingFieldError(f"Missing required field: {field}")

    try:
        gwa = float(row["gwa"])
    except (TypeError, ValueError) as exc:
        raise InvalidGWAError("GWA must be a number") from exc
    if not config.GWA_MIN <= gwa <= config.GWA_MAX:
        raise InvalidGWAError(f"GWA must be {config.GWA_MIN:.2f} to {config.GWA_MAX:.2f}")

    try:
        income = float(row["income"])
    except (TypeError, ValueError) as exc:
        raise InvalidIncomeError("Income must be a number") from exc
    if income < 0:
        raise InvalidIncomeError("Income cannot be negative")

    try:
        essay = float(row.get("essay_score") or 0)
    except ValueError as exc:
        raise InvalidScoreError("Essay score must be a number") from exc
    if not 0 <= essay <= 100:
        raise InvalidScoreError("Essay score must be 0 to 100")

    clean = dict(row)
    clean.update(gwa=gwa, income=income, essay_score=essay)
    return clean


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
