import os
import sqlite3
import tempfile
import unittest

from db import get_connection, init_db
from pipeline.acquire import AcquireStage
from pipeline.base import PipelineStage
from pipeline.clean import CleanStage
from models.scholarship import Scholarship
from pipeline.clean import check_duplicate
from pipeline.exceptions import (
    AcquireError,
    DuplicateApplicationError,
    InvalidGWAError,
    InvalidIncomeError,
    InvalidScholarshipError,
    InvalidScoreError,
    MissingFieldError,
)
from pipeline.process import missing_documents, ProcessStage
from pipeline.run import run_pipeline
from pipeline.store import StoreStage
from pipeline.validate import ValidateStage, check_row


def row(**kw):
    base = {
        "student_no": "2026-0001",
        "name": "ana cruz",
        "gwa": "1.50",
        "income": "100000",
        "province": "pangasinan",
        "municipality": "lingayen",
        "essay_score": "80",
    }
    base.update(kw)
    return base


class TestValidate(unittest.TestCase):

    def test_valid_row_passes(self):
        stage = ValidateStage()
        self.assertEqual(len(stage.execute([row()])), 1)

    def test_missing_field_rejected_with_reason(self):
        stage = ValidateStage()
        self.assertEqual(stage.execute([row(name="")]), [])
        self.assertIn("name", stage.rejected[0]["reason"])

    def test_gwa_boundaries(self):
        self.assertEqual(check_row(row(gwa="1.00"))["gwa"], 1.0)
        self.assertEqual(check_row(row(gwa="5.00"))["gwa"], 5.0)

        with self.assertRaises(InvalidGWAError):
            check_row(row(gwa="5.01"))

        with self.assertRaises(InvalidGWAError):
            check_row(row(gwa="abc"))

    def test_negative_income_and_missing_field_exceptions(self):
        with self.assertRaises(InvalidIncomeError):
            check_row(row(income="-1"))

        with self.assertRaises(MissingFieldError):
            check_row(row(province=" "))


class TestClean(unittest.TestCase):

    def test_normalizes_and_drops_duplicates(self):
        rows = [
            check_row(row()),
            check_row(row(name="other person")),
        ]

        stage = CleanStage()
        out = stage.execute(rows)

        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["name"], "Ana Cruz")
        self.assertEqual(out[0]["province"], "Pangasinan")
        self.assertIn("Duplicate", stage.rejected[0]["reason"])
        self.assertTrue(
            issubclass(DuplicateApplicationError, Exception)
        )


class TestProcess(unittest.TestCase):

    def prepared(self, **kw):
        return CleanStage().execute([check_row(row(**kw))])

    def test_eligible_gets_score_and_rank(self):
        out = ProcessStage().execute(self.prepared())

        self.assertEqual(out[0]["status"], "eligible")
        self.assertEqual(out[0]["rank"], 1)
        self.assertGreater(out[0]["score"], 0)

    def test_applicant_without_essay_can_still_be_ranked(self):
        out = ProcessStage().execute(
            self.prepared(essay_score="")
        )

        self.assertEqual(out[0]["status"], "eligible")
        self.assertEqual(out[0]["rank"], 1)
        self.assertIsNotNone(out[0]["score"])
        self.assertEqual(
            set(out[0]["breakdown"].keys()),
            {"gwa", "income", "residency"},
        )
        self.assertEqual(out[0]["reason"], "")

    def test_gwa_boundary_2_00_eligible_2_01_not(self):
        eligible = ProcessStage().execute(
            self.prepared(gwa="2.00")
        )

        ineligible = ProcessStage().execute(
            self.prepared(gwa="2.01")
        )

        self.assertEqual(eligible[0]["status"], "eligible")
        self.assertEqual(ineligible[0]["status"], "ineligible")

    def test_ranking_order_and_tie_break_on_income(self):
        a = row(
            student_no="A",
            gwa="1.50",
            income="200000",
        )

        b = row(
            student_no="B",
            gwa="1.00",
            income="100000",
        )

        c = row(
            student_no="C",
            gwa="1.50",
            income="200000",
            essay_score="80",
        )

        records = CleanStage().execute(
            [check_row(item) for item in (a, b, c)]
        )

        out = {
            item["student_no"]: item["rank"]
            for item in ProcessStage().execute(records)
        }

        self.assertEqual(out["B"], 1)
        self.assertEqual(out["A"], 2)
        self.assertEqual(out["C"], 3)


