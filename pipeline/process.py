"""Stage 4: document check, eligibility rules, weighted scores, and ranking per scholarship."""
import config

from models.applicant import Applicant
from models.criteria import build_criteria, total_weight, weighted_breakdown
from pipeline.base import PipelineStage


def missing_documents(row):
    """Required document types an online application has not uploaded (empty set if none)."""
    uploaded = row.get("documents")
    if uploaded is None:                      # CSV import: documents were checked on paper
        return set()
    return set(config.REQUIRED_DOCUMENTS) - set(uploaded)


class ProcessStage(PipelineStage):
    name = "Process"

    def __init__(self, criteria=None, scholarships=None):
        super().__init__()
        self.criteria = criteria                  # fixed criteria for every row (tests, custom runs)
        self.scholarships = scholarships or {}    # {scholarship_id: Scholarship} with own rules

    def rules_for(self, row):
        return self.scholarships.get(row.get("scholarship_id"))

    def criteria_for(self, program):
        if self.criteria:
            return self.criteria
        if program is None:
            return build_criteria()
        return build_criteria(program.target_provinces, program.income_ceiling)

    def eligibility_reason(self, applicant, program=None):
        if program is not None:
            return program.eligibility_reason(applicant)

        if applicant.gwa > config.MAX_ELIGIBLE_GWA:
            return (
                f"GWA {applicant.gwa:.2f} is worse than "
                f"{config.MAX_ELIGIBLE_GWA:.2f}"
            )

        if applicant.income > config.INCOME_CEILING:
            return "Family income is above the ceiling"

        return ""

    def compute_score(self, applicant, criteria=None):
        criteria = criteria or self.criteria or build_criteria()
        weighted = sum(
            criterion.weight * criterion.score(applicant)
            for criterion in criteria
        )
        denominator = sum(total_weight(criterion) for criterion in criteria)

        if denominator <= 0:
            return 0.0

        return weighted / denominator

    def run(self, records):
        results = []

        for order, row in enumerate(records):
            person = Applicant(
                row["student_no"],
                row["name"],
                row["gwa"],
                row["income"],
                row["province"],
                row["municipality"],
                row.get("essay_score"),
            )
            program = self.rules_for(row)
            criteria = self.criteria_for(program)
            reason = self.eligibility_reason(person, program)
            missing = missing_documents(row)

            out = dict(row, _order=order, rank=None, reason=reason)

            if reason:
                # Fails the scholarship eligibility requirements.
                out.update(status="ineligible", score=0.0, breakdown={})

            elif missing:
                labels = sorted(config.DOCUMENT_TYPES[kind] for kind in missing)
                out.update(status="pending", score=None, breakdown={},
                           reason="Missing required documents: " + "; ".join(labels))

            elif person.essay_score is None:
                # Eligible so far, but the essay has not been evaluated.
                out.update(status="pending", score=None, breakdown={},
                           reason="Essay score is pending evaluation")

            else:
                # All required scores and documents are available.
                out.update(
                    status="eligible",
                    score=round(self.compute_score(person, criteria), 2),
                    breakdown=weighted_breakdown(person, criteria),
                    reason="",
                )

            results.append(out)

        # Rank eligible applicants inside each scholarship: score, then lower income, then order.
        eligible = sorted(
            (row for row in results if row["status"] == "eligible"),
            key=lambda row: (
                row.get("scholarship_id") or 0,
                -row["score"],
                row["income"],
                row["_order"],
            ),
        )

        position, current = 0, object()
        for row in eligible:
            if row.get("scholarship_id") != current:
                current, position = row.get("scholarship_id"), 0
            position += 1
            row["rank"] = position

        for row in results:
            row.pop("_order")

        return results
