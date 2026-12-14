"""Upgrade a populated v2 database and exercise the entire revised workflow."""
import csv
import io
import os
import tempfile
import unittest
from unittest.mock import patch

from app import create_app
from db import ADDITIONS, EXTRAS, SCHEMA_VERSION, TABLES, get_connection, init_db
from tests.helpers import login, make_client, upload_required
from tests.test_services import fake_response
from tests.test_verification import ACCOUNT, MAIL, REGISTER, VERIFY


class TestUpgrades(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "upgrade.db")
        self.conn = get_connection(self.path)
        self.addCleanup(self.conn.close)

    def create_v2(self):
        for table, sql in TABLES.items():
            self.conn.execute(sql.format(name=table))
        self.conn.executescript(EXTRAS + """
            INSERT INTO scholarships (title,sponsor,description,slots) VALUES
              ('Old grant','Local Group','Legacy text',3),
              ('Old public','Provincial Government','Test. Funded by the Provincial Government.',3),
              ('Old private','Private Donor Fund','Test. Funded by the Private Donor Fund.',3),
              ('Uncertain','Provincial Government','Sponsor only',3);
            INSERT INTO applications (scholarship_id,student_no,name,gwa,income,province,
                                      municipality,status,score,rank)
              VALUES (1,'OLD','Sample',1.5,120000,'Pangasinan','Lingayen','eligible',76.95,1);
            PRAGMA user_version=2;
        """)

    def check_schema(self):
        for table, additions in ADDITIONS.items():
            cols = {row["name"] for row in self.conn.execute(f"PRAGMA table_info({table})")}
            self.assertTrue(set(additions) <= cols)
        self.assertEqual(self.conn.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        self.assertEqual(self.conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertFalse(self.conn.execute("PRAGMA foreign_key_check").fetchall())

    def test_fresh_empty_schema_is_repeatable(self):
        init_db(self.conn)
        init_db(self.conn)
        self.check_schema()

    def test_startup_with_csv_and_no_accounts_keeps_original(self):
        self.create_v2()
        with patch("scripts.seed._reset", side_effect=AssertionError("Unexpected reset")):
            create_app(self.path)
            create_app(self.path)
        self.check_schema()
        rows = self.conn.execute("SELECT student_no,score FROM applications").fetchall()
        self.assertEqual([tuple(row) for row in rows], [("OLD", 76.95)])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM users").fetchone()[0], 0)

    def test_all_original_columns_and_links_survive_repeated_upgrade(self):
        self.create_v2()
        self.conn.executescript("""
            INSERT INTO users (name,email,role,password_hash) VALUES
              ('Applicant','app@example.test','applicant','original hash'),
              ('Reviewer','staff@example.test','committee','staff hash');
            UPDATE applications SET user_id=1;
            INSERT INTO documents (application_id,doc_type,stored_name,original_name,mime_type,size_bytes)
              VALUES (1,'gwa_proof','saved.png','sample.png','image/png',10);
            INSERT INTO evaluations (application_id,committee_id,decision) VALUES (1,2,'approve');
            INSERT INTO notifications (user_id,application_id,decision,title,message,is_read)
              VALUES (1,1,'approve','Result','Approved',1);
            INSERT INTO audit_log (user_id,action) VALUES (2,'evaluation');
            INSERT INTO pipeline_runs (run_id,stage,status) VALUES ('old','Store','ok');
        """)
        queries = []
        for table in TABLES:
            names = [row["name"] for row in self.conn.execute(f"PRAGMA table_info({table})")]
            sql = f"SELECT {','.join(names)} FROM {table} ORDER BY id"
            queries.append((sql, self.conn.execute(sql).fetchall()))
        create_app(self.path)
        init_db(self.conn)
        self.check_schema()
        for sql, before in queries:
            self.assertEqual(before, self.conn.execute(sql).fetchall())
        self.assertEqual(self.conn.execute("SELECT decision FROM latest_decisions").fetchone()[0],
                         "approve")
        self.assertEqual([r[0] for r in self.conn.execute(
            "SELECT funding_type FROM scholarships ORDER BY id")], [None, "public", "private", None])
        self.assertFalse(self.conn.execute(
            "SELECT 1 FROM users WHERE policy_accepted_at IS NOT NULL OR email_verified_at IS NOT NULL"
        ).fetchone())
        self.assertEqual(self.conn.execute("SELECT email_status FROM notifications").fetchone()[0],
                         "unknown")


class TestRevisedJourney(unittest.TestCase):
    def test_register_through_result_and_export(self):
        client, tmp, patches = make_client()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(patches.close)
        self.enterContext(patch.dict(os.environ, MAIL))
        post = self.enterContext(patch("services.email.requests.post"))
        post.return_value = fake_response({"id": "mock"})
        login(client, "coordinator01@scholar.test")
        program = client.post("/api/scholarships", json={
            "title": "Sample regional award", "sponsor": "Test", "slots": 1,
            "funding_type": "public", "coverage": "province", "coverage_province": "Tarlac",
            "target_province": "Pangasinan", "income_ceiling": 250000}).json
        sid = program["id"]
        client.post("/api/auth/logout")
        matches = client.get("/api/scholarships?province=Tarlac&funding_type=public&q=regional")
        self.assertEqual([item["id"] for item in matches.json["scholarships"]], [sid])
        self.assertEqual(client.post(REGISTER, json=ACCOUNT).status_code, 201)
        link = post.call_args.kwargs["json"]["html"]
        token = link.split("/verify-email#")[1].split('"')[0]
        self.assertEqual(client.post(VERIFY, json={"token": token}).status_code, 200)
        form = dict(scholarship_id=sid, student_no="FLOW-01", name="Sample Student",
                    gwa="1.50", income="120000", province="Pangasinan", municipality="Lingayen")
        app_id = client.post("/api/applications", json=form).json["id"]
        upload_required(client, app_id)
        self.assertEqual(client.post("/api/pipeline/run").status_code, 403)
        login(client, "coordinator01@scholar.test")
        run = client.post("/api/pipeline/run")
        self.assertEqual([stage["stage"] for stage in run.json["stages"]],
                         ["Acquire", "Validate", "Clean", "Process", "Store"])
        rankings = client.get(f"/api/rankings?scholarship_id={sid}").json["rankings"]
        self.assertEqual([(r["rank"], r["score"]) for r in rankings], [(1, 76.95)])
        self.assertEqual({key: part["points"] for key, part in rankings[0]["score_breakdown"].items()},
                         {"gwa": 43.75, "income": 18.2, "residency": 15})
        decision = {"application_id": app_id, "decision": "approve"}
        self.assertEqual(client.post("/api/evaluations", json=decision).status_code, 403)
        login(client, "committee01@scholar.test")
        self.assertEqual(client.post("/api/evaluations", json=decision).status_code, 201)
        self.assertEqual(client.get(f"/api/scholarships/{sid}").json["remaining_slots"], 0)
        export = client.get(f"/api/rankings/export?scholarship_id={sid}")
        exported = list(csv.DictReader(io.StringIO(export.get_data(as_text=True))))
        self.assertEqual([(r["student_no"], r["decision"]) for r in exported], [("FLOW-01", "Approved")])
        login(client, "coordinator01@scholar.test")
        url = f"/api/applications/{app_id}/notify"
        self.assertEqual(client.post(url).json["email"], {"mode": "accepted"})
        self.assertTrue(client.post(url).json["already_notified"])
        self.assertEqual(post.call_count, 2)
        email = post.call_args.kwargs["json"]["html"]
        self.assertIn(program["title"], email)
        self.assertIn("Approved", email)
        self.assertNotIn("76.95", email)
        login(client, ACCOUNT["email"])
        self.assertEqual(client.get("/api/my-applications").json["applications"][0]["tracking_status"],
                         "Approved")
        self.assertEqual(len(client.get("/api/my-notifications").json["notifications"]), 1)
