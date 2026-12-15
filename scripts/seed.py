"""Seed script: python -m scripts.seed
Creates 20+ users per role, 20 scholarship programs, a sample CSV (with a few bad rows on purpose
so the pipeline's rejects can be shown), applications linked to applicant accounts, uploaded
document images, committee decisions that respect slots, and notifications.
The explicit CLI resets demo data. Application startup only seeds an empty database."""
import csv
import os
import random
import struct
import zlib
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

import config
from db import TABLES, get_connection, init_db
from pipeline.run import run_pipeline
from services.psgc import get_directory

FIRST = ["Maria", "Juan", "Angelica", "Mark", "Jasmine", "Carlo", "Bianca", "Rafael", "Nicole",
         "Paolo", "Kristine", "Joshua", "Trisha", "Miguel", "Camille", "Gabriel", "Hannah",
         "Dennis", "Alyssa", "Ramon"]
LAST = ["Santos", "Reyes", "Cruz", "Bautista", "Ocampo", "Garcia", "Mendoza", "Torres",
        "Flores", "Villanueva", "Ramos", "Aquino", "Castillo", "Navarro", "Domingo"]
PLACES = [("Pangasinan", "Lingayen"), ("Pangasinan", "Mangaldan"), ("Pangasinan", "Binmaley"),
          ("Pangasinan", "Calasiao"), ("Pangasinan", "Urdaneta City"), ("La Union", "San Fernando City"),
          ("Tarlac", "Tarlac City"), ("Nueva Ecija", "Cabanatuan City")]
SPONSORS = ["Provincial Government", "Alumni Association", "Rural Bank Foundation",
            "Cooperative Federation", "Private Donor Fund"]
# kind -> (max GWA, income ceiling, short description)
KINDS = {
    "Merit": (1.75, 250000, "For students with outstanding grades who need support to continue."),
    "Need-Based": (2.25, 300000, "For families with limited income; grades must stay at 2.25 "
                                 "or better."),
    "Leadership": (2.00, 250000, "For student leaders active in school and community work."),
    "STEM": (2.00, 250000, "For students taking science, technology, engineering or "
                           "mathematics programs."),
}
PASSWORD = "Test@1234"   # test accounts only
LINKED_APPLICANTS = 19   # applicant02..applicant20 own an application; applicant01 starts empty
CLOSED_PROGRAMS = {15, 20}      # closed by the coordinator
PAST_DEADLINE_PROGRAMS = {18}   # deadline already passed -> shown as Closed
CSV_PROGRAMS = [1, 1, 1, 2, 2, 3, 3, 4, 5, 6]   # weighted: where the sample CSV rows apply


def make_name(rng):
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


# ---------- sample document images (file output, no image library needed) ----------

def _png(width, height, rows):
    """Encode RGB rows (each a bytes object of width*3) as a PNG file."""
    raw = b"".join(b"\x00" + row for row in rows)
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def sample_document(color, width=300, height=400):
    """A plain 'scanned form' picture: colored header band, then grey text lines."""
    white = bytes((255, 255, 255)) * width
    header = bytes(color) * width
    margin = 24
    line = (bytes((255, 255, 255)) * margin + bytes((205, 210, 205)) * (width - 2 * margin)
            + bytes((255, 255, 255)) * margin)
    rows = []
    for y in range(height):
        if y < 56:
            rows.append(header)
        elif y > 80 and y % 22 in (0, 1, 2) and y < height - 40:
            rows.append(line)
        else:
            rows.append(white)
    return _png(width, height, rows)


DOC_COLORS = {"gwa_proof": (31, 122, 46), "residency_proof": (184, 134, 11),
              "income_proof": (90, 107, 96)}


# ---------- sample CSV ----------

