"""Application status monitoring, waitlist and slot limits, ranking export, email copy."""
import unittest
from unittest.mock import patch

from models.status import (APPROVED, PENDING, REJECTED, TRACKING_STATUSES, UNDER_REVIEW,
                           WAITLISTED, tracking_status)
from pipeline.exceptions import EmailServiceError
from tests.helpers import login, make_client


class TestTrackingStatus(unittest.TestCase):
    def test_all_five_statuses(self):
        self.assertEqual(tracking_status("pending", None), PENDING)
        self.assertEqual(tracking_status("eligible", None), UNDER_REVIEW)
        self.assertEqual(tracking_status("ineligible", None), UNDER_REVIEW)
        self.assertEqual(tracking_status("eligible", "hold"), UNDER_REVIEW)
        self.assertEqual(tracking_status("eligible", "approve"), APPROVED)
        self.assertEqual(tracking_status("ineligible", "reject"), REJECTED)
        self.assertEqual(tracking_status("eligible", "waitlist"), WAITLISTED)
        self.assertEqual(len(TRACKING_STATUSES), 5)


class TestSlotsAndWaitlist(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()
        login(self.client, "committee01@scholar.test")

    def tearDown(self):
        self.patcher.close()
        self.tmp.cleanup()

    def full_program(self):
        programs = self.client.get("/api/scholarships").get_json()["scholarships"]
        return next(s for s in programs if s["status"] == "Full Slots")

    def test_rankings_show_slot_zone_and_program(self):
        data = self.client.get("/api/rankings?scholarship_id=1").get_json()
        self.assertEqual(data["scholarship"]["id"], 1)
        zones = {r["slot_zone"] for r in data["rankings"]}
        self.assertTrue(zones <= {"Within slots", "Waitlist zone"})
        self.assertEqual(self.client.get("/api/rankings?scholarship_id=999").status_code, 404)

    def test_cannot_approve_when_slots_are_full_409(self):
        program = self.full_program()
        ranked = self.client.get(
            f"/api/rankings?scholarship_id={program['id']}").get_json()["rankings"]
        not_approved = [r for r in ranked if r["decision"] != "approve"]
        if not not_approved:
            self.skipTest("every ranked applicant of the full program is approved")
        target = not_approved[0]["id"]
        r = self.client.post("/api/evaluations", json={"application_id": target,
                                                       "decision": "approve"})
        self.assertEqual(r.status_code, 409)
        self.assertIn("slots", r.get_json()["error"])
        ok = self.client.post("/api/evaluations", json={"application_id": target,
                                                        "decision": "waitlist"})
        self.assertEqual(ok.status_code, 201)
        self.assertEqual(ok.get_json()["tracking_status"], WAITLISTED)

    def test_ineligible_cannot_be_waitlisted_409(self):
        ineligible = self.client.get(
            "/api/applications?status=ineligible").get_json()["applications"][0]["id"]
        r = self.client.post("/api/evaluations", json={"application_id": ineligible,
                                                       "decision": "waitlist"})
        self.assertEqual(r.status_code, 409)

    def test_applications_list_has_tracking_status(self):
        apps = self.client.get("/api/applications?scholarship_id=1").get_json()["applications"]
        self.assertTrue(apps and all(a["scholarship_id"] == 1 for a in apps))
        self.assertTrue({a["tracking_status"] for a in apps} <= set(TRACKING_STATUSES))

    def test_export_csv_report(self):
        r = self.client.get("/api/rankings/export?scholarship_id=1")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, "text/csv")
        lines = r.get_data(as_text=True).strip().splitlines()
        self.assertTrue(lines[0].startswith("scholarship,rank,student_no"))
        self.assertGreater(len(lines), 1)

    def test_applicant_cannot_export_403(self):
        self.client.post("/api/auth/logout")
        login(self.client, "applicant02@scholar.test")
        self.assertEqual(self.client.get("/api/rankings/export").status_code, 403)


class TestApplicantMonitoring(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()

    def tearDown(self):
        self.patcher.close()
        self.tmp.cleanup()

    def test_seeded_applicant_sees_decision_and_documents(self):
        login(self.client, "applicant02@scholar.test")
        mine = self.client.get("/api/my-applications").get_json()["applications"]
        self.assertGreaterEqual(len(mine), 2)                 # applied to two programs
        statuses = {m["tracking_status"] for m in mine}
        self.assertIn(PENDING, statuses)                      # second program owes a document
        self.assertTrue(statuses - {PENDING})                 # first one was screened/decided
        self.assertTrue(all(m["scholarship_title"] for m in mine))

    def test_notify_still_works_when_email_api_fails(self):
        login(self.client, "committee01@scholar.test")
        apps = self.client.get("/api/applications").get_json()["applications"]
        target = next(a for a in apps if a["user_id"] and a["status"] == "ineligible")
        fresh = "hold" if target["decision"] != "hold" else "reject"   # a decision not yet sent
        self.client.post("/api/evaluations", json={"application_id": target["id"],
                                                   "decision": fresh})
        self.client.post("/api/auth/logout")
        login(self.client, "coordinator01@scholar.test")
        with patch("routes.evaluation_routes.send_result_email",
                   side_effect=EmailServiceError("down")):
            r = self.client.post(f"/api/applications/{target['id']}/notify")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["email"]["mode"], "failed")

    def test_notify_reports_simulated_email(self):
        login(self.client, "committee01@scholar.test")
        apps = self.client.get("/api/applications").get_json()["applications"]
        target = next(a for a in apps if a["user_id"] and a["status"] == "ineligible")
        fresh = "hold" if target["decision"] != "hold" else "reject"   # a decision not yet sent
        self.client.post("/api/evaluations", json={"application_id": target["id"],
                                                   "decision": fresh})
        self.client.post("/api/auth/logout")
        login(self.client, "coordinator01@scholar.test")
        with patch.dict("os.environ", {"EMAIL_API_KEY": ""}):
            r = self.client.post(f"/api/applications/{target['id']}/notify")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["email"]["mode"], "simulated")


class TestPages(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()

    def tearDown(self):
        self.patcher.close()
        self.tmp.cleanup()

    def test_public_pages_render(self):
        for path in ("/", "/scholarships", "/scholarships/1", "/login", "/register",
                     "/architecture", "/compare"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_app_pages_redirect_when_signed_out(self):
        r = self.client.get("/dashboard")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login", r.headers["Location"])

    def test_app_pages_redirect_wrong_role_home(self):
        login(self.client, "applicant02@scholar.test")
        r = self.client.get("/manage-scholarships")
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith("/applicant-dashboard"))
        self.assertEqual(self.client.get("/apply").status_code, 200)

    def test_unknown_page_html_404_and_api_json_404(self):
        self.assertIn(b"<html", self.client.get("/no-such-page").data)
        self.assertEqual(self.client.get("/api/nope").get_json(), {"error": "Not found"})


if __name__ == "__main__":
    unittest.main()
