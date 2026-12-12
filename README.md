# Scholarship Management and Ranking System

> Pangasinan State University · BS Information Technology IV-B · ELEC 4 (Python) · CS-05 · Group 2 · SY 2026-2027
>
> Section owners: **D** = Danica, **J** = Joseph, **Z** = Zheena.

## 1. Title, description, and live URL (D)

A centralized Python/Flask system that manages **multiple scholarship programs**: coordinators publish programs with their own slots and rules, applicants apply and upload **document evidence**, a five-stage pipeline **ranks applicants automatically** inside each program, the committee decides within the **available slots**, and applicants **track their status** from Pending to a final decision.

- **Live URL:** https://cs05-scholarship-screening-ranking.onrender.com
- **Repository:** https://github.com/ziinigang/cs05-scholarship-screening-ranking
- **Architecture page:** `/architecture` on the live site, and [`docs/architecture.html`](docs/architecture.html) in this repository

![Landing page](docs/screenshots/landing.png)

## 2. Problem statement, objectives, and intended users (D)

**Problem.** Scholarship offices run several programs at once (merit, need-based, leadership, STEM), each with its own sponsor, slots and rules. Screening is done by hand from paper forms and photocopied documents, so it is slow, rules are applied unevenly, slots are over- or under-awarded, and applicants do not know where their application stands.

**Objectives.**
1. Manage many scholarship programs in one place, each with slots, a deadline and its own eligibility rules.
2. Collect applications online together with image evidence (report card or Form 137, barangay certificate).
3. Apply the same rules to every applicant and rank them automatically and transparently inside each program.
4. Monitor slots so a program is never over-awarded, and waitlist the next applicants.
5. Let applicants track their status (Pending, Under Review, Approved, Rejected, Waitlisted) and receive notices.
6. Keep an audit trail of every decision and program change.

**Intended users.**

| Role | What they do |
|---|---|
| Applicant | Registers, browses programs, applies to one or more, uploads documents, tracks status, reads notifications |
| Committee member | Reviews each program's ranking and documents; approves, rejects, holds or waitlists |
| Coordinator (administrator) | Creates and manages programs and slots, runs the pipeline, sends notifications |

## 3. Features (Z)

### Key features

| # | Feature | Where |
|---|---|---|
| 1 | **Multiple scholarship management.** Coordinators add, edit, close/reopen and delete programs. Each has a sponsor, slots, deadline, maximum GWA, income ceiling and residency target. Status is computed live: **Available**, **Full Slots** or **Closed** (closed by the coordinator or past the deadline). | `/manage-scholarships`, `/scholarships`, `routes/scholarship_routes.py`, `models/scholarship.py` |
| 2 | **Applicant registration and application.** One account can apply to every Available program; the form checks every field in the browser and again on the server. | `/register`, `/apply`, `routes/application_routes.py` |
| 3 | **Scholarship requirements as image evidence.** GWA: Grade 12 report card or Form 137 (**required**). Residency: barangay certificate of residency (**required**). Family income: amount required, image **optional**. PNG/JPEG/WEBP up to 5 MB, checked by file signature, served only to the owner and staff. | `services/documents.py`, `routes/document_routes.py` |
| 4 | **Automated ranking.** Weighted score (GWA 50%, income 30%, residency 10%, essay 10%) using **each program's own** GWA limit, income ceiling and target province; ranked inside each program; ties go to lower income, then the earlier application. Online applications without both required documents stay Pending. | `pipeline/`, `models/criteria.py` |
| 5 | **Application status monitoring.** Every application shows one of **Pending, Under Review, Approved, Rejected, Waitlisted** with a four-step timeline, document checklist and score breakdown. | `/applicant-dashboard`, `models/status.py` |
| + | **Slot monitoring.** Approvals are refused (409) when a program's slots are full; the committee waitlists instead. Rankings mark each applicant as *Within slots* or *Waitlist zone*. | `routes/evaluation_routes.py` |
| + | Committee dashboard per program with document viewer, score distribution chart, filters and **CSV export**. | `/dashboard`, `GET /api/rankings/export` |
| + | In-system notifications with an email copy through Resend (simulated without a key). | `/notifications` |
| + | Pipeline page (Mermaid diagram + last run per stage), audit trail, architecture page, AI slop comparison page. | `/pipeline`, `/audit-trail`, `/architecture`, `/compare` |
| + | Redesigned UI: forest green and gold, light and dark mode, self-hosted fonts, works on phones. | `static/css/style.css` |

### Screenshots

