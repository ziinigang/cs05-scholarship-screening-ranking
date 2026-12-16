"""Section 9 proof: the engineered application form passes every shared form check."""
import unittest

from tests.form_checks import FormChecks
from tests.helpers import login, make_client


class EngineeredFormTest(FormChecks, unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()
        login(self.client, "applicant01@scholar.test")

    def tearDown(self):
        self.patcher.close()
        self.tmp.cleanup()

    def get_html(self):
        return self.client.get("/apply?scholarship=1").get_data(as_text=True)

    def submit(self, payload):
        return self.client.post("/api/applications", json=payload).status_code


if __name__ == "__main__":
    unittest.main()
