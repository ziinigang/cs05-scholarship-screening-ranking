
"""Stage 4: eligibility rules, weighted score, ranking."""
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
        """Return '' if eligible, otherwise the reason."""
        if applicant.gwa > config.MAX_ELIGIBLE_GWA:
            return f"GWA {applicant.gwa:.2f} is worse than {config.MAX_ELIGIBLE_GWA:.2f}"
        if applicant.income > config.INCOME_CEILING:
            return "Family income is above the ceiling"
        return ""

    def compute_score(self, applicant):
        weighted = sum(c.weight * c.score(applicant) for c in self.criteria)
        return weighted / sum(total_weight(c) for c in self.criteria)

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
                row["essay_score"]
            )

            reason = self.eligibility_reason(person)
            out = dict(row, _order=order, rank=None, reason=reason)

            if reason:
                out.update(status="ineligible", score=0.0, breakdown={})
            else:
                breakdown = weighted_breakdown(person, self.criteria)
                out.update(
                    status="eligible",
                    score=round(self.compute_score(person), 2),
                    breakdown=breakdown
                )

            results.append(out)

        # Rank: highest score, then lower income, then earlier submission
        eligible = sorted(
            (r for r in results if r["status"] == "eligible"),
            key=lambda r: (-r["score"], r["income"], r["_order"])
        )

        for position, row in enumerate(eligible, start=1):
            row["rank"] = position

        for row in results:
            row.pop("_order")

        return results
