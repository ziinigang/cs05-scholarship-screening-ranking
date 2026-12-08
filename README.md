
# Scholarship Application Screening and Ranking

> ELEC4-B Group 2 · CS-05 · Pangasinan State University · BSIT IV · SY 2026-2027  
> Section owners: **D** = Danica, **J** = Joseph, **Z** = Zheena. Replace every TODO before presenting.

## 1. Title, description, live URL (D)

Python/Flask system that screens scholarship applications against eligibility rules, scores them with a weighted formula and ranks them for a committee.

- Live URL: **TODO (after deploying on Render)**
- Repository: **TODO**

## 2. Problem statement, objectives, intended users (D)

**Problem.** Scholarship committees screen hundreds of applications by hand, which is slow and inconsistent.

**Objectives.** (1) Collect applications online; (2) apply the same eligibility rules to everyone; (3) compute a transparent weighted score and a ranked list; (4) keep an audit trail of committee decisions.

**Users.** Applicants, committee members, coordinator.

## 3. Features (Z)

The system includes the following features:

- User registration and login with role-based access for applicants, committee members, and coordinators.
- Applicant application form with input validation and options to edit or delete pending applications.
- Automatic eligibility checking, weighted scoring, and applicant ranking with tie-breakers.
- CSV upload and pipeline execution with validation, processing, and rejected records with reasons.
- Committee dashboard for viewing rankings, recording decisions, and maintaining an audit log.
- Result notifications through email, with simulated sending when no Resend API key is configured.

### System Screenshots

**1. Login Page**

![Login page](docs/screenshots/login.png)

**2. Registration Page**

![Registration page](docs/screenshots/register.png)

**3. Applicant Application Form**

![Application form](docs/screenshots/application-form.png)

**4. Committee Dashboard**

![Committee dashboard](docs/screenshots/dashboard.png)

**5. Pipeline Page**

![Pipeline page](docs/screenshots/pipeline.png)

## 4. Tech stack (D)

Python 3.11+, Flask 3.0.3, SQLite, HTML/CSS/JavaScript with Jinja templates, unittest, gunicorn, hosted on Render.

Installed Python modules (match `requirements.txt`; confirm with `pip list`): Flask==3.0.3, gunicorn==22.0.0, requests==2.32.3 (plus their dependencies, e.g. Werkzeug, Jinja2).

## 5. System architecture (D)

Open `/architecture` on the live site or `docs/architecture.html`. Layers: Users → Hosting → Frontend → Backend → Data → External APIs.

## 6. Pipeline (J)

```mermaid
flowchart LR
    A[Acquire: CSV upload + stored applications] --> B[Validate]
    B -->|valid| C[Clean]
    B -->|invalid| X[Rejected with reason]
    C -->|duplicate student no.| X
    C --> D[Process: eligibility, weighted score, rank]
    D --> E[(SQLite)]
    E --> F[REST API /api/rankings]
    F --> G[Committee dashboard]
```

Run: `python -m pipeline.run`. Stage details (file, input, output) are in `docs/pipeline.md`.

| Stage | What it does |
|---|---|
| Acquire | Reads the CSV and also re-reads applications already stored in the database. A CSV row wins over a stored row with the same student number. |
| Validate | Rejects a row with a clear reason: missing required field, GWA not 1.00 to 5.00, negative income, or essay score not 0 to 100. |
| Clean | Trims and normalizes text and rejects duplicate student numbers. |
| Process | Applies the eligibility rules, computes the weighted score and ranks eligible applicants. Ineligible applicants are kept with a reason but get no rank. |
| Store | Saves the rows to SQLite (upsert by student number) and the per-stage log to `pipeline_runs`. |

Every stage records records in, records out, rejected rows, status and run time. Rejected rows are returned with the stage name and reason.

**Scoring:** GWA 50%, family income 30%, residency 10%, essay 10% (`config.WEIGHTS`).

**Eligibility:** GWA of 2.00 or lower and family income of PHP 250,000 or lower.

**Ties:** lower family income first, then earlier in the input order (submission order).


## 7. Course topics map (J)

