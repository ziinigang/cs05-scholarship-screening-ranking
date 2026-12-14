"""Registration requires an explicit, versioned agreement."""
import unittest

import config
from db import get_connection
from tests.helpers import PASSWORD, login, make_client


class TestPrivacy(unittest.TestCase):
    def setUp(self):
        self.client, tmp, patcher = make_client()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(patcher.close)
        self.conn = get_connection(self.client.application.config["DB_PATH"])
        self.addCleanup(self.conn.close)
        self.account = dict(name="Test Person", email="person@example.test", password=PASSWORD)

    def test_missing_false_nonboolean_and_stale_agreement(self):
        for extra in ({}, {"policy_accepted": False}, {"policy_accepted": 1},
                      {"policy_accepted": "true"}, {"policy_accepted": True, "policy_version": "old"}):
            with self.subTest(extra=extra):
                result = self.client.post("/api/auth/register", json=self.account | extra)
                self.assertEqual(result.status_code, 400)
        self.assertIsNone(self.conn.execute("SELECT id FROM users WHERE email=?",
                                            (self.account["email"],)).fetchone())

    def test_timestamp_and_version_set_by_server(self):
        result = self.client.post("/api/auth/register", json=self.account | {
            "policy_accepted": True, "policy_version": config.POLICY_VERSION,
            "policy_accepted_at": "1999-01-01"})
        self.assertEqual(result.status_code, 201)
        row = self.conn.execute("SELECT * FROM users WHERE email=?", (self.account["email"],)).fetchone()
        self.assertEqual(row["policy_version"], config.POLICY_VERSION)
        self.assertRegex(row["policy_accepted_at"], r"^20\d\d-\d\d-\d\d \d\d:\d\d:\d\d$")

    def test_legacy_account_still_works_without_fabricated_agreement(self):
        email = "applicant01@scholar.test"
        self.assertEqual(login(self.client, email).status_code, 200)
        row = self.conn.execute("SELECT policy_version, policy_accepted_at FROM users WHERE email=?",
                                (email,)).fetchone()
        self.assertEqual(tuple(row), (None, None))

    def test_public_pages_and_unchecked_control(self):
        form = self.client.get("/register").get_data(as_text=True)
        self.assertIn('for="agreement"', form)
        self.assertIn('id="agreement" required', form)
        self.assertNotRegex(form, r'id="agreement"[^>]*checked')
        for path, title in (("/privacy", "Privacy Notice"), ("/terms", "Terms of Use")):
            self.assertIn(f'href="{path}"', form)
            result = self.client.get(path)
            self.assertEqual(result.status_code, 200)
            self.assertIn(f"<h1>{title}</h1>", result.get_data(as_text=True))
            self.assertIn(config.POLICY_VERSION, result.get_data(as_text=True))
