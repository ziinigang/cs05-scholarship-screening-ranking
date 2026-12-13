"""Shared quality checks for an application form (section 9: proof with tests).

The same checks run against two versions:
  * tests/test_form_quality.py  -> the engineered form in this system (must all pass)
  * ai-slop/test_slop_form.py   -> the one-prompt AI slop form (shows which checks it fails)

A subclass supplies get_html() and submit(payload); submit returns the HTTP status code,
or None when the version has no server that could check the data.
"""
from html.parser import HTMLParser


class _FormParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inputs = []          # dicts of attributes for input / select / textarea
        self.label_for = set()    # ids that a <label for=...> points at
        self.live_regions = 0
        self.text = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("input", "select", "textarea") and attrs.get("type") not in ("hidden", "submit"):
            self.inputs.append(attrs)
        if tag == "label" and attrs.get("for"):
            self.label_for.add(attrs["for"])
        if attrs.get("role") == "alert" or attrs.get("aria-live") in ("polite", "assertive"):
            self.live_regions += 1

    def handle_data(self, data):
        self.text.append(data)


VALID = {"scholarship_id": 1, "student_no": "Q-1", "name": "Quality Check", "gwa": "1.5",
         "income": "100000", "province": "Pangasinan", "municipality": "Lingayen",
         "essay_score": "80"}


class FormChecks:
    """Mixin: nine checks every application form should pass."""

    def get_html(self):
        raise NotImplementedError

    def submit(self, payload):
        raise NotImplementedError

    def parsed(self):
        parser = _FormParser()
        parser.feed(self.get_html())
        return parser

    def ids(self):
        return {i.get("id") for i in self.parsed().inputs}

    def test_1_every_input_has_a_label(self):
        form = self.parsed()
        unlabeled = [i.get("id") or i.get("name") for i in form.inputs
                     if i.get("id") not in form.label_for and not i.get("aria-label")]
        self.assertEqual(unlabeled, [], "inputs without a label")

    def test_2_collects_student_number(self):
        self.assertIn("student_no", self.ids(), "no student number field")

    def test_3_collects_municipality(self):
        self.assertIn("municipality", self.ids(), "no city / municipality field")

    def test_4_has_document_uploads_for_gwa_and_residency(self):
        files = {i.get("name") or i.get("id") for i in self.parsed().inputs
                 if i.get("type") == "file" and "image" in (i.get("accept") or "")}
        self.assertTrue({"gwa_proof", "residency_proof"} <= files,
                        "no image upload for report card / barangay certificate")

    def test_5_has_live_region_for_messages(self):
        self.assertGreater(self.parsed().live_regions, 0, "errors are not announced")

    def test_6_does_not_use_alert_popups(self):
        self.assertNotIn("alert(", self.get_html(), "uses alert() pop-ups")

    def test_7_asks_for_annual_income_like_the_rules(self):
        text = " ".join(self.parsed().text).lower()
        self.assertIn("annual", text, "income label does not match the annual-income rule")

    def test_8_server_rejects_out_of_range_gwa(self):
        status = self.submit(dict(VALID, gwa="9"))
        self.assertEqual(status, 400, "GWA 9 was not rejected by a server")

    def test_9_server_rejects_missing_name(self):
        status = self.submit(dict(VALID, name=""))
        self.assertEqual(status, 400, "an empty name was not rejected by a server")
