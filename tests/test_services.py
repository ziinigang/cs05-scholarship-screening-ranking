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
from services.email import send_result_email, send_verification_email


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
                         "EMAIL_TEST_MODE": "false", "EMAIL_TEST_RECIPIENT": "",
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


class TestControlledEmail(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "EMAIL_API_KEY": "mock", "EMAIL_FROM": "onboarding@resend.dev",
            "APP_BASE_URL": "http://127.0.0.1:5050", "EMAIL_TEST_MODE": "true",
            "EMAIL_TEST_RECIPIENT": "owner@example.test",
        }))
        self.post = self.enterContext(patch("services.email.requests.post"))
        self.post.return_value = fake_response({"id": "mock-accepted"})

    def send(self, address="owner@example.test"):
        return send_verification_email(address, "dummy-link", 30)

    def test_loopback_origins_send_only_to_configured_address(self):
        for origin in ("http://127.0.0.1:5050", "http://localhost:5050",
                       "https://[::1]:8443", "http://127.0.0.2"):
            with self.subTest(origin=origin), patch.dict(os.environ, {
                "APP_BASE_URL": origin + "/", "EMAIL_TEST_MODE": " TRUE ",
                "EMAIL_TEST_RECIPIENT": " Owner@Example.test ",
            }):
                self.assertEqual(self.send()["mode"], "accepted")
                message = self.post.call_args.kwargs["json"]
                self.assertEqual(message["from"], "onboarding@resend.dev")
                self.assertEqual(message["to"], ["owner@example.test"])
                self.assertIn(origin + "/verify-email#dummy-link", message["html"])

    def test_opt_in_required_even_with_valid_recipient(self):
        del os.environ["EMAIL_TEST_MODE"]
        self.assertEqual(self.send(), {"mode": "simulated"})
        for value in ("", "false", "1", "yes", "true-ish"):
            with patch.dict(os.environ, {"EMAIL_TEST_MODE": value}):
                self.assertEqual(self.send(), {"mode": "simulated"})
        self.post.assert_not_called()

    def test_nonlocal_or_malformed_origins_cannot_enable_test_mail(self):
        for url in ("", "https://portal.example.test", "http://192.168.0.1:5050",
                    "https://127.0.0.1.example.test", "http://localhost.example.test",
                    "https://localhost@example.test", "http://user@localhost",
                    "http://localhost:65536", "http://localhost:0", "http://localhost/path",
                    "http://127.0.0.1?next=example.test", "http://localhost#fragment",
                    "http://local\nhost", "http://0.0.0.0:5050", "ftp://localhost"):
            with self.subTest(url=url), patch.dict(os.environ, {"APP_BASE_URL": url}):
                self.assertEqual(self.send(), {"mode": "simulated"})
        self.post.assert_not_called()

    def test_missing_recipient_multiple_addresses_or_mismatch_never_redirect(self):
        del os.environ["EMAIL_TEST_RECIPIENT"]
        self.assertEqual(self.send(), {"mode": "simulated"})
        for recipient in ("", "bad", "owner@example.test,other@example.test",
                          "other@example.test", "owner+alias@example.test"):
            with patch.dict(os.environ, {"EMAIL_TEST_RECIPIENT": recipient}):
                self.assertEqual(self.send(), {"mode": "simulated"})
                result = send_result_email("owner@example.test", "Program", "approve", "Approved")
                self.assertEqual(result, {"mode": "simulated"})
        self.post.assert_not_called()

    def test_test_mode_requires_exact_sender_and_key(self):
        for override in ({"EMAIL_FROM": "other@resend.dev"}, {"EMAIL_FROM": "office@example.test"},
                         {"EMAIL_FROM": "onboarding@resend.dev.example.test"},
                         {"EMAIL_FROM": ""}, {"EMAIL_API_KEY": ""}):
            with patch.dict(os.environ, override):
                self.assertEqual(self.send(), {"mode": "simulated"})
        with self.assertRaises(EmailServiceError):
            self.send("malformed")
        self.post.assert_not_called()

    def test_fictional_accounts_always_simulate(self):
        for mode, sender in (("true", "onboarding@resend.dev"), ("false", "office@example.test")):
            with patch.dict(os.environ, {"EMAIL_TEST_MODE": mode, "EMAIL_FROM": sender,
                                         "EMAIL_TEST_RECIPIENT": "sample@scholar.test"}):
                self.assertEqual(self.send("sample@SCHOLAR.test"), {"mode": "simulated"})
        self.post.assert_not_called()

    def test_regular_mode_blocks_entire_resend_domain_and_keeps_normal_routing(self):
        os.environ.update(EMAIL_TEST_MODE="false", APP_BASE_URL="https://portal.example.test")
        for sender in ("onboarding@resend.dev", "Other@RESEND.DEV"):
            with patch.dict(os.environ, {"EMAIL_FROM": sender}):
                self.assertEqual(self.send(), {"mode": "simulated"})
        self.post.assert_not_called()
        os.environ["EMAIL_FROM"] = "office@example.test"
        self.assertEqual(self.send("another@example.test")["mode"], "accepted")
        self.assertEqual(self.post.call_args.kwargs["json"]["to"], ["another@example.test"])


if __name__ == "__main__":
    unittest.main()