| | |
|---|---|
| **Scholarship listing** ![Scholarships](docs/screenshots/scholarships.png) | **Scholarship details** ![Detail](docs/screenshots/scholarship-detail.png) |
| **Application form with document uploads** ![Application form](docs/screenshots/application-form.png) | **Applicant dashboard (status tracking)** ![Applicant dashboard](docs/screenshots/applicant-dashboard.png) |
| **Rankings and decisions (committee)** ![Dashboard](docs/screenshots/dashboard.png) | **Manage scholarships (coordinator)** ![Manage](docs/screenshots/manage-scholarships.png) |
| **Pipeline page** ![Pipeline](docs/screenshots/pipeline.png) | **Notifications** ![Notifications](docs/screenshots/notifications.png) |
| **Login** ![Login](docs/screenshots/login.png) | **Register** ![Register](docs/screenshots/register.png) |

**Phone layout (390 px):** ![Phone](docs/screenshots/mobile.png)

## 4. Tech stack (D)

| Part | Choice |
|---|---|
| Language and runtime | Python 3.11 or newer (tests pass on Python 3.11 and 3.13) |
| Framework | Flask 3.1.3 (blueprints, Jinja templates, sessions) |
| Database | SQLite (schema version 2, `PRAGMA user_version`) |
| Frontend | HTML, CSS, vanilla JavaScript; Mermaid 10 from jsDelivr on the Pipeline page; Plus Jakarta Sans and Fraunces fonts, self-hosted in `static/fonts` (SIL Open Font License) |
| Testing | `unittest` and `unittest.mock` (128 tests) |
| Production server | Gunicorn 22.0.0 |
| Hosting | Render free web service |

**Installed Python modules** (`pip freeze`, identical to `requirements.txt`):

| Module | Version | Why |
|---|---|---|
| Flask | 3.1.3 | Web framework |
| Werkzeug | 3.1.9 | Flask's WSGI toolkit; password hashing |
| Jinja2 | 3.1.6 | Templates |
| MarkupSafe | 3.0.4 | Safe HTML escaping (Jinja) |
| itsdangerous | 2.2.0 | Signed session cookies |
| click | 8.5.1 | Flask command line |
| blinker | 1.9.0 | Flask signals |
| requests | 2.34.2 | PSGC and Resend API calls |
| urllib3 | 2.8.0 | Used by requests |
| certifi | 2026.11.20 | TLS certificates for requests |
| charset-normalizer | 3.5.3 | Used by requests |
| idna | 3.21 | Used by requests |
| python-dotenv | 1.2.4 | Loads `.env` |
| gunicorn | 22.0.0 | Production server on Render |

No new packages were needed for the scholarship, document and ranking features: image checks use file signatures, and the seed script writes its sample PNG images with the standard library (`zlib`, `struct`).

## 5. System architecture (D)

Open `/architecture` on the live site or [`docs/architecture.html`](docs/architecture.html) (a self-contained copy made with `python -m scripts.export_architecture`). It shows the status legend, the six layers with their connectors, the build and deployment pipeline, the processing pipeline, four runtime flows and what is not built yet.

```mermaid
flowchart TB
  U[Users: Applicant · Committee · Coordinator] -->|HTTPS| H[Render web service · gunicorn]
  H --> FE[Frontend: Jinja pages + JavaScript]
  FE -->|JSON / multipart /api| BE[Flask blueprints: auth, scholarships, applications, documents, evaluations, pipeline]
  BE --> SV[services: psgc, documents, email]
  BE --> PL[pipeline: Acquire → Validate → Clean → Process → Store]
  BE -->|SQL with ? placeholders| DB[(SQLite: users, scholarships, applications, documents, evaluations, notifications, audit_log, pipeline_runs)]
  BE --> FS[[data/uploads images]]
  SV -->|HTTPS, 5 s timeout, 24 h cache| PSGC[PSGC provinces API]
  SV -->|HTTPS, 8 s timeout| RS[Resend email API · simulated without key]
```

![Architecture page](docs/screenshots/architecture.png)

## 6. Pipeline (J)

```mermaid
flowchart LR
  A[Acquire: CSV upload + stored applications + uploaded document list] --> B[Validate]
  B -->|valid| C[Clean]
  B -->|invalid| X[Rejected with reason]
  C -->|duplicate student no. in the same scholarship| X
  C --> D[Process: documents, eligibility per scholarship, weighted score, rank per scholarship]
  D --> E[(SQLite)]
  D --> R[[data/processed/last_run_report.csv]]
  E --> F[REST API /api/rankings]
  F --> G[Committee dashboard]
```

Run it from the command line with `python -m pipeline.run`, or press **Run now** on the Pipeline page (coordinator). Details: [`docs/pipeline.md`](docs/pipeline.md).