| Topic | File and function |
|---|---|
| Variables, arithmetic operators, comments | `models/criteria.py` `GWACriterion.score`, `IncomeCriterion.score`; `pipeline/process.py` `compute_score` |
| Strings and string methods | `pipeline/clean.py` `CleanStage.run` (`strip`, `split`, `title`) |
| Selection (if, elif, else) | `pipeline/validate.py` `check_row`; `pipeline/process.py` `eligibility_reason` |
| Loops (for, while, break, continue) | `pipeline/clean.py` (`for` + `continue`); `pipeline/acquire.py` `AcquireStage.run` (`while True` reads the database in batches of 100 and `break`s when there are no more rows)  |
| Lists, tuples, dictionaries | `pipeline/` stages pass lists of dicts; `config.WEIGHTS`; `routes/application_routes.py` `_clean_fields` returns a tuple |
| Functions and modules | One function/class per stage in `pipeline/`; code split into packages |
| Sets | `pipeline/clean.py` (`seen` set for duplicates); `config.TARGET_PROVINCES` |
| Exceptions | `pipeline/exceptions.py`; raised in `validate.py`, caught in `ValidateStage.run`, shown by the API as `{"error": ...}` |
| File I/O | `pipeline/acquire.py` (read CSV); `scripts/seed.py` (write CSV) |
| Recursion | `models/criteria.py` `total_weight` (base case: node with no children) |
| Classes, objects, constructors, access modifiers | `models/applicant.py` (`_gwa`, `__income`) |
| Inheritance and polymorphism | `pipeline/base.py` `PipelineStage` (subclasses override `run`); `models/criteria.py` `Criterion` (subclasses override `score`) |
| Git and GitHub | This repository |

## 8. RESTful API (Z)

All errors use `{"error": "message"}`. Roles: A = applicant, M = committee, C = coordinator.

| Method | Path | Description | Body | Role |
|---|---|---|---|---|
| POST | /api/auth/register | Create applicant account (201) | name, email, password | public |
| POST | /api/auth/login | Login (200, 400, 401) | email, password | public |
| POST | /api/auth/logout | Logout (204) | none | any |
| GET | /api/auth/me | Current user | none | any |
| GET | /api/psgc/provinces | Province list (503 if API down) | none | any |
| POST | /api/applications | Submit application (201, 400, 409) | student_no, name, gwa, income, province, municipality, essay_score | A |
| GET | /api/my-application | Own application | none | A |
| PUT | /api/applications/:id | Edit own pending application | same as POST | A |
| DELETE | /api/applications/:id | Delete (204, 403, 404) | none | A (own), C |
| GET | /api/applications | List, `?status=` filter | none | M, C |
| GET | /api/applications/:id | One application | none | M, C |
| GET | /api/rankings | Ranked eligible applicants | none | M, C |
| POST | /api/evaluations | Record decision (201, 400, 404) | application_id, decision, remarks | M |
| GET | /api/evaluations | Recent decisions | none | M, C |
| POST | /api/applications/:id/notify | Send result notice (502 if email down) | email | C |
| POST | /api/pipeline/run | Re-score and re-rank; optional CSV `file` upload | multipart | C |
| GET | /api/pipeline/runs | Last run per stage | none | M, C |
| GET | /api/health | Health check | none | public |

### Sample API Responses

**1. Health Check**

`GET /api/health`

```json
{
  "status": "ok"
}
```

**2. Current Authenticated User**

`GET /api/auth/me`

```json
{
  "email": "coordinator01@scholar.test",
  "id": 41,
  "name": "Hannah Castillo",
  "role": "coordinator"
}
```

**3. Applicant Rankings**

`GET /api/rankings`

```json
{
  "rankings": [
    {
      "gwa": 1.44,
      "id": 33,
      "income": 80000.0,
      "name": "Hannah Garcia",
      "province": "Pangasinan",
      "rank": 1,
      "score": 82.7,
      "student_no": "2026-0033"
    },
    {
      "gwa": 1.62,
      "id": 11,
      "income": 105000.0,
      "name": "Hannah Mendoza",
      "province": "Pangasinan",
      "rank": 2,
      "score": 78.95,
      "student_no": "2026-0011"
    }
  ]
}
```

*The rankings response shows the first two records as an example. The actual endpoint returns 15 records.*

## 9. External APIs (Z)

