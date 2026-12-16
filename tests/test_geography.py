"""PSGC directory, hierarchy, migration and residence regression checks."""
import io
import os
import tempfile
import unittest
from collections import Counter
from unittest.mock import patch

import db
from app import create_app
from services import psgc
from tests.helpers import login, make_client, upload_required

ILOCOS = "0100000000"
PANGASINAN = "0105500000"
URDANETA = "0105546000"
PATEROS = "1381701000"
BAGUIO = "1430300000"
DAGUPAN = "0105518000"


class TestGeography(unittest.TestCase):
    def setUp(self):
        self.client, tmp, patches = make_client()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(patches.close)
        self.conn = db.get_connection(self.client.application.config["DB_PATH"])
        self.addCleanup(self.conn.close)

    def browse(self, **query):
        response = self.client.get("/api/scholarships", query_string=query)
        self.assertEqual(response.status_code, 200, response.json)
        return response.json["scholarships"]

    def role(self, name):
        self.assertEqual(login(self.client, name + "01@scholar.test").status_code, 200)

    def create(self, code, **options):
        data = dict(title="Geography example", sponsor="Test", slots=3, funding_type="private",
                    coverage="municipality", locality_code=code)
        response = self.client.post("/api/scholarships", json=data | options)
        self.assertEqual(response.status_code, 201, response.json)
        return response.json

    @patch("requests.get", side_effect=AssertionError("Unexpected geographic network request"))
    def test_public_complete_directory_with_conditional_cache(self, _):
        response = self.client.get("/api/psgc/directory")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["as_of"], "2026-09-30")
        rows = response.json["places"]
        self.assertEqual(Counter(r["kind"] for r in rows),
                         {"region": 18, "province": 82, "city": 149, "municipality": 1493})
        self.assertEqual(Counter(r["city_class"] for r in rows if "city_class" in r),
                         {"HUC": 33, "ICC": 5, "CC": 111})
        self.assertEqual(len({r["code"] for r in rows}), 1742)
        self.assertEqual(sum(r.get("province_code", "") is None for r in rows), 48)
        self.assertEqual(sum(bool(r["legacy_code"]) for r in rows), 1731)
        self.assertTrue(all(isinstance(r["code"], str) and len(r["code"]) == 10 for r in rows))
        self.assertIn("max-age=86400", response.headers["Cache-Control"])
        self.assertEqual(self.client.get("/api/psgc/directory", headers={
            "If-None-Match": response.headers["ETag"]}).status_code, 304)
        self.assertEqual(self.client.get("/api/psgc/provinces").status_code, 401)
        self.role("coordinator")
        self.assertEqual(len(self.client.get("/api/psgc/provinces").json["provinces"]), 82)

    def test_no_partial_directory_served_when_disk_copy_is_invalid(self):
        psgc.get_directory.cache_clear()
        self.addCleanup(psgc.get_directory.cache_clear)
        with patch("pathlib.Path.read_bytes", return_value=b"[]"):
            result = self.client.get("/api/psgc/directory")
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("places", result.json)
        self.assertEqual(len(psgc.get_directory().places), 1742)

    def test_current_and_legacy_codes_are_explicit(self):
        directory = psgc.get_directory()
        self.assertEqual(directory.select("010000000", "015500000", "015546000")["code"], URDANETA)
        self.assertEqual(directory.select(locality_code="137606000")["code"], PATEROS)
        self.assertEqual(directory.select(locality_code="064524000")["region_code"], "1800000000")
        self.assertEqual(directory.select(province_code="0906600000")["region_code"], "0900000000")
        self.assertEqual(directory.select(locality_code="0431200000")["name"], "City of Lucena")
        self.assertIsNone(directory.legacy_code("", "Naga City"))
        self.assertIsNone(directory.legacy_code("Pangasinan", "Dagupan City"))
        self.assertIsNone(directory.legacy_code("", "Carmen"))

    def test_region_province_city_and_town_inherit_wider_programs(self):
        self.assertEqual(len(self.browse(region_code=ILOCOS)), 20)
        self.assertEqual(len(self.browse(province_code=PANGASINAN)), 15)
        self.assertEqual(len(self.browse(locality_code="0105522000")), 15)
        self.assertEqual(len(self.browse(region_code=ILOCOS, province_code=PANGASINAN,
                                         locality_code=URDANETA)), 10)
        self.assertEqual(self.browse(locality_code="015546000"), self.browse(locality_code=URDANETA))
        self.assertEqual(self.browse(region_code="1800000000"), self.browse(coverage="nationwide"))
        self.assertEqual(self.browse(locality_code=PATEROS, q="merit"), [])
        result = self.browse(locality_code=URDANETA, funding_type="public", q="Merit",
                             status="Available")
        self.assertEqual([p["id"] for p in result], [1])
        self.assertEqual(len(self.browse()), 20)

    def test_ncr_city_pateros_and_non_provincial_locations(self):
        self.role("coordinator")
        examples = [(PATEROS, "1300000000"), ("1381300000", "1300000000"),
                    (BAGUIO, "1400000000"), (DAGUPAN, ILOCOS), ("0990101000", "0900000000"),
                    ("1999901000", "1900000000"), ("0501724000", "0500000000")]
        for code, region in examples:
            with self.subTest(code=code):
                new = self.create(code, region_code=region)
                self.assertEqual(new["coverage_province"], "")
                self.assertEqual(new["coverage_code"], code)
                self.assertTrue(new["coverage_region"])
                self.assertEqual([p["id"] for p in self.browse(locality_code=code, q="Geography")],
                                 [new["id"]])
                self.assertIn(new["id"], [p["id"] for p in self.browse(region_code=region)])
        self.assertEqual(self.browse(province_code=PANGASINAN, q="Geography"), [])
        self.assertEqual(self.browse(locality_code=DAGUPAN, q="Merit"), [])

    def test_duplicate_names_resolve_only_to_their_actual_parent(self):
        self.role("coordinator")
        bohol = self.create("0701212000")
        cebu = self.create("0702215000")
        self.assertEqual(bohol["coverage_municipality"], cebu["coverage_municipality"])
        for item in (cebu, bohol):
            self.assertEqual(self.browse(locality_code=item["coverage_code"], q="Geography"), [item])
            self.assertEqual(self.browse(province=item["coverage_province"], municipality="Carmen",
                                         q="Geography"), [item])

    def test_bad_codes_and_parents_rejected_on_browse_create_and_edit(self):
        self.role("coordinator")
        created = self.create(URDANETA)
        for path in (dict(region_code="9999999999"), dict(locality_code="105546000"),
                     dict(province_code=URDANETA), dict(province_code=PANGASINAN, locality_code=BAGUIO),
                     dict(region_code=ILOCOS, locality_code=PATEROS),
                     dict(province_code=PANGASINAN, locality_code=DAGUPAN),
                     dict(region_code="1300000000", province_code=PANGASINAN)):
            with self.subTest(path=path):
                self.assertEqual(self.client.get("/api/scholarships", query_string=path).status_code, 400)
                body = dict(title="Invalid test", sponsor="Example", slots=3, coverage="municipality",
                            funding_type="private") | path
                self.assertEqual(self.client.post("/api/scholarships", json=body).status_code, 400)
                self.assertEqual(self.client.put(f"/api/scholarships/{created['id']}",
                                                 json=body).status_code, 400)
        self.assertEqual(self.client.get(f"/api/scholarships/{created['id']}").json, created)
        self.assertEqual(self.client.get("/api/scholarships?coverage=nationwide&region_code=" +
                                         ILOCOS).status_code, 400)

    def test_legacy_coverage_retained_until_coordinator_corrects_it(self):
        self.role("coordinator")
        self.conn.execute("UPDATE scholarships SET coverage_code=NULL, coverage_municipality='Old name'"
                          " WHERE id=3")
        self.conn.commit()
        self.assertNotIn(3, [p["id"] for p in self.browse(region_code=ILOCOS)])
        payload = dict(funding_type="public", coverage="municipality", title="Old title", slots=20,
                       sponsor="Sample", keep_coverage=True)
        kept = self.client.put("/api/scholarships/3", json=payload)
        self.assertEqual(kept.json["coverage_municipality"], "Old name")
        self.assertIsNone(kept.json["coverage_code"])
        fixed = self.client.put("/api/scholarships/3", json=payload | {"locality_code": URDANETA})
        self.assertEqual(fixed.json["coverage_code"], URDANETA)
        self.assertIn(3, [p["id"] for p in self.browse(locality_code=URDANETA)])

    def test_applicant_paths_and_legacy_pending_edit(self):
        self.role("applicant")
        form = dict(scholarship_id=1, student_no="PLACE", name="Test Applicant", gwa=1.5, income=120000)
        for invalid in (dict(locality_code=123), dict(locality_code=[]),
                        dict(region_code=ILOCOS, locality_code=PATEROS),
                        dict(province_code=PANGASINAN, locality_code=DAGUPAN),
                        dict(province="Pangasinan", municipality="Invalid")):
            self.assertEqual(self.client.post("/api/applications", json=form | invalid).status_code, 400)
        result = self.client.post("/api/applications", json=form | {"locality_code": PATEROS})
        url = "/api/applications/" + str(result.json["id"])
        self.conn.execute("UPDATE applications SET locality_code=NULL, municipality='Original',"
                          " province='Old place' WHERE id=?", (result.json["id"],))
        self.conn.commit()
        self.assertEqual(self.client.put(url, json=form | {"keep_location": True}).status_code, 200)
        old = self.client.get("/api/my-application").json
        self.assertEqual((old["province"], old["municipality"]), ("Old place", "Original"))
        self.assertEqual(self.client.put(url, json=form | {"locality_code": URDANETA}).status_code, 200)
        self.assertEqual(self.client.get("/api/my-application").json["locality_code"],
                         URDANETA)

    def test_residency_depends_on_actual_province_after_processing(self):
        self.role("applicant")
        for sid, code in ((1, PATEROS), (3, URDANETA)):
            self.browse(locality_code=DAGUPAN)
            response = self.client.post("/api/applications", json=dict(
                scholarship_id=sid, student_no="SAME", name="Sample Applicant",
                gwa=1.5, income=120000, locality_code=code))
            self.assertEqual(response.status_code, 201)
            upload_required(self.client, response.json["id"])
        self.role("coordinator")
        for _ in range(2):
            self.assertEqual(self.client.post("/api/pipeline/run").status_code, 200)
        self.role("applicant")
        records = {a["locality_code"]: a for a in self.client.get("/api/my-applications").json["applications"]}
        self.assertEqual(records[PATEROS]["province"], "")
        self.assertEqual(records[PATEROS]["score_breakdown"]["residency"]["points"], 0)
        self.assertEqual(records[URDANETA]["score_breakdown"]["residency"]["points"], 15)
        self.assertEqual(records[URDANETA]["score"], 76.95)

    def test_csv_names_codes_and_unknown_legacy_data(self):
        self.role("coordinator")
        data = ("student_no,name,gwa,income,province,municipality,locality_code\n"
                "LOC-A,One,1.5,120000,Pangasinan,Urdaneta City,\n"
                "LOC-B,Two,1.5,120000,,Pateros,137606000\n"
                "LOC-C,Three,1.5,120000,Old province,Unknown town,\n"
                "LOC-D,Four,1.5,120000,Pangasinan,Lingayen,1381701000\n")
        result = self.client.post("/api/pipeline/run", data={"file": (io.BytesIO(data.encode()), "in.csv")})
        self.assertEqual(result.status_code, 200)
        self.assertIn("LOC-D", [r["student_no"] for r in result.json["rejected"]])
        stored = self.conn.execute("SELECT student_no, locality_code, province FROM applications"
                                   " WHERE student_no LIKE 'LOC-%' ORDER BY student_no")
        self.assertEqual([tuple(r) for r in stored], [("LOC-A", URDANETA, "Pangasinan"),
                                                     ("LOC-B", PATEROS, ""),
                                                     ("LOC-C", None, "Old Province")])