| Stage | File | Input | Output |
|---|---|---|---|
| Acquire | `pipeline/acquire.py` | Optional CSV (rows without `scholarship_id` get the chosen program) and the applications already in the database, read 100 rows at a time | Raw row dictionaries; online applications carry the set of uploaded document types, CSV rows are marked as paper submissions |
| Validate | `pipeline/validate.py` | Raw rows | Typed rows. Rejects missing fields, GWA outside 1.00–5.00, negative or non-numeric income, essay score outside 0–100, bad `scholarship_id` (custom exceptions) |
| Clean | `pipeline/clean.py` | Typed rows | Trimmed, title-cased rows; missing scholarship filled; duplicates of (scholarship, student number) dropped using a `set` |
| Process | `pipeline/process.py` | Clean rows + each program's rules | Status (`eligible`, `ineligible`, `pending`), score, rank and reason. Pending when required documents or the essay score are missing. Ranks restart for each program |
| Store | `pipeline/store.py` | Processed rows | Upserted into `applications` on (scholarship, student number); every stage logged in `pipeline_runs`; report CSV written to `data/processed/` |

**Scoring weights** (`config.WEIGHTS`): GWA 50%, family income 30%, residency 10%, essay 10%. Each criterion scores 0–100: GWA `(5 − gwa) / 4 × 100`, income `(1 − income / program ceiling) × 100`, residency 100 for the program's target province, essay as given.

**Eligibility** (per program, defaults in `config.py`): GWA at or better than the program's maximum (default 2.00), annual family income at or below the program's ceiling (default PHP 250,000), and both required documents uploaded for online applications.

**Tie-breaking:** higher score first, then lower family income, then the earlier input order.

## 7. Course topics map (J)

| Topic | File and function |
|---|---|
| Variables, data types, comments | Every module; for example `models/criteria.py` (`GWACriterion.score`), `config.py` (named constants with comments) |
| Input | Form and JSON input read with `request.get_json()` / `request.form` in `routes/application_routes.py` (`create_application`) and `routes/document_routes.py` (`upload_document`) |
| Arithmetic operators `+ - * / // % **` | `models/criteria.py` (`GWACriterion.score`, `IncomeCriterion.score`: `- / *`); `services/documents.py` (`format_size`: `divmod` = `//` and `%`, `1024 ** 2`); `config.py` (`5 * 1024 ** 2`); `scripts/seed.py` (`slots // 2`, `index % 3`, `y % 22`); `pipeline/process.py` (`compute_score`) |
| Strings and string methods | `pipeline/clean.py` (`CleanStage.run`: `strip`, `split`, `join`, `title`, `lower`); `pipeline/validate.py` (`parse_scholarship_id`: `isdigit`); `models/scholarship.py` (`_text`) |
| Selection (`if`, `if-else`, `if-elif-else`) | `pipeline/validate.py` (`check_row`); `pipeline/process.py` (`ProcessStage.run`); `models/scholarship.py` (`display_status`); `models/status.py` (`tracking_status`) |
| Loops (`while`, `for`, `break`, `continue`) | `pipeline/acquire.py` (`AcquireStage.run`: `while True` + `fetchmany` + `break`, `continue`); `pipeline/clean.py` (`for` + `continue`); `pipeline/process.py` (ranking loop) |
| Lists, tuples, dictionaries | `config.WEIGHTS`, `config.DOCUMENT_TYPES` (dicts), `config.REQUIRED_FIELDS`, `config.DECISIONS` (tuples); pipeline records (list of dicts); `pipeline/run.py` (`load_scholarships`: dict lookup table); JSON API responses |
| Functions and modules | One class per pipeline stage in the `pipeline/` package; `services/`, `models/`, `routes/` packages |
| Sets | `pipeline/clean.py` (`check_duplicate`); `pipeline/process.py` (`missing_documents`: set difference); `config.REQUIRED_DOCUMENTS` (frozenset); `Scholarship.target_provinces` |
| Exceptions (custom, `try/except/else/finally`) | `pipeline/exceptions.py` (`PipelineError` family, `ScholarshipError`, `DocumentError`, `PSGCServiceError`, `EmailServiceError`); `pipeline/base.py` (`PipelineStage.execute` uses `try/except/else/finally`); caught in `routes/document_routes.py`, `routes/evaluation_routes.py` (`notify`) |
| File input/output | `pipeline/acquire.py` (`read_csv`); `pipeline/run.py` (`write_report`); `services/documents.py` (`save_upload`, `remove_file`); `scripts/seed.py` (`write_sample_csv`, `_png`); `scripts/export_architecture.py` |
| Recursion | `models/criteria.py` (`total_weight`: base case is a criterion with no children); used by `ProcessStage.compute_score` and `weighted_breakdown` |
| Classes, objects, instance variables, methods, constructors | `models/applicant.py` (`Applicant`); `models/scholarship.py` (`Scholarship`, `from_row` class method); `models/criteria.py` (`Criterion`) |
| Access modifiers | `Applicant._gwa` (protected) and `Applicant.__income` (private, name-mangled); `Scholarship._slots`, `_max_gwa`, `_income_ceiling` read through properties |
| Inheritance and polymorphism | `pipeline/base.py` `PipelineStage` → `AcquireStage`, `ValidateStage`, `CleanStage`, `ProcessStage`, `StoreStage` override `run()`; `models/criteria.py` `Criterion` → four criteria override `score()`, and `IncomeCriterion`/`ResidencyCriterion` extend `__init__` with `super()`; `tests/form_checks.py` `FormChecks` shared by the engineered and slop test classes |
| Git and GitHub | This repository (feature branches and pull requests) |

