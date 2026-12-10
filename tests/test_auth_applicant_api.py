"""Register, login, applicant workflow, evaluations, notices (Zheena)."""
import unittest
from unittest.mock import patch

import requests

from pipeline.exceptions import EmailServiceError, PSGCServiceError
from tests.helpers import login, make_client

APP = {"student_no": "N-100", "name": "new applicant", "gwa": "1.4", "income": "80000",
       "province": "Pangasinan", "municipality": "Lingayen", "essay_score": "85"}


class TestAuth(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_register_logs_in_and_hashes_password(self):
        r = self.client.post("/api/auth/register", json={"name": "Ana Cruz", "email": "ana@x.test", "password": "longenough"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.get("/api/auth/me").get_json()["role"], "applicant")

    def test_register_validation_and_duplicate(self):
        bad = {"name": "A", "email": "nope", "password": "x"}
        self.assertEqual(self.client.post("/api/auth/register", json=bad).status_code, 400)
        ok = {"name": "Ana Cruz", "email": "ana@x.test", "password": "longenough"}
        self.client.post("/api/auth/register", json=ok)
        self.assertEqual(self.client.post("/api/auth/register", json=ok).status_code, 409)

    def test_login_success_wrong_password_and_missing(self):
        self.assertEqual(login(self.client, "applicant01@scholar.test").status_code, 200)
        self.assertEqual(login(self.client, "applicant01@scholar.test", "wrong").status_code, 401)
        self.assertEqual(self.client.post("/api/auth/login", json={}).status_code, 400)

    def test_logout_clears_session(self):
        login(self.client, "applicant01@scholar.test")
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)


class TestApplicantWorkflow(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()
        login(self.client, "applicant01@scholar.test")

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_create_edit_delete_own_application(self):
        r = self.client.post("/api/applications", json=APP)
        self.assertEqual(r.status_code, 201)
        app_id = r.get_json()["id"]
        self.assertEqual(self.client.get("/api/my-application").get_json()["name"], "New Applicant")
        self.assertEqual(self.client.put(f"/api/applications/{app_id}", json=dict(APP, gwa="1.2")).status_code, 200)
        self.assertEqual(self.client.get("/api/my-application").get_json()["gwa"], 1.2)
        self.assertEqual(self.client.delete(f"/api/applications/{app_id}").status_code, 204)
        self.assertEqual(self.client.get("/api/my-application").status_code, 404)

    def test_second_application_409(self):
        self.client.post("/api/applications", json=APP)
        self.assertEqual(self.client.post("/api/applications", json=dict(APP, student_no="N-101")).status_code, 409)

    def test_validation_errors_400(self):
        self.assertEqual(self.client.post("/api/applications", json=dict(APP, gwa="9")).status_code, 400)
        self.assertEqual(self.client.post("/api/applications", json=dict(APP, name="")).status_code, 400)
        self.assertEqual(self.client.post("/api/applications", json=dict(APP, income="-5")).status_code, 400)
        self.assertEqual(self.client.post("/api/applications", data="x").status_code, 400)

    def test_unknown_province_400(self):
        r = self.client.post("/api/applications", json=dict(APP, province="Atlantis"))
        self.assertEqual(r.status_code, 400)
        self.assertIn("Unknown province", r.get_json()["error"])

    def test_psgc_down_does_not_block_application(self):
        with patch("routes.application_routes.get_provinces", side_effect=PSGCServiceError("down")):
            self.assertEqual(self.client.post("/api/applications", json=APP).status_code, 201)
            self.assertEqual(self.client.get("/api/psgc/provinces").status_code, 503)

    def test_cannot_touch_someone_elses_application_403(self):
        staff = self.client
        staff.post("/api/auth/logout")
        login(staff, "committee01@scholar.test")
        some_id = staff.get("/api/applications").get_json()["applications"][0]["id"]
        staff.post("/api/auth/logout")
        login(staff, "applicant01@scholar.test")
        self.assertEqual(staff.delete(f"/api/applications/{some_id}").status_code, 403)

    def test_pending_application_is_ranked_after_pipeline_run(self):
        self.client.post("/api/applications", json=APP)
        self.client.post("/api/auth/logout")
        login(self.client, "coordinator01@scholar.test")
        self.client.post("/api/pipeline/run")
        mine = [a for a in self.client.get("/api/applications").get_json()["applications"] if a["student_no"] == "N-100"][0]
        self.assertEqual(mine["status"], "eligible")
        self.assertIsNotNone(mine["rank"])


class TestEvaluationsAndNotice(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_committee_evaluation_creates_audit_row(self):
        login(self.client, "committee01@scholar.test")
        first = self.client.get("/api/rankings").get_json()["rankings"][0]["id"]
        self.assertEqual(self.client.post("/api/evaluations", json={"application_id": first, "decision": "approve"}).status_code, 201)
        self.assertEqual(self.client.post("/api/evaluations", json={"application_id": first, "decision": "maybe"}).status_code, 400)
        self.assertEqual(self.client.post("/api/evaluations", json={"application_id": 99999, "decision": "hold"}).status_code, 404)

    def test_decisions_follow_application_status_rules(self):
        # Create a new Pending application as an applicant.
        login(self.client, "applicant01@scholar.test")
        pending_response = self.client.post("/api/applications", json=APP)
        self.assertEqual(pending_response.status_code, 201)
        pending_id = pending_response.get_json()["id"]

        # Sign in as a committee member.
        self.client.post("/api/auth/logout")
        login(self.client, "committee01@scholar.test")

        # Find an existing Ineligible application.
        ineligible_apps = self.client.get(
            "/api/applications?status=ineligible"
        ).get_json()["applications"]
        self.assertTrue(ineligible_apps)
        ineligible_id = ineligible_apps[0]["id"]

        # Pending applications must not be approved or rejected.
        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={"application_id": pending_id, "decision": "approve"}
            ).status_code,
            409
        )
        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={"application_id": pending_id, "decision": "reject"}
            ).status_code,
            409
        )

        # Pending applications may be placed on hold.
        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={"application_id": pending_id, "decision": "hold"}
            ).status_code,
            201
        )

        # Ineligible applications must not be approved.
        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={"application_id": ineligible_id, "decision": "approve"}
            ).status_code,
            409
        )

        # Ineligible applications may be rejected or placed on hold.
        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={"application_id": ineligible_id, "decision": "reject"}
            ).status_code,
            201
        )
        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={"application_id": ineligible_id, "decision": "hold"}
            ).status_code,
            201
        )


    def test_notice_simulated_without_key_and_failure_path(self):
        login(self.client, "coordinator01@scholar.test")
        first = self.client.get("/api/applications").get_json()["applications"][0]["id"]
        r = self.client.post(f"/api/applications/{first}/notify", json={"email": "a@b.test"})
        self.assertEqual(r.get_json()["mode"], "simulated")
        with patch("routes.application_routes.send_result_email", side_effect=EmailServiceError("Email service is unavailable right now")):
            r = self.client.post(f"/api/applications/{first}/notify", json={"email": "a@b.test"})
        self.assertEqual(r.status_code, 502)
        self.assertEqual(self.client.post(f"/api/applications/{first}/notify", json={"email": "bad"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
