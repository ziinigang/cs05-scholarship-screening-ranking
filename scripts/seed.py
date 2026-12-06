"""Seed script: python -m scripts.seed
Creates 20+ users per role, 20+ rows per main table, and a sample CSV (with a few bad rows
on purpose so the pipeline's rejects can be shown). Safe to run again."""
import csv
import os
import random

from werkzeug.security import generate_password_hash

import config
from db import get_connection, init_db
from pipeline.run import run_pipeline

FIRST = ["Maria", "Juan", "Angelica", "Mark", "Jasmine", "Carlo", "Bianca", "Rafael", "Nicole",
         "Paolo", "Kristine", "Joshua", "Trisha", "Miguel", "Camille", "Gabriel", "Hannah",
         "Dennis", "Alyssa", "Ramon"]
LAST = ["Santos", "Reyes", "Cruz", "Bautista", "Ocampo", "Garcia", "Mendoza", "Torres",
        "Flores", "Villanueva", "Ramos", "Aquino", "Castillo", "Navarro", "Domingo"]
PLACES = [("Pangasinan", "Lingayen"), ("Pangasinan", "Dagupan City"), ("Pangasinan", "Binmaley"),
          ("Pangasinan", "Calasiao"), ("Pangasinan", "Urdaneta City"), ("La Union", "San Fernando"),
          ("Tarlac", "Tarlac City"), ("Nueva Ecija", "Cabanatuan City")]
SPONSORS = ["Provincial Government", "Alumni Association", "Rural Bank Foundation",
            "Cooperative Federation", "Private Donor Fund"]
KINDS = ["Merit", "Need-Based", "Leadership", "STEM"]
PASSWORD = "Test@1234"   # test accounts only


def make_name(rng):
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def write_sample_csv(path, rng, count=40):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rows = []
    for i in range(1, count + 1):
        province, town = rng.choice(PLACES)
        rows.append({
            "student_no": f"2026-{i:04d}", "name": make_name(rng),
            "gwa": f"{rng.uniform(1.0, 2.6):.2f}",
            "income": str(rng.randrange(60000, 320000, 5000)),
            "province": province, "municipality": town,
            "essay_score": str(rng.randint(60, 100)),
        })
    # deliberately bad rows
    rows.append({**rows[0], "student_no": "2026-0101", "name": ""})            # missing name
    rows.append({**rows[1], "student_no": "2026-0102", "gwa": "7.50"})        # GWA out of range
    rows.append({**rows[2], "student_no": "2026-0103", "income": "-500"})     # negative income
    rows.append({**rows[3], "student_no": "2026-0004"})                       # duplicate id
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def seed(db_path=None, csv_path=None):
    db_path = db_path or config.DB_PATH
    csv_path = csv_path or config.RAW_CSV
    rng = random.Random(2026)
    conn = get_connection(db_path)
    init_db(conn)
    for table in ("evaluations", "audit_log", "pipeline_runs", "applications",
                  "scholarships", "users"):
        conn.execute(f"DELETE FROM {table}")   # table names are fixed above, not user input

    pw_hash = generate_password_hash(PASSWORD)   # hashed, never stored as plain text
    for role in ("applicant", "committee", "coordinator"):
        for i in range(1, 21):
            conn.execute("INSERT INTO users (name, email, role, password_hash) VALUES (?,?,?,?)",
                         (make_name(rng), f"{role}{i:02d}@scholar.test", role, pw_hash))

    for sponsor in SPONSORS:
        for kind in KINDS:
            conn.execute(
                "INSERT INTO scholarships (title, sponsor, slots, max_gwa, income_ceiling)"
                " VALUES (?,?,?,?,?)",
                (f"{sponsor} {kind} Scholarship", sponsor, rng.randint(3, 15),
                 config.MAX_ELIGIBLE_GWA, config.INCOME_CEILING))
    conn.commit()
    conn.close()

    write_sample_csv(csv_path, rng)
    run_pipeline(csv_path, db_path)          # fills the applications table

    conn = get_connection(db_path)
    committee = [r["id"] for r in conn.execute("SELECT id FROM users WHERE role='committee'")]
    apps = [r["id"] for r in conn.execute(
        "SELECT id FROM applications ORDER BY id LIMIT 20")]
    for app_id in apps:
        decision = rng.choice(["approve", "approve", "hold", "reject"])
        conn.execute("INSERT INTO evaluations (application_id, committee_id, decision, remarks)"
                     " VALUES (?,?,?,?)", (app_id, rng.choice(committee), decision,
                                           "Reviewed against ranked list"))
        conn.execute("INSERT INTO audit_log (user_id, action, detail) VALUES (?,?,?)",
                     (rng.choice(committee), "evaluation", f"application {app_id}: {decision}"))
    conn.commit()
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("users", "scholarships", "applications", "evaluations", "audit_log")}
    conn.close()
    return counts


if __name__ == "__main__":
    print(seed())
    print(f"Test login: applicant01@scholar.test / {PASSWORD} "
          "(also committee01@..., coordinator01@...)")