## 8. RESTful API (Z)

All request and response bodies are JSON (document upload and pipeline run are `multipart/form-data`). Every error uses one format:

```json
{ "error": "GWA must be 1.00 to 5.00" }
```

Status codes used: 200, 201, 204, 302 (pages), 400, 401, 403, 404, 409, 413, 500, 503.
**Roles:** P = public, A = applicant, M = committee member, C = coordinator, Any = any signed-in user.

| Method | Path | Description | Request body | Sample response | Role |
|---|---|---|---|---|---|
| POST | `/api/auth/register` | Create an applicant account and sign in | `name, email, password` | `201 {"id":61,"name":"Ana Cruz","role":"applicant",...}` | P |
| POST | `/api/auth/login` | Sign in | `email, password` | `200 {"id":21,"name":"Hannah Ramos","role":"committee",...}` | P |
| POST | `/api/auth/logout` | Sign out | – | `204` | Any |
| GET | `/api/auth/me` | Current user | – | `200 {"id":21,"role":"committee",...}` / `401` | Any |
| GET | `/api/stats` | Totals for the landing page | – | `{"scholarships":20,"available":16,"total_slots":198,...}` | P |
| GET | `/api/scholarships` | All programs with live status; `?status=Available\|Full Slots\|Closed`, `?q=` | – | `{"scholarships":[{"id":1,"status":"Available","slots":12,"approved":6,...}]}` | P |
| GET | `/api/scholarships/:id` | One program | – | `{"id":1,"title":"Provincial Government Merit Scholarship",...}` / `404` | P |
| POST | `/api/scholarships` | Create a program | `title, sponsor, slots, max_gwa, income_ceiling, target_province, deadline, state, description` | `201 {"id":21,"status":"Available",...}` / `400` | C |
| PUT | `/api/scholarships/:id` | Edit, close or reopen a program | same as POST | `200 {...}` / `409` if slots < approved | C |
| DELETE | `/api/scholarships/:id` | Delete a program without applications | – | `204` / `409` | C |
| GET | `/api/psgc/provinces` | Province list from PSGC (cached) | – | `{"provinces":["Abra",...]}` / `503` | Any |
| GET | `/api/document-types` | Document checklist | – | `{"document_types":[{"doc_type":"gwa_proof","required":true,...}]}` | P |
| POST | `/api/applications` | Apply to a program | `scholarship_id, student_no, name, gwa, income, province, municipality, essay_score` | `201 {"id":44,"status":"pending","tracking_status":"Pending"}` / `400` / `404` / `409` | A |
| GET | `/api/my-applications` | All my applications with status, documents, breakdown | – | `{"applications":[{"tracking_status":"Under Review","documents_missing":[],...}]}` | A |
| GET | `/api/my-application` | My latest application | – | `{...}` / `404` | A |
| PUT | `/api/applications/:id` | Edit my pending application | same as POST | `200 {"id":44,"status":"pending"}` / `409` | A |
| DELETE | `/api/applications/:id` | Withdraw (own) or delete | – | `204` / `403` | A (own), C |
| GET | `/api/applications` | List; `?status=`, `?scholarship_id=` | – | `{"applications":[{...,"tracking_status":"Approved"}]}` | M, C |
| GET | `/api/applications/:id` | One application | – | `{...}` / `404` | M, C |
| POST | `/api/applications/:id/documents` | Upload or replace an image | multipart: `doc_type, file` | `201 {"id":48,"label":"Grade 12 report card or Form 137","size":"1.2 KB","url":"/api/documents/48/file"}` / `400` / `409` | A (own) |
| GET | `/api/applications/:id/documents` | List documents and what is missing | – | `{"documents":[...],"missing":["residency_proof"]}` | A (own), M, C |
| GET | `/api/documents/:id/file` | View the image | – | image bytes / `404` | A (own), M, C |
| DELETE | `/api/documents/:id` | Remove an image while pending | – | `204` / `409` | A (own) |
| GET | `/api/rankings` | Ranked eligible applicants; `?scholarship_id=` adds the program and slot zones | – | see below | M, C |
| GET | `/api/rankings/export` | CSV report of a ranking | – | `text/csv` file | M, C |
| POST | `/api/evaluations` | Record a decision (slot limits enforced) | `application_id, decision (approve\|reject\|hold\|waitlist), remarks` | `201 {"decision":"waitlist","tracking_status":"Waitlisted"}` / `409` | M |
| GET | `/api/evaluations` | Recent decisions | – | `{"evaluations":[...]}` | M, C |
| GET | `/api/audit-log` | Audit trail | – | `{"audit_logs":[{"action":"evaluation",...}]}` | M, C |
| POST | `/api/applications/:id/notify` | In-system notice + email copy | – | `201 {"already_notified":false,"email":{"mode":"simulated"}}` | C |
| GET | `/api/my-notifications` | My notifications | – | `{"notifications":[{"title":"...: Approved","is_read":0}]}` | A |
| POST | `/api/my-notifications/:id/read` | Mark as read | – | `200` / `404` | A |
| POST | `/api/pipeline/run` | Re-screen and re-rank; optional CSV | multipart: `file`, `scholarship_id` | `{"run_id":"run-20261211-134308-ba37","stages":[...],"rejected":[...]}` | C |
| GET | `/api/pipeline/runs` | Last run per stage | – | `{"run_id":"...","stages":[{"stage":"Acquire","status":"done",...}]}` | M, C |
| GET | `/api/health` | Health check | – | `{"status":"ok"}` | P |

