"""Scoring criteria. Base class + subclasses that override score() (polymorphism).
Each score() returns 0 to 100."""
import config


class Criterion:
    def __init__(self, name, weight, children=None):
        self.name = name
        self.weight = weight
        self.children = children or []

    def score(self, applicant):
        raise NotImplementedError("Subclasses must override score()")


class GWACriterion(Criterion):
    def score(self, applicant):
        span = config.GWA_MAX - config.GWA_MIN
        return (config.GWA_MAX - applicant.gwa) / span * 100   # 1.00 -> 100, 5.00 -> 0


class IncomeCriterion(Criterion):
    def score(self, applicant):
        if applicant.income >= config.INCOME_CEILING:
            return 0.0
        return (1 - applicant.income / config.INCOME_CEILING) * 100   # lower income, higher score


class ResidencyCriterion(Criterion):
    def score(self, applicant):
        return 100.0 if applicant.province in config.TARGET_PROVINCES else 0.0


class EssayCriterion(Criterion):
    def score(self, applicant):
        return max(0.0, min(100.0, applicant.essay_score))


def total_weight(node):
    """Recursion: add up the weights of a nested criteria tree.
    Base case: a node with no children returns its own weight."""
    if not node.children:
        return node.weight
    return sum(total_weight(child) for child in node.children)


def build_criteria():
    w = config.WEIGHTS
    return [
        GWACriterion("GWA", w["gwa"]),
        IncomeCriterion("Family income", w["income"]),
        ResidencyCriterion("Residency", w["residency"]),
        EssayCriterion("Essay", w["essay"]),
    ]
