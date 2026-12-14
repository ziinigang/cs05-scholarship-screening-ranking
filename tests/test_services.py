"""External API services with the network replaced by mocks (Zheena)."""
import os
import unittest
from unittest.mock import MagicMock, patch

import requests

from pipeline.exceptions import EmailServiceError, PSGCServiceError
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
        psgc._cache.update(at=0.0, data=None)

    @patch("services.psgc.requests.get")
    def test_returns_sorted_unique_names_and_caches(self, get):
        get.return_value = fake_response([{"name": "Tarlac"}, {"name": "Abra"}, {"name": "Abra"}])
        self.assertEqual(psgc.get_provinces(), ["Abra", "Tarlac"])
        psgc.get_provinces()
        self.assertEqual(get.call_count, 1)     # second call came from the cache

    @patch("services.psgc.requests.get", side_effect=requests.Timeout("slow"))
    def test_timeout_becomes_service_error(self, _):
        with self.assertRaises(PSGCServiceError):
            psgc.get_provinces()

    @patch("services.psgc.requests.get")
    def test_bad_payload_becomes_service_error(self, get):
        get.return_value = fake_response({"unexpected": True})
        with self.assertRaises(PSGCServiceError):
            psgc.get_provinces()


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