**Sample: `GET /api/rankings?scholarship_id=1`** (first item, signed in as `committee01`):

```json
{
  "id": 40, "scholarship_id": 1, "rank": 1, "student_no": "2026-0040",
  "name": "Miguel Villanueva", "gwa": 1.57, "income": 180000.0, "score": 69.67,
  "decision": "approve", "tracking_status": "Approved", "slot_zone": "Within slots",
  "score_breakdown": {
    "gwa": {"points": 42.88, "out_of": 50.0}, "income": {"points": 8.4, "out_of": 30.0},
    "residency": {"points": 10.0, "out_of": 10.0}, "essay": {"points": 8.4, "out_of": 10.0}
  }
}
```

**Sample: `GET /api/scholarships/1`:**

```json
{
  "id": 1, "title": "Provincial Government Merit Scholarship", "sponsor": "Provincial Government",
  "slots": 12, "approved": 6, "remaining_slots": 6, "applicants": 18, "status": "Available",
  "state": "open", "max_gwa": 1.75, "income_ceiling": 250000.0, "target_province": "Pangasinan",
  "deadline": "2027-02-04"
}
```

## 9. External APIs (Z)

| API | Link | Used for | Key | Failure handling |
|---|---|---|---|---|
| PSGC (Philippine Standard Geographic Code) | https://psgc.gitlab.io/api/ | Province dropdown and residency check | No | 5 s timeout, `raise_for_status()`, 24-hour cache; when it is down the form switches to a typed province and the application is still accepted |
| Resend | https://resend.com/docs | Email copy of committee decisions | Optional (`EMAIL_API_KEY` in `.env`) | 8 s timeout; **simulated** when the key is empty; an email failure never blocks the in-system notification |

Both are called only from the backend (`services/psgc.py`, `services/email.py`) and are replaced with `unittest.mock.patch` in tests.

**Payments:** not used. The system does not collect money.

## 10. Installation and run (D)

```bash
git clone https://github.com/ziinigang/cs05-scholarship-screening-ranking.git
cd cs05-scholarship-screening-ranking
python -m venv .venv
```

Activate the virtual environment:

| Shell | Command |
|---|---|
| Windows PowerShell | `.venv\Scripts\Activate.ps1` |
| Windows Command Prompt | `.venv\Scripts\activate.bat` |
| macOS / Linux | `source .venv/bin/activate` |

```bash
pip install -r requirements.txt
pip list                                   # confirm the installed modules (section 4)
copy .env.example .env                     # macOS/Linux: cp .env.example .env
python -m unittest discover -s tests -v    # all 128 tests must pass
python -m scripts.seed                     # sample data (also runs automatically on an empty database)
python -m pipeline.run                     # run the pipeline from the command line
python -m flask --app app run --debug --port 5050
```

