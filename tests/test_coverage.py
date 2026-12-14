"""Coverage is a discovery filter. It does not replace the residency scoring target."""
import sqlite3
import unittest

from db import init_db
from tests.helpers import login, make_client


class TestCoverage(unittest.TestCase):
    def setUp(self):
        self.client, tmp, patcher = make_client()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(patcher.close)

    def browse(self, **filters):
        result = self.client.get("/api/scholarships", query_string=filters)
        self.assertEqual(result.status_code, 200)
        return result.get_json()["scholarships"]

    def test_province_and_nationwide(self):
        found = self.browse(province=" la UNION ")
        self.assertEqual({p["coverage"] for p in found}, {"province", "nationwide"})
        self.assertTrue(all(p["target_province"] == "Pangasinan" for p in found))
        self.assertEqual(len(self.browse(coverage="nationwide")), 5)

    def test_town_and_wider_programs(self):
        found = self.browse(province="Pangasinan", municipality="lingayen")
        self.assertEqual(len(found), 15)
        self.assertEqual(len(self.browse(province="Pangasinan", municipality="Other city")), 10)

    def test_combined_empty_and_reset(self):
        self.assertEqual(self.browse(province="La Union", q="Merit"), [])
        results = self.browse(q="merit", province="Pangasinan", status="Available")
        self.assertTrue(results)
        self.assertTrue(all("Merit" in p["title"] and p["status"] == "Available" for p in results))
        self.assertEqual(len(self.browse()), 20)
        self.assertIn(b'id="reset"', self.client.get("/scholarships").data)

    def test_invalid_filters(self):
        for query in ("province=123", "municipality=Lingayen", "coverage=unknown",
                      "coverage=nationwide&province=Tarlac", "status=invalid"):
            with self.subTest(query=query):
                self.assertEqual(self.client.get("/api/scholarships?" + query).status_code, 400)

    def test_coordinator_can_set_and_change_coverage(self):
        login(self.client, "coordinator01@scholar.test")
        body = dict(title="Local grant", sponsor="Foundation", slots=3, funding_type="private", coverage="municipality",
                    coverage_province="Tarlac")
        self.assertEqual(self.client.post("/api/scholarships", json=body).status_code, 400)
        body["coverage_municipality"] = "Tarlac City"
        added = self.client.post("/api/scholarships", json=body)
        self.assertEqual(added.status_code, 201)
        sid = added.get_json()["id"]
        self.assertEqual(len(self.browse(q="Local grant", province="Tarlac",
                                        municipality="Tarlac City")), 1)
        updated = self.client.put(f"/api/scholarships/{sid}", json=dict(body, coverage="nationwide"))
        self.assertEqual(updated.get_json()["coverage_province"], "")
        self.assertEqual(updated.get_json()["coverage_municipality"], "")

    def test_existing_program_not_given_assumed_location(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE scholarships (id INTEGER PRIMARY KEY, title TEXT, target_province TEXT);
            INSERT INTO scholarships VALUES (12, 'Original', 'Tarlac');
            PRAGMA user_version = 2;
        """)
        init_db(db)
        init_db(db)
        row = db.execute("SELECT * FROM scholarships").fetchone()
        self.assertEqual((row["id"], row["title"], row["target_province"], row["coverage"]),
                         (12, "Original", "Tarlac", "unspecified"))
