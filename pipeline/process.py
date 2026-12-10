
"""Stage 4: eligibility rules, weighted scores, and ranking."""
import config

from models.applicant import Applicant
from models.criteria import build_criteria, total_weight, weighted_breakdown
from pipeline.base import PipelineStage


class ProcessStage(PipelineStage):
    name = "Process"

    def __init__(self, criteria=None):
        super().__init__()
        self.criteria = criteria or build_criteria()

    def eligibility_reason(self, applicant):
        if applicant.gwa > config.MAX_ELIGIBLE_GWA:
            return (
                f"GWA {applicant.gwa:.2f} is worse than "
                f"{config.MAX_ELIGIBLE_GWA:.2f}"
            )

        if applicant.income > config.INCOME_CEILING:
            return "Family income is above the ceiling"

        return ""

    def compute_score(self, applicant):
        weighted = sum(
            criterion.weight * criterion.score(applicant)
            for criterion in self.criteria
        )
        denominator = sum(
            total_weight(criterion) for criterion in self.criteria
        )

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

            reason = self.eligibility_reason(person)

            out = dict(
                row,
                _order=order,
                rank=None,
                reason=reason,
            )

            if reason:
                # Fails the scholarship eligibility requirements.
                out.update(
                    status="ineligible",
                    score=0.0,
                    breakdown={},
                )

            elif person.essay_score is None:
                # Eligible so far, but the essay has not been evaluated.
                out.update(
                    status="pending",
                    score=None,
                    breakdown={},
                    reason="Essay score is pending evaluation",
                )

            else:
                # All required scores are available.
                breakdown = weighted_breakdown(person, self.criteria)

                out.update(
                    status="eligible",
                    score=round(self.compute_score(person), 2),
                    breakdown=breakdown,
                    reason="",
                )

            results.append(out)

        eligible = sorted(
            (row for row in results if row["status"] == "eligible"),
            key=lambda row: (
                -row["score"],
                row["income"],
                row["_order"],
            ),
        )

        for position, row in enumerate(eligible, start=1):
            row["rank"] = position

        for row in results:
            row.pop("_order")

        return results
