"""External API services with the network replaced by mocks (Zheena)."""
import os
import unittest
from unittest.mock import MagicMock, patch

import requests

from pipeline.exceptions import EmailServiceError, PSGCServiceError
from services import psgc
from services.email import build_message, send_result_email


def fake_response(payload):
    res = MagicMock()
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


class TestEmail(unittest.TestCase):
    def test_message_escapes_html_and_differs_by_status(self):
        subject, body = build_message("<b>Ann</b>", "eligible", 3, 88.5)
        self.assertNotIn("<b>Ann</b>", body)
        self.assertIn("#3", body)
        self.assertNotEqual(subject, build_message("Ann", "ineligible", None, 0)[0])

    @patch.dict(os.environ, {"EMAIL_API_KEY": ""})
    def test_simulated_without_key(self):
        self.assertEqual(send_result_email("a@b.test", "Ann", "eligible", 1, 90)["mode"], "simulated")

    @patch.dict(os.environ, {"EMAIL_API_KEY": "test-key"})
    @patch("services.email.requests.post")
    def test_live_success(self, post):
        post.return_value = fake_response({})
        self.assertEqual(send_result_email("a@b.test", "Ann", "eligible", 1, 90)["mode"], "live")
        self.assertEqual(post.call_args.kwargs["timeout"], 8)

    @patch.dict(os.environ, {"EMAIL_API_KEY": "test-key"})
    @patch("services.email.requests.post", side_effect=requests.ConnectionError("down"))
    def test_live_failure_raises(self, _):
        with self.assertRaises(EmailServiceError):
            send_result_email("a@b.test", "Ann", "eligible", 1, 90)


if __name__ == "__main__":
    unittest.main()
