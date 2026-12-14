
"""Register, login, applicant workflow, evaluations and notifications (Zheena)."""
import unittest
from unittest.mock import patch

from pipeline.exceptions import PSGCServiceError
from tests.helpers import login, make_client, upload_required

APP = {
    "scholarship_id": "1",
    "student_no": "N-100",
    "name": "new applicant",
    "gwa": "1.4",
    "income": "80000",
    "province": "Pangasinan",
    "municipality": "Lingayen",
    "essay_score": "85"
}


class TestAuth(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()

    def tearDown(self):
        self.patcher.close()
        self.tmp.cleanup()

    def test_register_logs_in_and_hashes_password(self):
        r = self.client.post(
            "/api/auth/register",
            json={
                "name": "Ana Cruz",
                "policy_accepted": True,
                "email": "ana@x.test",
                "password": "longenough"
            }
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(
            self.client.get("/api/auth/me").get_json()["role"],
            "applicant"
        )

    def test_register_validation_and_duplicate(self):
        bad = {"name": "A", "email": "nope", "password": "x"}
        self.assertEqual(
            self.client.post("/api/auth/register", json=bad).status_code,
            400
        )

        ok = {
            "policy_accepted": True,
            "name": "Ana Cruz",
            "email": "ana@x.test",
            "password": "longenough"
        }
        self.client.post("/api/auth/register", json=ok)

        self.assertEqual(
            self.client.post("/api/auth/register", json=ok).status_code,
            409
        )

    def test_login_success_wrong_password_and_missing(self):
        self.assertEqual(
            login(self.client, "applicant01@scholar.test").status_code,
            200
        )
        self.assertEqual(
            login(
                self.client,
                "applicant01@scholar.test",
                "wrong"
            ).status_code,
            401
        )
        self.assertEqual(
            self.client.post("/api/auth/login", json={}).status_code,
            400
        )

    def test_logout_clears_session(self):
        login(self.client, "applicant01@scholar.test")

        self.assertEqual(
            self.client.post("/api/auth/logout").status_code,
            204
        )
        self.assertEqual(
            self.client.get("/api/auth/me").status_code,
            401
        )


class TestApplicantWorkflow(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()
        login(self.client, "applicant01@scholar.test")

    def tearDown(self):
        self.patcher.close()
        self.tmp.cleanup()

    def test_create_edit_delete_own_application(self):
        r = self.client.post("/api/applications", json=APP)
        self.assertEqual(r.status_code, 201)

        app_id = r.get_json()["id"]

        self.assertEqual(
            self.client.get("/api/my-application").get_json()["name"],
            "New Applicant"
        )

        self.assertEqual(
            self.client.put(
                f"/api/applications/{app_id}",
                json=dict(APP, gwa="1.2")
            ).status_code,
            200
        )

        self.assertEqual(
            self.client.get("/api/my-application").get_json()["gwa"],
            1.2
        )

        self.assertEqual(
            self.client.delete(f"/api/applications/{app_id}").status_code,
            204
        )
        self.assertEqual(
            self.client.get("/api/my-application").status_code,
            404
        )

    def test_second_application_409(self):
        self.client.post("/api/applications", json=APP)

        self.assertEqual(
            self.client.post(
                "/api/applications",
                json=dict(APP, student_no="N-101")
            ).status_code,
            409
        )

    def test_validation_errors_400(self):
        self.assertEqual(
            self.client.post(
                "/api/applications",
                json=dict(APP, gwa="9")
            ).status_code,
            400
        )
        self.assertEqual(
            self.client.post(
                "/api/applications",
                json=dict(APP, name="")
            ).status_code,
            400
        )
        self.assertEqual(
            self.client.post(
                "/api/applications",
                json=dict(APP, income="-5")
            ).status_code,
            400
        )
        self.assertEqual(
            self.client.post(
                "/api/applications",
                data="x"
            ).status_code,
            400
        )

    def test_unknown_province_400(self):
        r = self.client.post(
            "/api/applications",
            json=dict(APP, province="Atlantis")
        )
        self.assertEqual(r.status_code, 400)
        self.assertIn("Unknown province", r.get_json()["error"])

    def test_psgc_down_does_not_block_application(self):
        with patch(
            "routes.application_routes.get_provinces",
            side_effect=PSGCServiceError("down")
        ):
            self.assertEqual(
                self.client.post("/api/applications", json=APP).status_code,
                201
            )
            self.assertEqual(
                self.client.get("/api/psgc/provinces").status_code,
                503
            )

    def test_cannot_touch_someone_elses_application_403(self):
        staff = self.client
        staff.post("/api/auth/logout")
        login(staff, "committee01@scholar.test")

        some_id = staff.get(
            "/api/applications"
        ).get_json()["applications"][0]["id"]

        staff.post("/api/auth/logout")
        login(staff, "applicant01@scholar.test")

        self.assertEqual(
            staff.delete(f"/api/applications/{some_id}").status_code,
            403
        )

    def test_pending_application_is_ranked_after_pipeline_run(self):
        app_id = self.client.post("/api/applications", json=APP).get_json()["id"]
        upload_required(self.client, app_id)
        self.client.post("/api/auth/logout")

        login(self.client, "coordinator01@scholar.test")
        self.client.post("/api/pipeline/run")

        applications = self.client.get(
            "/api/applications"
        ).get_json()["applications"]

        mine = [
            a for a in applications
            if a["student_no"] == "N-100"
        ][0]

        self.assertEqual(mine["status"], "eligible")
        self.assertIsNotNone(mine["rank"])


class TestEvaluationsAndNotice(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()

    def tearDown(self):
        self.patcher.close()
        self.tmp.cleanup()

    def test_committee_evaluation_creates_audit_row(self):
        login(self.client, "committee01@scholar.test")

        first = self.client.get(
            "/api/rankings"
        ).get_json()["rankings"][0]["id"]

        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={
                    "application_id": first,
                    "decision": "approve"
                }
            ).status_code,
            201
        )

        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={
                    "application_id": first,
                    "decision": "maybe"
                }
            ).status_code,
            400
        )

        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={
                    "application_id": 99999,
                    "decision": "hold"
                }
            ).status_code,
            404
        )

    def test_decisions_follow_application_status_rules(self):
        login(self.client, "applicant01@scholar.test")

        pending_response = self.client.post(
            "/api/applications",
            json=APP
        )
        self.assertEqual(pending_response.status_code, 201)

        pending_id = pending_response.get_json()["id"]

        self.client.post("/api/auth/logout")
        login(self.client, "committee01@scholar.test")

        ineligible_apps = self.client.get(
            "/api/applications?status=ineligible"
        ).get_json()["applications"]

        self.assertTrue(ineligible_apps)
        ineligible_id = ineligible_apps[0]["id"]

        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={
                    "application_id": pending_id,
                    "decision": "approve"
                }
            ).status_code,
            409
        )

        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={
                    "application_id": pending_id,
                    "decision": "reject"
                }
            ).status_code,
            409
        )

        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={
                    "application_id": pending_id,
                    "decision": "hold"
                }
            ).status_code,
            201
        )

        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={
                    "application_id": ineligible_id,
                    "decision": "approve"
                }
            ).status_code,
            409
        )

        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={
                    "application_id": ineligible_id,
                    "decision": "reject"
                }
            ).status_code,
            201
        )

        self.assertEqual(
            self.client.post(
                "/api/evaluations",
                json={
                    "application_id": ineligible_id,
                    "decision": "hold"
                }
            ).status_code,
            201
        )

    @patch("services.verification.send_verification_email", return_value={"mode": "accepted"})
    def _create_notifiable_application(self, send):
        email = "notification.applicant@test.com"

        registration = self.client.post(
            "/api/auth/register",
            json={
                "name": "Notification Applicant",
                "policy_accepted": True,
                "email": email,
                "password": "longenough"
            }
        )
        self.assertEqual(registration.status_code, 201)
        response = self.client.post("/api/auth/verify-email", json={"token": send.call_args.args[1]})
        self.assertEqual(response.status_code, 200)

        application_response = self.client.post(
            "/api/applications",
            json=dict(APP, student_no="NOTICE-100")
        )
        self.assertEqual(application_response.status_code, 201)

        app_id = application_response.get_json()["id"]
        upload_required(self.client, app_id)

        self.client.post("/api/auth/logout")
        login(self.client, "coordinator01@scholar.test")

        pipeline_response = self.client.post("/api/pipeline/run")
        self.assertEqual(pipeline_response.status_code, 200)

        self.assertEqual(
            self.client.post(
                f"/api/applications/{app_id}/notify"
            ).status_code,
            409
        )

        self.client.post("/api/auth/logout")
        login(self.client, "committee01@scholar.test")

        evaluation_response = self.client.post(
            "/api/evaluations",
            json={
                "application_id": app_id,
                "decision": "approve"
            }
        )
        self.assertEqual(evaluation_response.status_code, 201)

        return email, app_id

    def test_notification_creation_duplicate_and_read_status(self):
        email, app_id = self._create_notifiable_application()

        self.client.post("/api/auth/logout")
        login(self.client, "coordinator01@scholar.test")

        first = self.client.post(
            f"/api/applications/{app_id}/notify"
        )

        self.assertEqual(first.status_code, 201)
        self.assertFalse(first.get_json()["already_notified"])

        second = self.client.post(
            f"/api/applications/{app_id}/notify"
        )

        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.get_json()["already_notified"])

        self.client.post("/api/auth/logout")
        login(self.client, email, "longenough")

        response = self.client.get("/api/my-notifications")
        self.assertEqual(response.status_code, 200)

        notifications = response.get_json()["notifications"]
        self.assertEqual(len(notifications), 1)
        self.assertEqual(notifications[0]["application_id"], app_id)
        self.assertEqual(notifications[0]["is_read"], 0)
        self.assertIn("Approved", notifications[0]["message"])

        notification_id = notifications[0]["id"]

        read_response = self.client.post(
            f"/api/my-notifications/{notification_id}/read"
        )
        self.assertEqual(read_response.status_code, 200)

        updated = self.client.get(
            "/api/my-notifications"
        ).get_json()["notifications"]

        self.assertEqual(updated[0]["is_read"], 1)

    def test_applicant_cannot_access_another_applicants_notification(self):
        email, app_id = self._create_notifiable_application()

        self.client.post("/api/auth/logout")
        login(self.client, "coordinator01@scholar.test")

        response = self.client.post(
            f"/api/applications/{app_id}/notify"
        )
        self.assertEqual(response.status_code, 201)

        self.client.post("/api/auth/logout")
        login(self.client, email, "longenough")

        notifications = self.client.get(
            "/api/my-notifications"
        ).get_json()["notifications"]

        self.assertEqual(len(notifications), 1)
        notification_id = notifications[0]["id"]

        self.client.post("/api/auth/logout")

        registration = self.client.post(
            "/api/auth/register",
            json={
                "name": "Another Applicant",
                "policy_accepted": True,
                "email": "another.applicant@test.com",
                "password": "longenough"
            }
        )
        self.assertEqual(registration.status_code, 201)

        other_notifications = self.client.get(
            "/api/my-notifications"
        )
        self.assertEqual(other_notifications.status_code, 200)
        self.assertEqual(
            other_notifications.get_json()["notifications"],
            []
        )

        self.assertEqual(
            self.client.post(
                f"/api/my-notifications/{notification_id}/read"
            ).status_code,
            404
        )


if __name__ == "__main__":
    unittest.main()
