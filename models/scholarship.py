"""Domain model: one scholarship program with its own slots and eligibility rules."""
from datetime import date

import config
from pipeline.exceptions import ScholarshipError
from services.psgc import LocationError, get_directory

AVAILABLE, FULL, CLOSED = "Available", "Full Slots", "Closed"


class Scholarship:
    def __init__(self, scholarship_id, title, sponsor, slots,
                 max_gwa=config.MAX_ELIGIBLE_GWA, income_ceiling=config.INCOME_CEILING,
                 target_province="Pangasinan", deadline=None, status="open", description="",
                 coverage="unspecified", coverage_province="", coverage_municipality="",
                 funding_type=None, coverage_code=None):
        self.id = scholarship_id
        self.title = title
        self.sponsor = sponsor
        self.funding_type = funding_type
        self.description = description
        self.target_province = target_province
        self.coverage = coverage
        self.coverage_code = coverage_code
        self.coverage_province = coverage_province
        self.coverage_municipality = coverage_municipality
        self.deadline = deadline          # "YYYY-MM-DD" or None
        self.status = status              # "open" or "closed", set by the coordinator
        self._slots = int(slots)          # protected: read through the property
        self._max_gwa = float(max_gwa)
        self._income_ceiling = float(income_ceiling)

    @classmethod
    def from_row(cls, row):
        return cls(row["id"], row["title"], row["sponsor"], row["slots"], row["max_gwa"],
                   row["income_ceiling"], row["target_province"], row["deadline"],
                   row["status"], row["description"], row["coverage"],
                   row["coverage_province"], row["coverage_municipality"], row["funding_type"],
                   row["coverage_code"])

    @property
    def slots(self):
        return self._slots

    @property
    def max_gwa(self):
        return self._max_gwa

    @property
    def income_ceiling(self):
        return self._income_ceiling

    @property
    def target_provinces(self):
        return {self.target_province}

    def eligibility_reason(self, applicant):
        """Empty string when the applicant meets this program's rules, otherwise the reason."""
        if applicant.gwa > self._max_gwa:
            return f"GWA {applicant.gwa:.2f} is worse than {self._max_gwa:.2f}"
        if applicant.income > self._income_ceiling:
            return "Family income is above the ceiling"
        return ""

    def remaining_slots(self, approved_count):
        return max(0, self._slots - approved_count)

    def is_past_deadline(self, today=None):
        if not self.deadline:
            return False
        today = today or date.today()
        return date.fromisoformat(self.deadline) < today

    def display_status(self, approved_count, today=None):
        """Closed (by the coordinator or past the deadline) > Full Slots > Available."""
        if self.status == "closed" or self.is_past_deadline(today):
            return CLOSED
        if approved_count >= self._slots:
            return FULL
        return AVAILABLE

    def to_dict(self, approved_count=0, applicant_count=0, today=None):
        directory = get_directory()
        location = directory.codes.get(self.coverage_code)
        region = directory.codes[location["region_code"]] if location else None
        return {
            "id": self.id, "title": self.title, "sponsor": self.sponsor,
            "funding_type": self.funding_type,
            "description": self.description, "slots": self._slots,
            "max_gwa": self._max_gwa, "income_ceiling": self._income_ceiling,
            "target_province": self.target_province, "deadline": self.deadline,
            "coverage": self.coverage, "coverage_province": self.coverage_province,
            "coverage_municipality": self.coverage_municipality,
            "coverage_code": self.coverage_code,
            "coverage_region": region["name"] if region else "",
            "state": self.status,
            "status": self.display_status(approved_count, today),
            "approved": approved_count,
            "remaining_slots": self.remaining_slots(approved_count),
            "applicants": applicant_count,
        }


def _text(body, key, required=True, limit=200):
    value = " ".join(str(body.get(key) or "").split())
    if required and not value:
        raise ScholarshipError(f"{key.replace('_', ' ').capitalize()} is required")
    if len(value) > limit:
        raise ScholarshipError(f"{key.replace('_', ' ').capitalize()} is too long")
    return value


def _number(body, key, kind, low, high, default=None):
    raw = body.get(key, default)
    try:
        value = kind(raw)
    except (TypeError, ValueError) as exc:
        raise ScholarshipError(f"{key.replace('_', ' ').capitalize()} must be a number") from exc
    if not low <= value <= high:
        raise ScholarshipError(
            f"{key.replace('_', ' ').capitalize()} must be from {low:g} to {high:g}")
    return value


def validate_payload(body, existing=None):
    """Check the coordinator's scholarship form. Returns clean values or raises ScholarshipError."""
    if not isinstance(body, dict):
        raise ScholarshipError("Request body must be JSON")

    title = _text(body, "title", limit=config.SCHOLARSHIP_TITLE_MAX)
    if len(title) < 3:
        raise ScholarshipError("Title must be at least 3 characters")

    deadline = str(body.get("deadline") or "").strip() or None
    if deadline:
        try:
            date.fromisoformat(deadline)
        except ValueError as exc:
            raise ScholarshipError("Deadline must be a date like 2027-03-31") from exc

    status = str(body.get("state") or body.get("status") or "open").strip().lower()
    if status not in config.SCHOLARSHIP_STATES:
        raise ScholarshipError("State must be open or closed")

    funding_type = body.get("funding_type")
    if funding_type not in ("public", "private"):
        raise ScholarshipError("Choose public or private scholarship funding")
    coverage = body.get("coverage", "unspecified")
    if coverage not in ("unspecified", "nationwide", "province", "municipality"):
        raise ScholarshipError("Invalid geographic coverage")
    province, town, code = "", "", None
    if coverage in ("province", "municipality"):
        if (existing and existing.coverage == coverage and not existing.coverage_code
                and body.get("keep_coverage") is True
                and not any(body.get(k) for k in ("region_code", "province_code", "locality_code",
                                                  "coverage_code", "coverage_province", "coverage_municipality"))):
            province, town = existing.coverage_province, existing.coverage_municipality
        else:
            directory = get_directory()
            try:
                target = directory.selection(body, coverage=True)
            except LocationError as exc:
                raise ScholarshipError(str(exc)) from exc
            expected = ("province",) if coverage == "province" else ("city", "municipality")
            if not target or target["kind"] not in expected:
                raise ScholarshipError("Choose a valid location for this coverage type.")
            province, town = directory.labels(target)
            code = target["code"]

    return {
        "title": title,
        "funding_type": funding_type,
        "coverage": coverage,
        "coverage_code": code,
        "coverage_province": province if coverage in ("province", "municipality") else "",
        "coverage_municipality": town if coverage == "municipality" else "",
        "sponsor": _text(body, "sponsor", limit=120),
        "description": _text(body, "description", required=False,
                             limit=config.SCHOLARSHIP_DESCRIPTION_MAX),
        "slots": _number(body, "slots", int, 1, config.SCHOLARSHIP_SLOTS_MAX),
        "max_gwa": _number(body, "max_gwa", float, config.GWA_MIN, config.GWA_MAX,
                           config.MAX_ELIGIBLE_GWA),
        "income_ceiling": _number(body, "income_ceiling", float, 1, 100_000_000,
                                  config.INCOME_CEILING),
        "target_province": _text(body, "target_province", required=False, limit=80).title()
        or "Pangasinan",
        "deadline": deadline,
        "status": status,
    }
