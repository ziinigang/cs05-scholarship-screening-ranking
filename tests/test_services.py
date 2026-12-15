"""External API services with the network replaced by mocks (Zheena)."""
import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

import requests

from pipeline.exceptions import EmailServiceError, PSGCServiceError
from scripts.refresh_psgc import refresh
from services import psgc
from services.email import send_result_email


def fake_response(payload):
    res = MagicMock()
    res.status_code = 200
    res.json.return_value = payload
    res.raise_for_status.return_value = None
    return res


class TestPSGC(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.snapshot = Path(directory) / "release.json"
        self.snapshot.write_bytes(psgc.SNAPSHOT.read_bytes())

    @patch("scripts.refresh_psgc.requests.get")
    def test_complete_local_cache_and_provinces(self, get):
        first = psgc.get_directory()
        self.assertIs(first, psgc.get_directory())
        names = psgc.get_provinces()
        self.assertEqual(len(set(names)), 82)
        self.assertEqual(names, sorted(names))
        get.assert_not_called()

    @patch("scripts.refresh_psgc.requests.get", side_effect=requests.Timeout("slow"))
    def test_timeout_keeps_durable_fallback(self, get):
        with self.assertRaises(PSGCServiceError):
            refresh(self.snapshot)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args.kwargs["timeout"], (5, 20))
        self.assertEqual(len(psgc.verified(self.snapshot.read_bytes()).places), 1742)

    @patch("scripts.refresh_psgc.requests.get")
    def test_malformed_incomplete_and_http_errors_leave_file_unchanged(self, get):
        before = self.snapshot.read_bytes()
        for bad in (b"invalid", b"[]", before[:120]):
            get.return_value.content = bad
            with self.assertRaises(PSGCServiceError):
                refresh(self.snapshot)
            self.assertEqual(self.snapshot.read_bytes(), before)
        get.return_value.raise_for_status.side_effect = requests.HTTPError()
        with self.assertRaises(PSGCServiceError):
            refresh(self.snapshot)
        self.assertEqual(self.snapshot.read_bytes(), before)
        with self.assertRaises(ValueError):
            psgc.Directory(psgc.get_directory().places[:-1])


@patch.dict(os.environ, {"EMAIL_API_KEY": "mock", "EMAIL_FROM": "office@example.test",
                         "APP_BASE_URL": "https://portal.example.test"})
@patch("services.email.requests.post")
class TestEmail(unittest.TestCase):
    def result(self):
        return send_result_email("a@b.test", "<b>Program</b>", "hold", "Under Review")

    def test_minimal_message_escapes_html_and_includes_status(self, post):
        post.return_value = fake_response({"id": "mock-result"})
        self.result()
        body = post.call_args.kwargs["json"]["html"]
        self.assertIn("&lt;b&gt;Program&lt;/b&gt;", body)
        self.assertIn("On Hold", body)
        self.assertIn("Under Review", body)
        self.assertIn("https://portal.example.test/applicant-dashboard", body)
        self.assertNotIn("score", body.lower())

    def test_simulation_when_configuration_incomplete_or_unsafe(self, post):
        for override in ({"EMAIL_API_KEY": ""}, {"EMAIL_FROM": ""}, {"EMAIL_FROM": "invalid"},
                         {"EMAIL_FROM": "onboarding@resend.dev"}, {"APP_BASE_URL": ""},
                         {"APP_BASE_URL": "http://external.example.test"},
                         {"APP_BASE_URL": "https://user@example.test/path"}):
            with patch.dict(os.environ, override):
                self.assertEqual(self.result()["mode"], "simulated")
        post.assert_not_called()

    def test_provider_acceptance_requires_id(self, post):
        post.return_value = fake_response({"id": "mock-id"})
        self.assertEqual(self.result(), {"mode": "accepted", "provider_id": "mock-id"})
        self.assertEqual(post.call_args.kwargs["timeout"], 8)
        self.assertFalse(post.call_args.kwargs["allow_redirects"])
        for data in ({}, {"id": ""}, None):
            post.return_value = fake_response(data)
            with self.assertRaises(EmailServiceError):
                self.result()

    def test_provider_failure_raises(self, post):
        post.side_effect = requests.ConnectionError("down")
        with self.assertRaises(EmailServiceError):
            self.result()


if __name__ == "__main__":
    unittest.main()