| API | Link | Used for | Key |
|---|---|---|---|
| PSGC (provinces) | https://psgc.gitlab.io/api/ | Province dropdown and residency check; cached 24 hours; timeout 5 s | No |
| Resend (email) | https://resend.com/docs | Result notices; timeout 8 seconds; simulated when `EMAIL_API_KEY` is empty | Yes (`.env`) |

Payments: not used in this case study.

## 10. Installation and run (D)

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
# source .venv/bin/activate

pip install -r requirements.txt
pip list
python -m scripts.seed
python -m unittest discover -s tests -v
python -m pipeline.run
python -m flask --app app run --debug --port 5050

# http://127.0.0.1:5050
```

Production start command: `gunicorn wsgi:app`.

## 11. Environment variables (D)

| Name | Purpose |
|---|---|
| SECRET_KEY | Signs the login session cookie |
| DATABASE_PATH | SQLite file path |
| EMAIL_API_KEY | Resend key (leave empty to simulate) |
| EMAIL_FROM | Sender address for emails |

## 12. Database setup and sample data (D)

Schema: `db.py`. Seed: `python -m scripts.seed` (also runs automatically when the database is empty).

| Item | Count |
|---|---|
| Applicant users | 20 |
| Committee users | 20 |
| Coordinator users | 20 |
| Scholarships | 20 |
| Applications | 40 (from a sample CSV of 44 rows; 4 are rejected on purpose) |
| Evaluations | 20 |
| audit_log | 20 |

Test accounts (sample data only), password `Test@1234`:

- `applicant01@scholar.test`
- `committee01@scholar.test`
- `coordinator01@scholar.test`

ERD: **TODO** (screenshot or diagram).

## 13. Testing (J)

Run all tests: `python -m unittest discover -s tests -v`

Result: **52 tests, all passing**. Saved output: `docs/test-results.txt`.

| Test file | Covers |
|---|---|
| `test_pipeline.py` | Every stage: positive, negative and boundary cases (GWA 1.00/5.00, GWA 2.00 vs 2.01), duplicates, ranking and income tie-break, missing file, overridden `run()` |
| `test_models_criteria.py` | Scoring classes and overridden `score()`, recursion in `total_weight`, access modifiers |
| `test_api.py`, `test_auth_applicant_api.py` | API endpoints with Flask's test client: login, roles (401/403/404/409), applicant workflow, pipeline run |
| `test_services.py` | PSGC and email calls, mocked with `unittest.mock.patch` (success, timeout, bad payload, failure) |
| `test_db_seed.py` | At least 20 users per role, 20 records per main table, hashed passwords, seed can run twice |

Every custom exception is tested through the pipeline and service tests.

Save output: `python -m unittest discover -s tests -v 2> docs/test-results.txt`

Screenshot: `docs/screenshots/test-results.png`.


## 14. Deployment (D)

Platform: Render free web service (`render.yaml`).

Build command: `pip install -r requirements.txt`

Start command: `gunicorn wsgi:app`

Add the variables from Section 11. The free plan has no permanent disk, so the app seeds itself when the database is empty.

Limits we ran into: **TODO**.

## 15. AI slop vs. engineered comparison (Z)

See `docs/ai-slop-guide.md` for the comparison process and the `/compare` page for the visual results.

**Desktop comparison (1280 × 800)**

![AI slop desktop](static/compare/slop-desktop.png)

![Engineered desktop](static/compare/engineered-desktop.png)

**Mobile comparison (390 × 844)**

![AI slop mobile](static/compare/slop-phone.png)

![Engineered mobile](static/compare/engineered-phone.png)

## 16. AI usage disclosure (Z)

The group used **ChatGPT** and **Claude** as AI assistance tools during the development of the system. These tools were used to generate code suggestions, assist with debugging, explain programming concepts, prepare documentation, and suggest improvements to the system. The group reviewed, tested, and modified the AI-generated outputs to ensure they met the project requirements and worked as intended. The group takes full responsibility for the final implementation and submitted work.

## 17. Contributors (D)

| Name | GitHub | Role |
|---|---|---|
| Danica Aballe Cabuay | TODO | Leader: repo, database, seed, deployment, architecture page |
| Joseph Jr. Ramos Molina | TODO | Pipeline, scoring, tests, Mermaid diagram |
| Zheena Collene Velarde Molano | ziinigang | API, login, front end, external APIs, AI slop comparison |
