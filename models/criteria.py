
"""Scoring criteria for the Scholarship Application Screening and Ranking System.

Each criterion returns a score from 0 to 100.
The final score is calculated using the configured criterion weights.
"""

import config


class Criterion:
    def __init__(self, name, weight, children=None):
        self.name = name
        self.weight = weight
        self.children = children or []

    def score(self, applicant):
        raise NotImplementedError("Subclasses must override score()")


class GWACriterion(Criterion):
    """Higher academic performance receives a higher score."""

    def score(self, applicant):
        span = config.GWA_MAX - config.GWA_MIN

        if span <= 0:
            return 0.0

        result = (
            (config.GWA_MAX - applicant.gwa) / span
        ) * 100

        return max(0.0, min(100.0, result))


class IncomeCriterion(Criterion):
    """Lower annual family income receives a higher score."""

    def score(self, applicant):
        if config.INCOME_CEILING <= 0:
            return 0.0

        if applicant.income >= config.INCOME_CEILING:
            return 0.0

        result = (
            1 - applicant.income / config.INCOME_CEILING
        ) * 100

        return max(0.0, min(100.0, result))


class ResidencyCriterion(Criterion):
    """Applicants from target provinces receive the residency score."""

    def score(self, applicant):
        return (
            100.0
            if applicant.province in config.TARGET_PROVINCES
            else 0.0
        )


class EssayCriterion(Criterion):
    """Essay score is limited to the valid 0 to 100 range."""

    def score(self, applicant):
        return max(0.0, min(100.0, applicant.essay_score))


def total_weight(node):
    """Calculate the total weight of a criterion and its children."""

    if not node.children:
        return node.weight

    return sum(total_weight(child) for child in node.children)


def build_criteria():
    """Build the scholarship scoring criteria using config weights."""

    weights = config.WEIGHTS

    return [
        GWACriterion("GWA", weights["gwa"]),
        IncomeCriterion("Family income", weights["income"]),
        ResidencyCriterion("Residency", weights["residency"]),
        EssayCriterion("Essay", weights["essay"]),
    ]


def weighted_breakdown(applicant, criteria=None):
    """Return the weighted points and maximum points for each criterion."""

    criteria = criteria or build_criteria()

    denominator = sum(total_weight(criterion) for criterion in criteria)

    if denominator <= 0:
        return {}

    keys = {
        "GWA": "gwa",
        "Family income": "income",
        "Residency": "residency",
        "Essay": "essay",
    }

    breakdown = {}

    for criterion in criteria:
        key = keys[criterion.name]

        breakdown[key] = {
            "points": round(
                criterion.weight * criterion.score(applicant)
                / denominator,
                2
            ),
            "out_of": round(
                criterion.weight / denominator * 100,
                2
            ),
        }

    return breakdown
