"""Staff endpoints: rankings, applications list, pipeline run/status (Joseph + Zheena)."""
import io
import unittest

from tests.helpers import login, make_client


class TestStaffAPI(unittest.TestCase):
    def setUp(self):
        self.client, self.tmp, self.patcher = make_client()

    def tearDown(self):
        self.patcher.close()
        self.tmp.cleanup()

    def test_health_is_public(self):
        self.assertEqual(self.client.get("/api/health").get_json(), {"status": "ok"})

    def test_rankings_need_login_401(self):
        self.assertEqual(self.client.get("/api/rankings").status_code, 401)

    def test_applicant_cannot_see_rankings_403(self):
        login(self.client, "applicant01@scholar.test")
        self.assertEqual(self.client.get("/api/rankings").status_code, 403)

    def test_committee_sees_sorted_rankings(self):
        login(self.client, "committee01@scholar.test")
        data = self.client.get("/api/rankings?scholarship_id=1").get_json()["rankings"]
        self.assertGreaterEqual(len(data), 1)
        self.assertTrue(all(d["scholarship_id"] == 1 for d in data))
        self.assertEqual([d["rank"] for d in data], list(range(1, len(data) + 1)))

    def test_application_not_found_404(self):
        login(self.client, "committee01@scholar.test")
        self.assertEqual(self.client.get("/api/applications/99999").status_code, 404)

    def test_pipeline_status_has_five_stages(self):
        login(self.client, "committee01@scholar.test")
        self.assertEqual(len(self.client.get("/api/pipeline/runs").get_json()["stages"]), 5)

    def test_only_coordinator_runs_pipeline(self):
        login(self.client, "committee01@scholar.test")
        self.assertEqual(self.client.post("/api/pipeline/run").status_code, 403)

    def test_coordinator_run_with_upload_reports_rejects(self):
        login(self.client, "coordinator01@scholar.test")
        csv_text = ("student_no,name,gwa,income,province,municipality,essay_score\n"
                    "U-1,Up Load,1.1,50000,Pangasinan,Lingayen,90\n"
                    "U-2,Bad Row,8,50000,Pangasinan,Lingayen,90\n")
        r = self.client.post("/api/pipeline/run", data={"file": (io.BytesIO(csv_text.encode()), "x.csv")},
                             content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["rejected"][0]["student_no"], "U-2")

    def test_pipeline_rejects_non_csv_upload_400(self):
        login(self.client, "coordinator01@scholar.test")
        r = self.client.post("/api/pipeline/run", data={"file": (io.BytesIO(b"x"), "x.txt")},
                             content_type="multipart/form-data")
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()