Open http://127.0.0.1:5050. Production start command: `gunicorn wsgi:app`.

Optional: `python -m scripts.export_architecture` rewrites `docs/architecture.html`; `python -m unittest discover -s ai-slop -p "test_*.py" -v` runs the form checks against the slop version (section 15).

## 11. Environment variables (D)

| Name | Purpose | Example (`.env.example`) |
|---|---|---|
| `SECRET_KEY` | Signs the session cookie | `change-me` |
| `DATABASE_PATH` | SQLite file; uploaded images go to an `uploads/` folder next to it | `data/app.db` |
| `EMAIL_API_KEY` | Resend API key; empty = simulated email | *(blank)* |
| `EMAIL_FROM` | Sender address for emails | `onboarding@resend.dev` |

`.env` is ignored by Git; never commit real keys.

## 12. Database setup and sample data (D)

Schema: `db.py` (version 2). Older databases are upgraded in place by `init_db`, which rebuilds changed tables and keeps their rows.

```mermaid
erDiagram
  users ||--o{ applications : "submits"
  scholarships ||--o{ applications : "receives"
  applications ||--o{ documents : "has"
  applications ||--o{ evaluations : "decided by"
  users ||--o{ evaluations : "committee member"
  applications ||--o{ notifications : "about"
  users ||--o{ notifications : "receives"
  users ||--o{ audit_log : "performs"
  scholarships {
    int id PK
    text title
    text sponsor
    int slots
    real max_gwa
    real income_ceiling
    text target_province
    text deadline
    text status "open | closed"
  }
  applications {
    int id PK
    int scholarship_id FK
    int user_id FK "null = CSV import"
    text student_no "unique per scholarship"
    real gwa
    real income
    text status "pending | eligible | ineligible"
    real score
    int rank "within the scholarship"
    text reason
  }
  documents {
    int id PK
    int application_id FK
    text doc_type "gwa_proof | residency_proof | income_proof"
    text stored_name
    int size_bytes
  }
  evaluations {
    int id PK
    int application_id FK
    int committee_id FK
    text decision "approve | reject | hold | waitlist"
  }
```

Other tables: `users` (role: applicant, committee, coordinator; hashed passwords), `notifications`, `audit_log`, `pipeline_runs`, and the view `latest_decisions`.

Seed with `python -m scripts.seed` (safe to run again). The app also seeds itself when the database is empty, which happens after every restart on Render's free plan.

| Item | Count |
|---|---:|
| Applicant users | 20 |
| Committee users | 20 |
| Coordinator users | 20 |
| Scholarships | 20 (16 Available, 1 Full Slots, 3 Closed) |
| Applications | 43 |
| Documents (images) | 47 |
| Evaluations | 43 |
| Notifications | 22 |
| Audit log | 85 |

The sample CSV `data/raw/applications_sample.csv` has 44 rows over six programs; 4 bad rows are rejected on purpose (missing name, GWA 7.50, negative income, duplicate student number).

### Sample test accounts

Password for all: `Test@1234` (test data only).

| Account | Use it to see |
|---|---|
| `applicant01@scholar.test` | A fresh applicant with no applications: apply from scratch |
| `applicant02@scholar.test` | Two applications: one screened, one Pending with a missing document |
| `applicant03@scholar.test` … `applicant20@scholar.test` | Applicants with decided applications and notifications |
| `committee01@scholar.test` | Rankings, documents, decisions, waitlist and slot limit |
| `coordinator01@scholar.test` | Manage scholarships, run the pipeline, send notifications |

## 13. Testing (J)

```bash
python -m unittest discover -s tests -v
```

**Result: 128 tests, all passing.** Saved output: [`docs/test-results.txt`](docs/test-results.txt) (`2> docs/test-results.txt`).

