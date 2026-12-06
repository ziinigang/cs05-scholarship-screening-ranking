"""Database and seed script (Danica)."""
import os
import sqlite3
import tempfile
import unittest

from werkzeug.security import check_password_hash

from db import get_connection, init_db
from scripts.seed import PASSWORD, seed


class TestSeed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db = os.path.join(cls.tmp.name, "s.db")
        cls.counts = seed(cls.db, os.path.join(cls.tmp.name, "sample.csv"))
        cls.conn = sqlite3.connect(cls.db)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()
        cls.tmp.cleanup()

    def test_at_least_20_per_role(self):
        for role in ("applicant", "committee", "coordinator"):
            n = self.conn.execute("SELECT COUNT(*) FROM users WHERE role = ?", (role,)).fetchone()[0]
            self.assertGreaterEqual(n, 20, role)

    def test_at_least_20_records_in_each_main_table(self):
        for table, n in self.counts.items():
            self.assertGreaterEqual(n, 20, table)

    def test_passwords_are_hashed(self):
        stored = self.conn.execute("SELECT password_hash FROM users LIMIT 1").fetchone()[0]
        self.assertNotEqual(stored, PASSWORD)
        self.assertTrue(check_password_hash(stored, PASSWORD))

    def test_seed_can_run_twice(self):
        again = seed(self.db, os.path.join(self.tmp.name, "sample.csv"))
        self.assertEqual(again["users"], 60)

    def test_unique_student_numbers_enforced(self):
        conn = get_connection(os.path.join(self.tmp.name, "u.db"))
        init_db(conn)
        sql = ("INSERT INTO applications (student_no,name,gwa,income,province,municipality)"
               " VALUES ('X','A',1.5,1,'P','M')")
        conn.execute(sql)
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(sql)
        conn.close()


if __name__ == "__main__":
    unittest.main()
