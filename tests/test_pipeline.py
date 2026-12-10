
import os
import sqlite3
import tempfile
import unittest

from db import get_connection, init_db
from pipeline.acquire import AcquireStage
from pipeline.base import PipelineStage
from pipeline.clean import CleanStage
from pipeline.exceptions import (
    AcquireError,
    DuplicateApplicationError,
    InvalidGWAError,
    InvalidIncomeError,
    MissingFieldError,
)
from pipeline.process import ProcessStage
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


if __name__ == "__main__":
    unittest.main()