class TestVersionSix(unittest.TestCase):
    def test_existing_names_and_all_related_records_survive_two_starts(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = os.path.join(tmp.name, "legacy.db")
        conn = db.get_connection(path)
        self.addCleanup(conn.close)
        v6 = {table: {key: kind for key, kind in columns.items()
                      if key not in ("coverage_code", "locality_code")}
              for table, columns in db.ADDITIONS.items()}
        with patch.dict(db.ADDITIONS, v6, clear=True):
            conn.executescript(db.schema_sql())
        conn.executescript("""
            PRAGMA user_version=6;
            INSERT INTO users(name,email,role,password_hash,policy_version,email_verified_at) VALUES
              ('One','one@example.test','applicant','hash','old version','2026-11-01'),
              ('Two','two@example.test','committee','hash',NULL,NULL);
            INSERT INTO scholarships(title,sponsor,slots,coverage,coverage_province,coverage_municipality,
                                     funding_type) VALUES
              ('Provincial','Test',2,'province','Pangasinan','','public'),
              ('Local','Test',3,'municipality','Pangasinan','Urdaneta City','private'),
              ('Unknown','Test',5,'municipality','Pangasinan','Dagupan City',NULL),
              ('Ambiguous','Test',2,'municipality','','Naga City','private');
            INSERT INTO applications(user_id,student_no,name,gwa,income,province,municipality,status,score,rank)
              VALUES (1,'A','First',1.5,120000,'Pangasinan','Urdaneta City','eligible',76.95,1),
                     (NULL,'B','Second',1.5,100000,'Old name','Unresolved','pending',NULL,NULL);
            INSERT INTO documents(application_id,doc_type,stored_name,original_name,mime_type,size_bytes)
              VALUES (1,'gwa_proof','old.png','test.png','image/png',10);
            INSERT INTO evaluations(application_id,committee_id,decision) VALUES (1,2,'approve');
            INSERT INTO notifications(user_id,application_id,decision,title,message,evaluation_id,
                                      email_status,email_provider_id)
              VALUES (1,1,'approve','Result','Approved',1,'accepted','mock-id');
            INSERT INTO audit_log(user_id,action) VALUES (2,'evaluation');
            INSERT INTO pipeline_runs(run_id,stage,status) VALUES ('existing','Store','ok');
        """)
        original = {}
        for table in db.TABLES:
            fields = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
            sql = f"SELECT {','.join(fields)} FROM {table} ORDER BY id"
            original[sql] = conn.execute(sql).fetchall()
        for _ in range(2):
            create_app(path)
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 7)
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            for sql, before in original.items():
                self.assertEqual(conn.execute(sql).fetchall(), before)
        self.assertEqual([r[0] for r in conn.execute("SELECT coverage_code FROM scholarships ORDER BY id")],
                         [PANGASINAN, URDANETA, None, None])
        self.assertEqual([r[0] for r in conn.execute("SELECT locality_code FROM applications ORDER BY id")],
                         [URDANETA, None])