class TestAcquireStoreRun(unittest.TestCase):

    def test_missing_file_raises(self):
        stage = AcquireStage("does_not_exist.csv")

        with self.assertRaises(AcquireError):
            stage.execute([])

        self.assertEqual(stage.status, "failed")

    def test_acquire_also_reads_stored_applications(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = get_connection(
                os.path.join(tmp, "a.db")
            )

            init_db(conn)

            conn.execute(
                """
                INSERT INTO applications (
                    student_no,
                    name,
                    gwa,
                    income,
                    province,
                    municipality
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "S-1",
                    "Stored One",
                    1.2,
                    50000,
                    "Pangasinan",
                    "Lingayen",
                ),
            )

            conn.commit()

            rows = AcquireStage("", conn).execute([])

            self.assertEqual(
                [item["student_no"] for item in rows],
                ["S-1"],
            )

            conn.close()

    def test_base_stage_must_be_overridden(self):
        with self.assertRaises(NotImplementedError):
            PipelineStage().execute([])

    def test_full_run_logs_stages_and_rejects(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "in.csv")

            with open(csv_path, "w", encoding="utf-8") as file:
                file.write(
                    "student_no,name,gwa,income,province,"
                    "municipality,essay_score\n"
                    "1,Ana,1.5,100000,Pangasinan,Lingayen,80\n"
                    "2,Ben,9.9,100000,Pangasinan,Lingayen,80\n"
                )

            db_path = os.path.join(tmp, "t.db")

            result = run_pipeline(csv_path, db_path)

            expected_stages = [
                "Acquire",
                "Validate",
                "Clean",
                "Process",
                "Store",
            ]

            self.assertEqual(
                [stage["stage"] for stage in result["stages"]],
                expected_stages,
            )

            self.assertEqual(len(result["rejected"]), 1)

            conn = sqlite3.connect(db_path)

            application_count = conn.execute(
                "SELECT COUNT(*) FROM applications"
            ).fetchone()[0]

            self.assertEqual(application_count, 1)

            history = conn.execute(
                """
                SELECT stage, status
                FROM pipeline_runs
                ORDER BY id
                """
            ).fetchall()

            self.assertEqual(
                history,
                [
                    ("Acquire", "done"),
                    ("Validate", "done"),
                    ("Clean", "done"),
                    ("Process", "done"),
                    ("Store", "done"),
                ],
            )

            conn.close()


class TestStageEdgeCases(unittest.TestCase):
    """Extra positive / negative / boundary cases so every stage has all three."""

    # ---- Acquire ----
    def write_csv(self, folder, text):
        path = os.path.join(folder, "in.csv")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_acquire_reads_csv_rows_as_paper_submissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write_csv(
                tmp,
                "student_no,name,gwa,income,province,municipality\n"
                "1,Ana,1.5,1,P,M\n",
            )
            rows = AcquireStage(path, default_scholarship_id=4).execute([])

        self.assertEqual(rows[0]["scholarship_id"], 4)
        self.assertIsNone(rows[0]["documents"])

    def test_acquire_header_only_csv_gives_zero_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write_csv(
                tmp,
                "student_no,name,gwa,income,province,municipality\n",
            )
            stage = AcquireStage(path)
            self.assertEqual(stage.execute([]), [])

        self.assertEqual(stage.status, "done")

    def test_acquire_unreadable_csv_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.csv")
            with open(path, "wb") as handle:
                handle.write(b"\xff\xfe\x00bad")

            with self.assertRaises(AcquireError):
                AcquireStage(path).execute([])

    # ---- Validate ----
    def test_essay_boundaries_and_invalid_score(self):
        self.assertEqual(check_row(row(essay_score="0"))["essay_score"], 0.0)
        self.assertEqual(check_row(row(essay_score="100"))["essay_score"], 100.0)
        self.assertIsNone(check_row(row(essay_score=""))["essay_score"])

        with self.assertRaises(InvalidScoreError):
            check_row(row(essay_score="100.5"))

        with self.assertRaises(InvalidScoreError):
            check_row(row(essay_score="ten"))

    def test_scholarship_id_parsing(self):
        self.assertEqual(check_row(row(scholarship_id="3"))["scholarship_id"], 3)
        self.assertIsNone(check_row(row())["scholarship_id"])

        for bad in ("0", "-2", "1.5", "abc"):
            with self.assertRaises(InvalidScholarshipError):
                check_row(row(scholarship_id=bad))

    def test_income_zero_is_valid_boundary(self):
        self.assertEqual(check_row(row(income="0"))["income"], 0.0)

        with self.assertRaises(InvalidIncomeError):
            check_row(row(income="nan"))

    # ---- Clean ----
    def test_check_duplicate_raises_custom_exception(self):
        seen = set()
        check_duplicate((1, "a"), seen)

        with self.assertRaises(DuplicateApplicationError):
            check_duplicate((1, "a"), seen)

    def test_same_student_in_two_programs_is_not_a_duplicate(self):
        rows = [
            check_row(row(scholarship_id="1")),
            check_row(row(scholarship_id="2")),
        ]

        stage = CleanStage()
        self.assertEqual(len(stage.execute(rows)), 2)
        self.assertEqual(stage.rejected, [])

    def test_clean_fills_missing_scholarship(self):
        out = CleanStage(default_scholarship_id=7).execute([check_row(row())])
        self.assertEqual(out[0]["scholarship_id"], 7)

    # ---- Process ----
    def test_income_ceiling_boundary(self):
        prepared = lambda income: CleanStage().execute([check_row(row(income=income))])

        self.assertEqual(
            ProcessStage().execute(prepared("250000"))[0]["status"],
            "eligible",
        )
        self.assertEqual(
            ProcessStage().execute(prepared("250001"))[0]["status"],
            "ineligible",
        )

    def test_missing_documents_rules(self):
        self.assertEqual(missing_documents({"documents": None}), set())
        self.assertEqual(
            missing_documents({"documents": {"gwa_proof"}}),
            {"residency_proof"},
        )

        records = CleanStage().execute([
            dict(check_row(row()), documents={"gwa_proof"})
        ])
        out = ProcessStage().execute(records)

        self.assertEqual(out[0]["status"], "pending")
        self.assertIn("Barangay certificate", out[0]["reason"])

    def test_each_program_has_its_own_rules_and_ranking(self):
        strict = Scholarship(
            2, "Strict", "S", 5,
            max_gwa=1.25,
            income_ceiling=100000,
        )

        rows = [
            check_row(row(student_no="A", gwa="1.50", scholarship_id="1")),
            check_row(row(student_no="B", gwa="1.10", scholarship_id="1")),
            check_row(row(student_no="C", gwa="1.50", scholarship_id="2")),
            check_row(row(student_no="D", gwa="1.20", income="90000", scholarship_id="2")),
        ]

        out = {
            r["student_no"]: r
            for r in ProcessStage(scholarships={2: strict}).execute(
                CleanStage().execute(rows)
            )
        }

        self.assertEqual((out["B"]["rank"], out["A"]["rank"]), (1, 2))
        self.assertEqual(out["C"]["status"], "ineligible")
        self.assertEqual(out["D"]["rank"], 1)

    def test_overridden_eligibility_uses_program_rules(self):
        from models.applicant import Applicant

        person = Applicant("1", "A", 1.9, 1, "Pangasinan", "M", 80)
        lenient = Scholarship(1, "L", "S", 1, max_gwa=2.5)

        self.assertEqual(
            ProcessStage().eligibility_reason(person, lenient),
            "",
        )

    # ---- Store ----
    def store_rows(self, conn, *items):
        return StoreStage(conn).execute([
            dict(
                scholarship_id=1,
                student_no=s,
                name="N",
                gwa=1.5,
                income=1,
                province="P",
                municipality="M",
                essay_score=80,
                status="eligible",
                score=90,
                rank=1,
                reason="",
            )
            for s in items
        ])

    def test_store_inserts_and_upserts_without_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = get_connection(os.path.join(tmp, "s.db"))
            init_db(conn)

            self.store_rows(conn, "S-1", "S-2")
            self.store_rows(conn, "S-1")

            count = conn.execute(
                "SELECT COUNT(*) FROM applications"
            ).fetchone()[0]

            conn.close()

        self.assertEqual(count, 2)

    def test_store_empty_list_is_fine_and_bad_row_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = get_connection(os.path.join(tmp, "s.db"))
            init_db(conn)

            self.assertEqual(StoreStage(conn).execute([]), [])

            stage = StoreStage(conn)

            with self.assertRaises(KeyError):
                stage.execute([{"student_no": "X"}])

            self.assertEqual(stage.status, "failed")
            conn.close()

    def test_run_writes_report_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write_csv(
                tmp,
                "student_no,name,gwa,income,province,municipality,"
                "essay_score\n"
                "1,Ana,1.5,100000,Pangasinan,Lingayen,80\n",
            )

            result = run_pipeline(path, os.path.join(tmp, "t.db"))

            with open(result["report"], encoding="utf-8") as handle:
                lines = handle.read().splitlines()

        self.assertTrue(lines[0].startswith("scholarship_id,rank"))
        self.assertEqual(len(lines), 2)


if __name__ == "__main__":
    unittest.main()