| Test file | Covers |
|---|---|
| `test_pipeline.py` | Every stage with positive, negative and boundary cases (empty CSV, unreadable CSV, GWA 1.00/5.00/5.01, essay 0/100/100.5, income 0 and 250,000/250,001, duplicates per program, upsert, failed stage status), per-program rules and ranks, report file, `assertRaises` for every pipeline exception |
| `test_models_criteria.py` | Scoring classes, recursion, protected/private attributes, overridden methods |
| `test_scholarships.py` | `Scholarship` model (Available/Full/Closed, deadline boundary, own rules), `ScholarshipError`, coordinator CRUD, role checks, applying to several programs, closed/full programs refused |
| `test_documents.py` | Image signature checks, size limit boundary, `DocumentError`, upload/replace/delete, privacy (other applicants get 404), staff view, missing documents keep an application Pending, locked after screening |
| `test_status_and_slots.py` | The five tracking statuses, slot limit (409), waitlist, CSV export, applicant monitoring, email failure path, page guards and 404 pages |
| `test_api.py`, `test_auth_applicant_api.py` | Auth, roles, applicant workflow, evaluations rules, notifications, pipeline endpoints |
| `test_services.py` | PSGC and Resend with mocked network: success, timeout, bad payload, simulated and live email |
| `test_db_seed.py` | 20+ users per role, 20+ rows per main table, hashed passwords, repeat seeding, unique constraint |
| `test_form_quality.py` | The nine shared form checks against the engineered form (section 15) |

![Test results](docs/screenshots/test-results.png)

## 14. Deployment (D)

- **Platform:** Render free web service, configured by `render.yaml`.
- **Steps:** connect the GitHub repository on Render → Blueprint uses `render.yaml` → build `pip install -r requirements.txt` → start `gunicorn wsgi:app` → set `EMAIL_API_KEY` in the dashboard if live email is wanted.
- **Live URL:** https://cs05-scholarship-screening-ranking.onrender.com

**Free-tier limits we ran into**

