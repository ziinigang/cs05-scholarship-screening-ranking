"""Public award checks use the same write lock as capacity and reclassification."""
import io
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from db import get_connection
from tests.helpers import login, make_client, upload_required


class TestAwards(unittest.TestCase):
    def setUp(self):
        self.client, tmp, patcher = make_client()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(patcher.close)
        self.app = self.client.application
        self.db = get_connection(self.app.config["DB_PATH"])
        self.addCleanup(self.db.close)
        self.as_role("coordinator")
        self.programs = []
        for i, kind in enumerate(("public", "public", "private", "private")):
            response = self.client.post("/api/scholarships", json={
                "title": f"Test grant {i}", "sponsor": "Example", "slots": 2, "funding_type": kind})
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.json["funding_type"], kind)
            self.programs.append(response.json)

    def as_role(self, role):
        self.assertEqual(login(self.client, role + "01@scholar.test").status_code, 200)

    def add(self, index, number="ID-01", user=1):
        cur = self.db.execute(
            "INSERT INTO applications (scholarship_id,user_id,student_no,name,gwa,income,province,"
            "municipality,status) VALUES (?,?,?,'Sample',1.5,80000,'Pangasinan','Lingayen','eligible')",
            (self.programs[index]["id"], user, number))
        self.db.commit()
        return cur.lastrowid

    def decide(self, app_id, decision="approve", client=None):
        return (client or self.client).post("/api/evaluations", json={
            "application_id": app_id, "decision": decision})

    def test_edit_filter_and_required_type(self):
        for p in self.programs:
            result = self.client.put(f"/api/scholarships/{p['id']}", json=dict(p, slots=4))
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json["funding_type"], p["funding_type"])
        for kind in ("public", "private"):
            result = self.client.get("/api/scholarships?q=Test+grant&funding_type=" + kind)
            self.assertEqual(len(result.json["scholarships"]), 2)
            self.assertTrue(all(p["funding_type"] == kind for p in result.json["scholarships"]))
        self.assertEqual(self.client.get("/api/scholarships?funding_type=other").status_code, 400)
        body = dict(self.programs[0])
        del body["funding_type"]
        self.assertEqual(self.client.post("/api/scholarships", json=body).status_code, 400)
        self.assertEqual(self.client.put(f"/api/scholarships/{body['id']}", json=body).status_code, 400)

    def test_multiple_public_applications_allowed_before_screening(self):
        self.as_role("applicant")
        for p in self.programs[:2]:
            r = self.client.post("/api/applications", json=dict(scholarship_id=p["id"],
                student_no="AW-1", name="Sample", gwa="1.50", income="80000",
                province="Pangasinan", municipality="Lingayen"))
            self.assertEqual(r.status_code, 201)
            upload_required(self.client, r.json["id"])
        self.as_role("coordinator")
        self.assertEqual(self.client.post("/api/pipeline/run").status_code, 200)
        self.as_role("committee")
        ids = []
        for p in self.programs[:2]:
            entry = self.client.get(f"/api/rankings?scholarship_id={p['id']}").json["rankings"][0]
            self.assertEqual(entry["funding_type"], "public")
            ids.append(entry["id"])
        self.assertEqual(self.decide(ids[0]).status_code, 201)
        self.assertEqual(self.decide(ids[1]).status_code, 409)

    def test_repeat_same_approval_and_another_number_for_one_account(self):
        a, b = self.add(0), self.add(1, "Different")
        self.as_role("committee")
        self.assertEqual(self.decide(a).status_code, 201)
        self.assertEqual(self.decide(a).status_code, 201)
        blocked = self.decide(b)
        self.assertEqual(blocked.status_code, 409)
        self.assertIn("public scholarship", blocked.json["error"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM evaluations WHERE application_id=?",
                                         (b,)).fetchone()[0], 0)

    def test_private_awards_coexist_but_reclassification_cannot_duplicate(self):
        self.as_role("committee")
        for i in (0, 2, 3):
            self.assertEqual(self.decide(self.add(i)).status_code, 201)
        self.as_role("coordinator")
        p = self.programs[2]
        self.assertEqual(self.client.put(f"/api/scholarships/{p['id']}",
                                        json=dict(p, funding_type="public")).status_code, 409)

    def test_only_current_approval_counts(self):
        a, b = self.add(0), self.add(1)
        self.as_role("committee")
        for decision in ("hold", "waitlist", "reject"):
            self.assertEqual(self.decide(a).status_code, 201)
            self.assertEqual(self.decide(a, decision).status_code, 201)
            self.assertEqual(self.decide(b).status_code, 201)
            self.assertEqual(self.decide(b, "hold").status_code, 201)

    def test_csv_and_registered_owners_match_by_number(self):
        online = self.add(0, "ABC-12")
        sid = self.programs[1]["id"]
        data = ("scholarship_id,student_no,name,gwa,income,province,municipality\n"
                f"{sid},abc-12,Other Name,1.2,60000,Tarlac,Tarlac City\n")
        r = self.client.post("/api/pipeline/run", data={"file": (io.BytesIO(data.encode()), "in.csv")})
        self.assertEqual(r.status_code, 200)
        csv_id = self.db.execute("SELECT id FROM applications WHERE scholarship_id=?", (sid,)).fetchone()[0]
        self.as_role("committee")
        self.assertEqual(self.decide(csv_id).status_code, 201)
        # Imported rows have no account. The online row still needs evidence to pass screening.
        self.as_role("applicant")
        upload_required(self.client, online)
        self.as_role("coordinator")
        self.client.post("/api/pipeline/run")
        self.as_role("committee")
        self.assertIn("public scholarship", self.decide(online).json["error"])

    def test_unclassified_legacy_approval_needs_review(self):
        a = self.add(0)
        self.db.execute("UPDATE scholarships SET funding_type=NULL WHERE id=?", (self.programs[0]["id"],))
        self.db.commit()
        self.as_role("committee")
        self.assertEqual(self.decide(a).status_code, 409)

    def test_only_committee_can_approve(self):
        a = self.add(0)
        for role in ("coordinator", "applicant"):
            self.as_role(role)
            self.assertEqual(self.decide(a).status_code, 403)

    def race(self, a, b):
        barrier = threading.Barrier(2)
        def approve(app_id):
            client = self.app.test_client()
            login(client, "committee01@scholar.test")
            barrier.wait(timeout=10)
            return self.decide(app_id, client=client).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes = list(pool.map(approve, (a, b)))
        self.assertEqual(sorted(codes), [201, 409])
        self.assertEqual(self.db.execute(
            "SELECT COUNT(*) FROM latest_decisions WHERE decision='approve' AND application_id IN (?,?)",
            (a, b)).fetchone()[0], 1)

    def test_concurrent_public_approvals(self):
        self.race(self.add(0), self.add(1))

    def test_concurrent_last_slot(self):
        self.db.execute("UPDATE scholarships SET slots=1 WHERE id=?", (self.programs[2]["id"],))
        self.race(self.add(2), self.add(2, "ID-02", 2))
