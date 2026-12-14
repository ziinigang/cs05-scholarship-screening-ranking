import unittest

import config
from models.applicant import Applicant
from models.criteria import (
    Criterion,
    GWACriterion,
    IncomeCriterion,
    ResidencyCriterion,
    build_criteria,
    total_weight,
    weighted_breakdown,
)


def make(gwa=1.5, income=100000, province="Pangasinan", essay=80):
    return Applicant("2026-0001", "Test User", gwa, income, province, "Lingayen", essay)


class TestApplicant(unittest.TestCase):
    def test_protected_and_private_access(self):
        a = make()
        self.assertEqual(a.gwa, 1.5)
        self.assertEqual(a.income, 100000.0)
        self.assertFalse(hasattr(a, "__income"))
        self.assertEqual(a._Applicant__income, 100000.0)


class TestCriteria(unittest.TestCase):
    def test_gwa_boundaries(self):
        self.assertEqual(GWACriterion("g", 1).score(make(gwa=1.0)), 100)
        self.assertEqual(GWACriterion("g", 1).score(make(gwa=5.0)), 0)
        self.assertEqual(GWACriterion("g", 1).score(make(gwa=3.0)), 50)

    def test_income_lower_is_better(self):
        c = IncomeCriterion("i", 1)
        self.assertEqual(c.score(make(income=0)), 100)
        self.assertEqual(c.score(make(income=250000)), 0)
        self.assertEqual(c.score(make(income=900000)), 0)

    def test_residency(self):
        self.assertEqual(ResidencyCriterion("r", 1).score(make()), 100)
        self.assertEqual(ResidencyCriterion("r", 1).score(make(province="Tarlac")), 0)

    def test_essay_is_not_a_scoring_criterion(self):
        criteria = build_criteria()

        self.assertEqual(
            [criterion.name for criterion in criteria],
            ["GWA", "Family income", "Residency"],
        )

        self.assertNotIn("essay", config.WEIGHTS)
        self.assertAlmostEqual(
            sum(criterion.weight for criterion in criteria),
            1.0,
        )

    def test_weighted_breakdown_excludes_essay(self):
        breakdown = weighted_breakdown(make(essay=None))

        self.assertEqual(
            set(breakdown.keys()),
            {"gwa", "income", "residency"},
        )

        self.assertEqual(breakdown["gwa"]["out_of"], 50.0)
        self.assertEqual(breakdown["income"]["out_of"], 35.0)
        self.assertEqual(breakdown["residency"]["out_of"], 15.0)

    def test_base_class_must_be_overridden(self):
        with self.assertRaises(NotImplementedError):
            Criterion("x", 1).score(make())

    def test_recursive_total_weight(self):
        tree = Criterion("root", 0, children=[
            Criterion("a", 0.3),
            Criterion("group", 0, children=[
                Criterion("b", 0.2),
                Criterion("c", 0.5),
            ]),
        ])
        self.assertAlmostEqual(total_weight(tree), 1.0)


if __name__ == "__main__":
    unittest.main()