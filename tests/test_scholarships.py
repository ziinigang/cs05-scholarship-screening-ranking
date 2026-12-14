"""Multiple scholarship management: model rules, coordinator CRUD, public listing, apply rules."""
import unittest
from datetime import date, timedelta

from models.applicant import Applicant
from models.scholarship import AVAILABLE, CLOSED, FULL, Scholarship, validate_payload
from pipeline.exceptions import ScholarshipError
from tests.helpers import login, make_client

NEW = {"title": "Barangay Youth STEM Grant", "sponsor": "Lingayen LGU", "slots": 5, "funding_type": "public",
       "max_gwa": 2.0, "income_ceiling": 200000, "deadline": "2099-01-31",
       "description": "For STEM freshmen.", "state": "open"}


class TestScholarshipModel(unittest.TestCase):
    def program(self, **kw):
        values = dict(scholarship_id=1, title="T", sponsor="S", slots=3, max_gwa=2.0,
                      income_ceiling=250000, deadline=None, status="open")
        values.update(kw)
        return Scholarship(**values)

    def test_status_available_full_closed(self):
        self.assertEqual(self.program().display_status(approved_count=2), AVAILABLE)
        self.assertEqual(self.program().display_status(approved_count=3), FULL)   # boundary
        self.assertEqual(self.program(status="closed").display_status(0), CLOSED)

    def test_past_deadline_is_closed_and_today_is_still_open(self):
        today = date(2026, 12, 11)
        self.assertEqual(self.program(deadline="2026-12-10").display_status(0, today), CLOSED)
        self.assertEqual(self.program(deadline="2026-12-11").display_status(0, today), AVAILABLE)

    def test_own_eligibility_rules(self):
        strict = self.program(max_gwa=1.75, income_ceiling=100000)
        self.assertEqual(strict.eligibility_reason(Applicant("1", "A", 1.75, 100000, "P", "M")),
                         "")
        self.assertIn("GWA", strict.eligibility_reason(Applicant("1", "A", 1.76, 1, "P", "M")))
        self.assertIn("income", strict.eligibility_reason(
            Applicant("1", "A", 1.5, 100001, "P", "M")))

    def test_remaining_slots_never_negative(self):
        self.assertEqual(self.program(slots=3).remaining_slots(5), 0)
        self.assertEqual(self.program(slots=3).remaining_slots(1), 2)

    def test_protected_slots_read_through_property(self):
        program = self.program(slots="4")
        self.assertEqual(program.slots, 4)
        self.assertEqual(program._slots, 4)

    def test_validate_payload_cleans_values(self):
        clean = validate_payload(dict(NEW, title="  Barangay   Youth STEM Grant "))
        self.assertEqual(clean["title"], "Barangay Youth STEM Grant")
        self.assertEqual(clean["status"], "open")
        self.assertEqual(clean["target_province"], "Pangasinan")

    def test_validate_payload_raises_scholarship_error(self):
        for bad in ({**NEW, "title": "ab"}, {**NEW, "slots": 0}, {**NEW, "slots": "x"},
                    {**NEW, "max_gwa": 5.5}, {**NEW, "deadline": "31/01/2099"},
                    {**NEW, "state": "maybe"}, {**NEW, "sponsor": ""}, "not a dict"):
            with self.assertRaises(ScholarshipError):
                validate_payload(bad)


