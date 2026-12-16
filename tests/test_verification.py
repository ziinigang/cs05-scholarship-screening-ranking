"""Email verification and notification tests use only temporary records and mocked mail."""
import hashlib
import os
import re
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

import requests

from db import get_connection
from tests.helpers import PASSWORD, login, make_client
from tests.test_auth_applicant_api import APP
from tests.test_services import fake_response

ACCOUNT = {"name": "New Applicant", "email": "student+new@example.test",
           "password": PASSWORD, "policy_accepted": True}
REGISTER = "/api/auth/register"
VERIFY = "/api/auth/verify-email"
RESEND = "/api/auth/resend-verification"
MAIL = {"EMAIL_API_KEY": "mock", "EMAIL_FROM": "office@example.test",
        "APP_BASE_URL": "https://portal.example.test"}
LOCAL_MAIL = {"EMAIL_API_KEY": "mock", "EMAIL_FROM": "onboarding@resend.dev",
              "APP_BASE_URL": "http://127.0.0.1:5050", "EMAIL_TEST_MODE": "true",
              "EMAIL_TEST_RECIPIENT": ACCOUNT["email"]}


class TestVerification(unittest.TestCase):
    def setUp(self):
        self.client, tmp, patcher = make_client()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(patcher.close)
        self.conn = get_connection(self.client.application.config["DB_PATH"])
        self.addCleanup(self.conn.close)
        self.post = self.enterContext(patch("services.email.requests.post"))
        self.post.return_value = fake_response({"id": "mock-id"})

    def register(self):
        self.enterContext(patch.dict(os.environ, MAIL))
        result = self.client.post(REGISTER, json=ACCOUNT, headers={"Host": "localhost"})
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json["verification"], {"mode": "accepted"})
        self.assertFalse(result.json["email_verified"])
        return result

    def token(self):
        payload = self.post.call_args.kwargs["json"]
        self.assertEqual(payload["to"], [ACCOUNT["email"]])
        return re.search(r'https://portal\.example\.test/verify-email#([\w-]{43})"',
                         payload["html"])[1]

    def row(self):
        return self.conn.execute("SELECT * FROM users WHERE email=?", (ACCOUNT["email"],)).fetchone()

    def test_valid_email_private_digest_and_single_use(self):
        result = self.register()
        token = self.token()
        self.assertNotIn(token, str(result.headers) + result.get_data(as_text=True))
        self.assertNotIn(token, str(tuple(self.row())))
        self.assertEqual(self.row()["verification_token_hash"],
                         hashlib.sha256(token.encode()).hexdigest())
        self.assertGreater(self.row()["verification_expires_at"], time.time())
        self.assertEqual(self.client.post("/api/applications", json=APP).status_code, 403)
        other = self.client.application.test_client()
        self.assertEqual(other.get("/verify-email").status_code, 200)
        self.assertEqual(other.post(VERIFY, json={"token": token}).status_code, 200)
        self.assertEqual(other.get("/api/auth/me").status_code, 401)
        self.assertTrue(self.client.get("/api/auth/me").json["email_verified"])
        self.assertIsNone(self.row()["verification_token_hash"])
        self.assertEqual(self.client.post(VERIFY, json={"token": token}).status_code, 400)
        self.assertEqual(self.client.post(RESEND).status_code, 409)
        self.assertEqual(self.client.post("/api/applications", json=APP).status_code, 201)

    @patch.dict(os.environ, LOCAL_MAIL)
    def test_controlled_registration_confirmation_and_resend_limits(self):
        result = self.client.post(REGISTER, json=ACCOUNT)
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json["verification"], {"mode": "accepted"})
        payload = self.post.call_args.kwargs["json"]
        self.assertEqual(payload["to"], [ACCOUNT["email"]])
        token = re.search(r'http://127\.0\.0\.1:5050/verify-email#([\w-]{43})"', payload["html"])[1]
        self.assertNotIn(token, result.get_data(as_text=True) + str(result.headers))
        self.assertNotIn(token, str(tuple(self.row())))
        self.assertEqual(self.client.post(RESEND).status_code, 429)
        self.assertEqual(self.post.call_count, 1)
        self.assertEqual(self.client.post(VERIFY, json={"token": token}).status_code, 200)
        self.assertEqual(self.client.post(VERIFY, json={"token": token}).status_code, 400)

    def test_controlled_result_email_is_deduplicated_and_delivery_unconfirmed(self):
        url = self.notice_target()
        with patch.dict(os.environ, LOCAL_MAIL):
            first = self.client.post(url)
            self.assertEqual(first.json["email"], {"mode": "accepted"})
            self.assertTrue(self.client.post(url).json["already_notified"])
        self.assertEqual(self.post.call_count, 1)
        payload = self.post.call_args.kwargs["json"]
        self.assertEqual(payload["to"], [ACCOUNT["email"]])
        self.assertIn("http://127.0.0.1:5050/applicant-dashboard", payload["html"])

    def test_invalid_addresses(self):
        for email in ("a@b", "a..b@x.test", "a@.x.test", "a@b-.test", "a,b@c.test", "a@b..test",
                      "a@@c.test", "<a@b.test>", "a b@c.test", "a" * 65 + "@x.test", None):
            with self.subTest(email=email):
                self.assertEqual(self.client.post(REGISTER, json=ACCOUNT | {"email": email}).status_code, 400)
        self.post.assert_not_called()

    def test_malformed_wrong_and_expired_links(self):
        self.register()
        self.conn.execute("UPDATE users SET verification_expires_at=0 WHERE id=?", (self.row()["id"],))
        self.conn.commit()
        for token in (None, 42, {}, "wrong", "a" * 43, self.token()):
            result = self.client.post(VERIFY, json={"token": token})
            self.assertEqual(result.status_code, 400)
            self.assertNotIn(self.token(), result.get_data(as_text=True))
        self.assertIsNone(self.row()["email_verified_at"])

    def test_rotation_cooldown_and_hourly_limit(self):
        self.register()
        first = self.token()
        limited = self.client.post(RESEND)
        self.assertEqual(limited.status_code, 429)
        self.assertGreater(int(limited.headers["Retry-After"]), 0)
        for _ in range(4):
            self.advance_minute()
            self.assertEqual(self.client.post(RESEND).json["mode"], "accepted")
        self.advance_minute()
        self.assertEqual(self.client.post(RESEND).status_code, 429)
        self.assertEqual(self.post.call_count, 5)
        self.assertEqual(self.client.post(VERIFY, json={"token": first}).status_code, 400)
        self.assertEqual(self.client.post(VERIFY, json={"token": self.token()}).status_code, 200)

    def advance_minute(self):
        self.conn.execute("UPDATE users SET verification_sent_at=verification_sent_at-61"
                          " WHERE id=?", (self.row()["id"],))
        self.conn.commit()

    def test_simulation_and_provider_failure_preserve_login(self):
        result = self.client.post(REGISTER, json=ACCOUNT)
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json["verification"], {"mode": "simulated"})
        self.post.assert_not_called()
        self.advance_minute()
        self.post.side_effect = requests.Timeout("internal diagnostic")
        with patch.dict(os.environ, MAIL):
            self.assertEqual(self.client.post(RESEND).json, {"mode": "failed"})
        self.assertFalse(self.client.get("/api/auth/me").json["email_verified"])

    def test_legacy_account_can_read_and_verify_but_cannot_submit(self):
        self.assertEqual(self.client.post(RESEND).status_code, 401)
        login(self.client, "coordinator01@scholar.test")
        self.assertEqual(self.client.post(RESEND).status_code, 403)
        self.conn.execute("UPDATE users SET email_verified_at=NULL, email=? WHERE email=?",
                          (ACCOUNT["email"], "applicant02@scholar.test"))
        self.conn.commit()
        self.assertEqual(login(self.client, ACCOUNT["email"]).status_code, 200)
        before = self.client.get("/api/my-applications").json["applications"]
        self.assertTrue(before)
        self.assertEqual(self.client.post("/api/applications", json=APP).status_code, 403)
        with patch.dict(os.environ, MAIL):
            self.assertEqual(self.client.post(RESEND).json["mode"], "accepted")
        self.assertEqual(self.client.post(VERIFY, json={"token": self.token()}).status_code, 200)
        self.assertEqual(before, self.client.get("/api/my-applications").json["applications"])

    def notice_target(self, verified=True):
        self.register()
        token = self.token()
        if verified:
            self.client.post(VERIFY, json={"token": token})
        user_id = self.row()["id"]
        app_id = self.conn.execute(
            "INSERT INTO applications (user_id, student_no, name, gwa, income, province, municipality)"
            " VALUES (?, 'NOTICE', 'Sample Person', 1.5, 500, 'Pangasinan', 'Agno')",
            (user_id,)).lastrowid
        self.conn.commit()
        login(self.client, "committee01@scholar.test")
        self.assertEqual(self.client.post("/api/evaluations", json={"application_id": app_id,
                                                                   "decision": "hold"}).status_code, 201)
        login(self.client, "coordinator01@scholar.test")
        self.post.reset_mock()
        return f"/api/applications/{app_id}/notify"

    def test_unverified_gets_in_system_only(self):
        url = self.notice_target(False)
        self.assertEqual(self.client.post(url).json["email"]["mode"], "unverified")
        self.post.assert_not_called()
        login(self.client, ACCOUNT["email"])
        self.assertEqual(len(self.client.get("/api/my-notifications").json["notifications"]), 1)

    def test_failure_stored_without_duplicate_or_provider_detail(self):
        url = self.notice_target()
        self.post.side_effect = requests.Timeout("internal diagnostic")
        for status in (201, 200):
            result = self.client.post(url)
            self.assertEqual(result.status_code, status)
            self.assertEqual(result.json["email"], {"mode": "failed"})
        self.assertEqual(self.post.call_count, 1)

    def test_concurrent_notification_sends_once(self):
        url = self.notice_target()
        barrier = Barrier(2)

        def notify(_):
            client = self.client.application.test_client()
            login(client, "coordinator01@scholar.test")
            barrier.wait(timeout=10)
            return client.post(url).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(notify, range(2))), [200, 201])
        self.assertEqual(self.post.call_count, 1)
        data = self.post.call_args.kwargs["json"]
        self.assertEqual(data["to"], [ACCOUNT["email"]])
        self.assertIn("Pending", data["html"])
        self.assertNotIn("Sample Person", data["html"])
        row = self.conn.execute("SELECT email_status, email_provider_id FROM notifications"
                                " WHERE user_id=?", (self.row()["id"],)).fetchone()
        self.assertEqual(tuple(row), ("accepted", "mock-id"))
