"""Section 9 proof: run the shared form checks against the unreviewed AI slop form.

Run from the project root:
    python -m unittest discover -s ai-slop -p "test_*.py" -v
Failures here are expected: they are the evidence of what the slop version is missing.
"""
import os
import unittest

from tests.form_checks import FormChecks

SLOP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")


class SlopFormTest(FormChecks, unittest.TestCase):
    def get_html(self):
        with open(SLOP, encoding="utf-8") as handle:
            return handle.read()

    def submit(self, payload):
        return None     # the slop version is a static page: there is no server to validate data


if __name__ == "__main__":
    unittest.main()