| Limit | Effect | What we did |
|---|---|---|
| No permanent disk | The SQLite file and uploaded images are reset on every restart or deploy | `create_app` seeds the database (and sample document images) when it is empty |
| Sleeps after 15 minutes without traffic | The first request takes about a minute | Open the live URL a few minutes before presenting |
| Missing `gunicorn` at first | The start command failed | Added `gunicorn` to `requirements.txt` (PR #5) |

## 15. AI slop vs. engineered comparison (Z)

The unreviewed one-prompt version is kept in [`ai-slop/`](ai-slop/) (never deployed). The `/compare` page shows both versions side by side. Process: [`docs/ai-slop-guide.md`](docs/ai-slop-guide.md).

| Desktop (1280 × 800) | Phone (390 × 844) |
|---|---|
| **Before:** ![Slop desktop](static/compare/slop-desktop.png) | **Before:** ![Slop phone](static/compare/slop-phone.png) |
| **After:** ![Engineered desktop](static/compare/engineered-desktop.png) | **After:** ![Engineered phone](static/compare/engineered-phone.png) |

**One feature before and after: the application form.**

| Row | AI slop | Engineered (this system) |
|---|---|---|
| Code structure | One HTML file with inline CSS and script; no backend | Flask blueprints (`routes/`), `services/`, `models/`, a five-stage `pipeline/` |
| Readability | Hard-coded province list and limits inside the page | Rules and limits in `config.py`; small functions with docstrings |
| Validation | Only a GWA range check in the browser | Browser checks plus server-side `check_row` on every POST/PUT; image signature and size checks |
| Error handling | `alert()` pop-up; says "submitted successfully" although nothing is saved | One `{"error": ...}` format, custom exceptions, inline messages, focus moves to the bad field, PSGC fallback |
| Security | No accounts; nothing stored | Hashed passwords, role checks on every endpoint and page, `?` placeholders, private document URLs |
| Accessibility | Labels only; no live region | Labels, `role="alert"` messages, visible focus ring, keyboard-usable tabs and dialogs, light and dark mode |
| Responsiveness | Single centered column | Grid layouts, off-canvas sidebar, tested at 390 px |
| Performance | Nothing cached | PSGC cached 24 h; indexes on applications, evaluations, notifications; self-hosted fonts |
| Tests | None | 128 unittest cases; external calls mocked |
| Documentation | None | This README, architecture page, pipeline diagram |

**Proof with tests.** `tests/form_checks.py` holds nine checks (labels, student number, municipality, image uploads for GWA and residency, live region, no `alert()`, annual income wording, server rejects GWA 9, server rejects an empty name). The same class runs against both versions:

| Version | Command | Result |
|---|---|---|
| Engineered | `python -m unittest tests.test_form_quality -v` | **9 / 9 pass** |
| AI slop | `python -m unittest discover -s ai-slop -p "test_*.py" -v` | **8 of 9 fail** (only the label check passes); saved in [`docs/slop-test-results.txt`](docs/slop-test-results.txt) |

## 16. AI usage disclosure (Z)

The group used **ChatGPT** and **Claude** as assistants:

- **ChatGPT:** code suggestions, debugging help, explanations of Python and Flask concepts, documentation drafts.
- **Claude:** the multiple-scholarship redesign (scholarship management, document uploads, per-program ranking and slot limits, status tracking), the forest green and gold UI redesign, new unit tests, the form-quality comparison tests, screenshots and this README update.
- **AI slop sample:** the `ai-slop/` form was generated from a single short prompt and kept unreviewed on purpose.

The group reviewed, ran and tested every AI-generated change, and every member can explain the final code. The group takes full responsibility for the submitted work.

## 17. Contributors

| Name | GitHub | Contributions |
|---|---|---|
| Danica Aballe Cabuay | [@danieclarence](https://github.com/danieclarence) | Database development, seed data, deployment configuration, architecture documentation, and Render deployment fix (PR #4 and PR #5) |
| Joseph Jr. Ramos Molina | [@jooo-zip](https://github.com/jooo-zip) | Pipeline development, scoring system, automated tests, and Mermaid pipeline diagram |
| Zheena Collene Velarde Molano | [@ziinigang](https://github.com/ziinigang) | GitHub repository creation, API development, login functionality, front-end development, external API integration, AI slop comparison, and AI usage documentation |

---

## Appendix: ELEC4 requirements checklist

How this system meets each item of *ELEC4 Python Case Study Project: Requirements and Guides (SY 2026-2027)*.

| Guide section | Requirement | Status | Where |
|---|---|---|---|
| 1.1 | Working deployed system, 20+ users per role, 20+ records per main table | ✅ (redeploy after merging) | Section 14; seed counts in section 12 |
| 1.2 / 3 | Local run: venv, `pip install`, `pip list`, tests, Flask server | ✅ | Section 10 |
| 1.3 / 4 | `python -m unittest discover -s tests -v` passes | ✅ 128 tests | Section 13 |
| 4 | Each stage: positive, negative and boundary tests | ✅ | `tests/test_pipeline.py` (`TestStageEdgeCases`) |
| 4 | Class methods incl. inherited/overridden | ✅ | `test_models_criteria.py`, `test_scholarships.py`, `test_pipeline.py` |
| 4 | `assertRaises` for every custom exception | ✅ | `AcquireError`, `MissingFieldError`, `InvalidGWAError`, `InvalidIncomeError`, `InvalidScoreError`, `InvalidScholarshipError`, `DuplicateApplicationError`, `ScholarshipError`, `DocumentError`, `PSGCServiceError`, `EmailServiceError` |
| 4 | API tests with the Flask test client | ✅ | `test_api.py`, `test_auth_applicant_api.py`, `test_scholarships.py`, `test_documents.py`, `test_status_and_slots.py` |
| 4 | External calls mocked | ✅ | `test_services.py`, `tests/helpers.py` |
| 4 | Saved test output + screenshot | ✅ | `docs/test-results.txt`, `docs/screenshots/test-results.png` |
| 1.4 / 2 | Every syllabus topic in working code, mapped in README | ✅ | Section 7 |
| 1.5 / 5 | Pipeline stages, run log, Mermaid in README and `docs/pipeline.md`, Pipeline page | ✅ | Section 6, `/pipeline` |
| 1.6 / 6 | RESTful API, JSON, status codes, validation on every POST/PUT, one error format, endpoint table with sample responses | ✅ | Section 8 |
| 1.7 / 7 | External API with timeout, friendly failure, cache, documented | ✅ | Section 9 |
| 1.8 / 8 | Payments | Not applicable (no money collected) | Section 9 |
| 1.9 / 9 | UI before/after, one feature before/after, comparison table, tests on both versions, Compare page | ✅ | Section 15, `/compare`, `ai-slop/` |
| 1.10 / 11 | Architecture page in the system and `docs/architecture.html`, legend, layers, deployment, pipeline, 2+ flows, not-built note, light/dark, phone | ✅ | `/architecture`, `docs/architecture.html` |
| 3 | `data/raw/` sample CSV with 20+ rows, `data/processed/` output | ✅ | `data/raw/applications_sample.csv` (44 rows), `data/processed/last_run_report.csv` |
| 3 | `.env.example`, `.gitignore`, no secrets | ✅ | Section 11 |
| 1.11 / 12 | Every member a contributor with real commits, feature branches, PRs | ⚠️ Team action | Each member commits their own part from their own GitHub account (see note below) |
| 13 | README with all 17 sections in order | ✅ | This file |
| 14 | Deployed, start command, env vars, free-tier notes | ✅ | Section 14 |

> **Note for the team (section 12 of the guide):** GitHub only credits commits made from each member's own account. Split this update into feature branches (for example `feat/scholarship-programs`, `feat/document-uploads`, `feat/ui-redesign`, `test/coverage`, `docs/readme`), have each member commit and open the pull request for the part they will present, and review each other's pull requests before merging.