class TestScholarshipAPI(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()

    def tearDown(self):
        self.patcher.close()
        self.tmp.cleanup()

    def test_public_list_shows_all_three_statuses(self):
        data = self.client.get("/api/scholarships").get_json()["scholarships"]
        self.assertGreaterEqual(len(data), 20)
        self.assertEqual({s["status"] for s in data}, {AVAILABLE, FULL, CLOSED})
        first = data[0]
        for key in ("title", "sponsor", "slots", "approved", "remaining_slots", "deadline"):
            self.assertIn(key, first)

    def test_filter_by_status_and_search(self):
        full = self.client.get("/api/scholarships?status=Full Slots").get_json()["scholarships"]
        self.assertTrue(full and all(s["status"] == FULL for s in full))
        found = self.client.get("/api/scholarships?q=stem").get_json()["scholarships"]
        self.assertTrue(found and all("STEM" in s["title"] for s in found))

    def test_detail_and_404(self):
        self.assertEqual(self.client.get("/api/scholarships/1").get_json()["id"], 1)
        self.assertEqual(self.client.get("/api/scholarships/9999").status_code, 404)

    def test_only_coordinator_can_create(self):
        self.assertEqual(self.client.post("/api/scholarships", json=NEW).status_code, 401)
        login(self.client, "committee01@scholar.test")
        self.assertEqual(self.client.post("/api/scholarships", json=NEW).status_code, 403)

    def test_coordinator_create_update_delete(self):
        login(self.client, "coordinator01@scholar.test")
        created = self.client.post("/api/scholarships", json=NEW)
        self.assertEqual(created.status_code, 201)
        sid = created.get_json()["id"]
        self.assertEqual(created.get_json()["status"], AVAILABLE)

        updated = self.client.put(f"/api/scholarships/{sid}", json=dict(NEW, state="closed"))
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["status"], CLOSED)

        self.assertEqual(self.client.delete(f"/api/scholarships/{sid}").status_code, 204)
        self.assertEqual(self.client.get(f"/api/scholarships/{sid}").status_code, 404)

    def test_create_validation_400(self):
        login(self.client, "coordinator01@scholar.test")
        r = self.client.post("/api/scholarships", json=dict(NEW, slots=-1))
        self.assertEqual(r.status_code, 400)
        self.assertIn("Slots", r.get_json()["error"])

    def test_cannot_delete_program_with_applications_409(self):
        login(self.client, "coordinator01@scholar.test")
        self.assertEqual(self.client.delete("/api/scholarships/1").status_code, 409)

    def test_slots_cannot_drop_below_approved_409(self):
        login(self.client, "coordinator01@scholar.test")
        full = self.client.get("/api/scholarships?status=Full Slots").get_json()["scholarships"][0]
        body = dict(NEW, title=full["title"], slots=max(1, full["approved"] - 1))
        if full["approved"] > 1:
            self.assertEqual(
                self.client.put(f"/api/scholarships/{full['id']}", json=body).status_code, 409)

    def test_stats_are_public(self):
        data = self.client.get("/api/stats").get_json()
        self.assertGreaterEqual(data["scholarships"], 20)
        self.assertGreaterEqual(data["applications"], 20)
        self.assertIn("Provincial Government", data["sponsors"])


class TestApplyToScholarships(unittest.TestCase):
    APP = {"student_no": "M-1", "name": "Multi Applicant", "gwa": "1.5", "income": "90000",
           "province": "Pangasinan", "municipality": "Lingayen", "essay_score": "80"}

    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()
        login(self.client, "applicant01@scholar.test")
        self.programs = self.client.get("/api/scholarships").get_json()["scholarships"]

    def tearDown(self):
        self.patcher.close()
        self.tmp.cleanup()

    def first(self, status):
        return next(s for s in self.programs if s["status"] == status)

    def test_apply_to_several_programs(self):
        available = [s for s in self.programs if s["status"] == AVAILABLE][:2]
        for program in available:
            r = self.client.post("/api/applications", json=dict(self.APP,
                                                                scholarship_id=program["id"]))
            self.assertEqual(r.status_code, 201)
        mine = self.client.get("/api/my-applications").get_json()["applications"]
        self.assertEqual(len(mine), 2)
        self.assertEqual({m["tracking_status"] for m in mine}, {"Pending"})
        self.assertTrue(all(m["documents_missing"] for m in mine))

    def test_scholarship_is_required(self):
        r = self.client.post("/api/applications", json=self.APP)
        self.assertEqual(r.status_code, 400)
        self.assertIn("scholarship", r.get_json()["error"])

    def test_closed_and_full_programs_reject_applications_409(self):
        for status in (CLOSED, FULL):
            program = self.first(status)
            r = self.client.post("/api/applications",
                                 json=dict(self.APP, scholarship_id=program["id"]))
            self.assertEqual(r.status_code, 409)
            self.assertIn(status.lower(), r.get_json()["error"])

    def test_unknown_program_404_and_bad_id_400(self):
        self.assertEqual(self.client.post(
            "/api/applications", json=dict(self.APP, scholarship_id=9999)).status_code, 404)
        self.assertEqual(self.client.post(
            "/api/applications", json=dict(self.APP, scholarship_id="abc")).status_code, 400)


if __name__ == "__main__":
    unittest.main()