def write_sample_csv(path, rng, linked_names, count=40):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rows = []
    for i in range(1, count + 1):
        province, town = rng.choice(PLACES)
        name = linked_names[i - 1] if i <= len(linked_names) else make_name(rng)
        rows.append({
            "scholarship_id": str(rng.choice(CSV_PROGRAMS)),
            "student_no": f"2026-{i:04d}", "name": name,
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


# ---------- seed steps ----------

def _reset(conn, upload_dir):
    for table in ("notifications", "documents", "evaluations", "audit_log", "pipeline_runs",
                  "applications", "scholarships", "users"):
        conn.execute(f"DELETE FROM {table}")   # table names are fixed above, not user input
    conn.execute("DELETE FROM sqlite_sequence")   # ids start at 1 again (scholarship #1, ...)
    if os.path.isdir(upload_dir):
        for name in os.listdir(upload_dir):
            if name.startswith("app"):
                os.remove(os.path.join(upload_dir, name))


def _add_users(conn, rng):
    pw_hash = generate_password_hash(PASSWORD)   # hashed, never stored as plain text
    users = {}
    for role in ("applicant", "committee", "coordinator"):
        for i in range(1, 21):
            name = make_name(rng)
            cur = conn.execute(
                "INSERT INTO users (name, email, role, password_hash) VALUES (?,?,?,?)",
                (name, f"{role}{i:02d}@scholar.test", role, pw_hash))
            users.setdefault(role, []).append((cur.lastrowid, name))
            # Only these new, fictional sample applicants can apply without a real inbox.
            if role == "applicant":
                conn.execute("UPDATE users SET email_verified_at=CURRENT_TIMESTAMP WHERE id=?",
                             (cur.lastrowid,))
    return users


def _add_scholarships(conn, rng, coordinator_id):
    today = date.today()
    number = 0
    for sponsor in SPONSORS:
        for kind, (max_gwa, ceiling, blurb) in KINDS.items():
            number += 1
            deadline = today + timedelta(days=rng.randint(30, 120))
            if number in PAST_DEADLINE_PROGRAMS:
                deadline = today - timedelta(days=5)
            status = "closed" if number in CLOSED_PROGRAMS else "open"
            slots = 12 if number == 1 else rng.randint(3, 15)
            title = f"{sponsor} {kind} Scholarship"
            # Fictional browsing examples independent of the residency scoring target.
            coverage, province, town = {
                "Merit": ("province", "Pangasinan", ""),
                "Need-Based": ("nationwide", "", ""),
                "Leadership": ("municipality", "Pangasinan", "Lingayen"),
                "STEM": ("province", "La Union", ""),
            }[kind]
            conn.execute(
                "INSERT INTO scholarships (title, sponsor, description, slots, max_gwa,"
                " income_ceiling, target_province, deadline, status, coverage, coverage_province,"
                " coverage_municipality, funding_type, coverage_code) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (title, sponsor, f"{blurb} Funded by the {sponsor}.", slots, max_gwa, ceiling,
                 "Pangasinan", deadline.isoformat(), status, coverage, province, town,
                 "public" if sponsor == "Provincial Government" else "private",
                 get_directory().legacy_code(province, town)))
            conn.execute("INSERT INTO audit_log (user_id, action, detail) VALUES (?,?,?)",
                         (coordinator_id, "scholarship_created", f"scholarship {number}: {title}"))


def _attach_documents(conn, upload_dir, app_id, kinds, images):
    os.makedirs(upload_dir, exist_ok=True)
    for kind in kinds:
        stored = f"app{app_id}_{kind}_seed.png"
        with open(os.path.join(upload_dir, stored), "wb") as handle:
            handle.write(images[kind])
        conn.execute(
            "INSERT INTO documents (application_id, doc_type, stored_name, original_name,"
            " mime_type, size_bytes) VALUES (?,?,?,?,?,?)",
            (app_id, kind, stored, f"{kind.replace('_', '-')}.png", "image/png",
             len(images[kind])))


def _link_applicants(conn, rng, applicants, upload_dir, images):
    """applicant02..20 own the first 19 CSV applications and have uploaded their documents."""
    for index, (user_id, _) in enumerate(applicants[1:LINKED_APPLICANTS + 1], start=1):
        app = conn.execute("SELECT id FROM applications WHERE student_no = ?",
                           (f"2026-{index:04d}",)).fetchone()
        conn.execute("UPDATE applications SET user_id = ? WHERE id = ?", (user_id, app["id"]))
        kinds = ["gwa_proof", "residency_proof"] + (["income_proof"] if index % 3 == 0 else [])
        _attach_documents(conn, upload_dir, app["id"], kinds, images)

    # Three applicants also applied online to a second program and still owe a document.
    for offset, (user_id, name) in enumerate(applicants[1:4]):
        province, town = PLACES[offset]
        cur = conn.execute(
            "INSERT INTO applications (scholarship_id, user_id, student_no, name, gwa, income,"
            " province, municipality, essay_score, status) VALUES (?,?,?,?,?,?,?,?,?, 'pending')",
            (7 + offset, user_id, f"2026-{offset + 1:04d}", name, round(rng.uniform(1.2, 1.9), 2),
             rng.randrange(80000, 200000, 5000), province, town, rng.randint(70, 95)))
        _attach_documents(conn, upload_dir, cur.lastrowid, ["gwa_proof"], images)


def _decide(conn, rng, committee, coordinator_id):
    """Decisions that follow the rules: approve within slots, waitlist past them, reject
    ineligible ones, and fill one program completely so 'Full Slots' can be shown."""
    programs = {r["id"]: r for r in conn.execute("SELECT id, slots FROM scholarships")}
    ranked = {}
    for row in conn.execute("SELECT id, scholarship_id, status, rank, user_id FROM applications"
                            " WHERE status != 'pending' ORDER BY scholarship_id, rank"):
        ranked.setdefault(row["scholarship_id"], []).append(row)

    # The program (other than #1) with the most eligible applicants becomes full.
    eligible_count = {sid: sum(1 for r in rows if r["status"] == "eligible")
                      for sid, rows in ranked.items()}
    full_program = max((sid for sid in eligible_count if sid != 1),
                       key=lambda sid: eligible_count[sid])
    full_slots = max(1, min(3, eligible_count[full_program]))
    conn.execute("UPDATE scholarships SET slots = ? WHERE id = ?", (full_slots, full_program))
    programs[full_program] = {"id": full_program, "slots": full_slots}

    decisions = []
    for sid, rows in ranked.items():
        slots = programs[sid]["slots"]
        approve_limit = slots if sid == full_program else max(1, slots // 2)
        approved = 0
        for row in rows:
            if row["status"] == "ineligible":
                decision = "reject" if rng.random() < 0.8 else "hold"
            elif approved < approve_limit and row["rank"] <= slots:
                decision, approved = "approve", approved + 1
            elif row["rank"] > slots:
                decision = "waitlist"
            else:
                decision = rng.choice(["hold", "waitlist"])
            decisions.append((row, decision))

    notified = 0
    for row, decision in decisions:
        reviewer = rng.choice(committee)[0]
        # A few applicants were first put on hold, then decided (shows the history).
        steps = ["hold", decision] if row["user_id"] and notified < 3 and decision != "hold" \
            else [decision]
        for step in steps:
            conn.execute("INSERT INTO evaluations (application_id, committee_id, decision,"
                         " remarks) VALUES (?,?,?,?)",
                         (row["id"], reviewer, step, "Reviewed against ranked list"))
            conn.execute("INSERT INTO audit_log (user_id, action, detail) VALUES (?,?,?)",
                         (reviewer, "evaluation", f"application {row['id']}: {step}"))
            if row["user_id"]:
                _notify(conn, row, step, coordinator_id, is_read=int(step != decision))
        if row["user_id"] and len(steps) == 2:
            notified += 1


def _notify(conn, row, decision, coordinator_id, is_read):
    app = conn.execute("SELECT a.name, s.title FROM applications a JOIN scholarships s"
                       " ON s.id = a.scholarship_id WHERE a.id = ?", (row["id"],)).fetchone()
    label = config.DECISION_LABELS[decision]
    conn.execute(
        "INSERT INTO notifications (user_id, application_id, decision, title, message, is_read)"
        " VALUES (?,?,?,?,?,?)",
        (row["user_id"], row["id"], decision, f"{app['title']}: {label}",
         f"Hello {app['name']}, the committee has updated your application for {app['title']}."
         f" Decision: {label}.", is_read))
    conn.execute("INSERT INTO audit_log (user_id, action, detail) VALUES (?,?,?)",
                 (coordinator_id, "notification_created",
                  f"Application {row['id']}: notified applicant of {decision}"))


def seed(db_path=None, csv_path=None, *, only_if_empty=False):
    db_path = db_path or config.DB_PATH
    csv_path = csv_path or config.RAW_CSV
    upload_dir = os.path.join(os.path.dirname(os.path.abspath(db_path)), "uploads")
    rng = random.Random(2026)

    conn = get_connection(db_path)
    init_db(conn)
    if only_if_empty:
        # Recheck after taking the writer lock, including databases with CSV rows but no users.
        conn.execute("BEGIN IMMEDIATE")
        if any(conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() for table in TABLES):
            conn.close()
            return
    else:
        _reset(conn, upload_dir)
    users = _add_users(conn, rng)
    coordinator_id = users["coordinator"][0][0]
    _add_scholarships(conn, rng, coordinator_id)
    conn.commit()
    conn.close()

    linked_names = [name for _, name in users["applicant"][1:LINKED_APPLICANTS + 1]]
    write_sample_csv(csv_path, rng, linked_names)
    run_pipeline(csv_path, db_path)          # fills the applications table from the CSV

    images = {kind: sample_document(color) for kind, color in DOC_COLORS.items()}
    conn = get_connection(db_path)
    _link_applicants(conn, rng, users["applicant"], upload_dir, images)
    conn.commit()
    conn.close()

    run_pipeline("", db_path)                # re-screen: online applications now need documents

    conn = get_connection(db_path)
    _decide(conn, rng, users["committee"], coordinator_id)
    conn.commit()
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("users", "scholarships", "applications", "documents", "evaluations",
                        "notifications", "audit_log")}
    conn.close()
    return counts


if __name__ == "__main__":
    print(seed())
    print(f"Test login: applicant02@scholar.test / {PASSWORD} "
          "(also applicant01 = fresh account, committee01@..., coordinator01@...)")
