
# Scholarship Application Screening and Ranking

> Pangasinan State University · BS Information Technology IV-B · ELEC 4 (Python) · CS-05 · Group 2 · SY 2026-2027
>
> Section owners: **D** = Danica, **J** = Joseph, **Z** = Zheena.

## 1. Title, description, and live URL (D)

The Scholarship Application Screening and Ranking System is a Python/Flask web application that screens scholarship applications against eligibility rules, calculates weighted scores, and ranks applicants for the scholarship committee.

- **Live URL:** https://cs05-scholarship-screening-ranking.onrender.com
- **Repository:** https://github.com/ziinigang/cs05-scholarship-screening-ranking

## 2. Problem statement, objectives, and intended users (D)

**Problem.** Scholarship committees screen hundreds of applications manually, which can be slow and inconsistent.

**Objectives.**
1. Collect scholarship applications online.
2. Apply the same eligibility rules to all applicants.
3. Calculate transparent weighted scores and generate a ranked list.
4. Maintain an audit trail of committee decisions.

**Intended users.** Applicants, committee members, and coordinators.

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

- Python 3.11+
- Flask 3.0.3
- SQLite
- HTML, CSS, and JavaScript
- Jinja templates
- unittest
- Gunicorn 22.0.0
- Render hosting

The installed Python packages are listed in `requirements.txt`.

## 5. System architecture (D)

The system architecture can be viewed through the `/architecture` page on the live website or in `docs/architecture.html`.

The system is organized into the following layers:

**Users → Hosting → Frontend → Backend → Data → External APIs**

The architecture documentation also presents the application's deployment setup, database structure, and external API connections.

## 6. Pipeline (J)

The system uses a multi-stage pipeline to validate, process, score, and rank scholarship applications.

### Pipeline Flowchart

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

**Run the pipeline:**

```bash
python -m pipeline.run
```

Stage details are available in `docs/pipeline.md`.

| Stage | What it does |
|---|---|
| Acquire | Reads the CSV and applications already stored in the database. A CSV row takes priority over a stored row with the same student number. |
| Validate | Rejects rows with missing required fields, GWA outside 1.00 to 5.00, negative income, or essay scores outside 0 to 100. |
| Clean | Trims and normalizes text and rejects duplicate student numbers. |
| Process | Applies eligibility rules, calculates weighted scores, and ranks eligible applicants. Ineligible applicants are kept with a reason but receive no rank. |
| Store | Saves records to SQLite and records the per-stage log in `pipeline_runs`. |

Every stage records the number of records received, processed, and rejected, along with its status and runtime. Rejected rows include the stage name and reason.

**Scoring weights:**

- GWA: 50%
- Family income: 30%
- Residency: 10%
- Essay: 10%

The weights are defined in `config.WEIGHTS`.

**Eligibility requirements:**

- GWA of 2.00 or lower.
- Family income of PHP 250,000 or lower.

**Tie-breaking rule:** Applicants with lower family income are prioritized. If applicants still have the same result, the earlier input order is used.

## 7. Course topics map (J)

| Topic | File and function |
|---|---|
| Variables, arithmetic operators, and comments | `models/criteria.py`, scoring methods of `GWACriterion`, `IncomeCriterion`, `ResidencyCriterion`, and `EssayCriterion`; `pipeline/process.py`, `compute_score` |
| Strings and string methods | `pipeline/clean.py`, `CleanStage.run` |
| Selection statements | `pipeline/validate.py`, `check_row`; `pipeline/process.py`, `eligibility_reason` |
| Loops | `pipeline/clean.py`; `pipeline/acquire.py`, `AcquireStage.run` |
| Lists, tuples, and dictionaries | Pipeline stages, `config.WEIGHTS`, `config.REQUIRED_FIELDS`, and `routes/application_routes.py` |
| Functions and modules | Functions and classes in the `pipeline/` package |
| Sets | `pipeline/clean.py`, duplicate checking; `config.TARGET_PROVINCES` |
| Exceptions | `pipeline/exceptions.py` and exception handling in the pipeline |
| File I/O | `pipeline/acquire.py` for CSV reading; `scripts/seed.py` for CSV writing |
| Recursion | `models/criteria.py`, `total_weight` |
| Classes, objects, and constructors | `models/applicant.py`, `Applicant`; `models/criteria.py`, `Criterion` and its subclasses |
| Inheritance and polymorphism | `models/criteria.py`, `Criterion` and its subclasses overriding `score()`; `pipeline/base.py`, `PipelineStage` |
| Git and GitHub | This project repository |

## 8. RESTful API (Z)

All errors use the following general format:

```json
{
  "error": "message"
}
```

**User roles:**
- A = Applicant
- M = Committee member
- C = Coordinator

### API Endpoints

| Method | Path | Description | Body | Role |
|---|---|---|---|---|
| POST | `/api/auth/register` | Create applicant account | name, email, password | Public |
| POST | `/api/auth/login` | Log in | email, password | Public |
| POST | `/api/auth/logout` | Log out | None | Any |
| GET | `/api/auth/me` | Get current user | None | Any |
| GET | `/api/psgc/provinces` | Get province list | None | Any |
| POST | `/api/applications` | Submit application | student_no, name, gwa, income, province, municipality, essay_score | A |
| GET | `/api/my-application` | View own application | None | A |
| PUT | `/api/applications/:id` | Edit own pending application | Same as POST | A |
| DELETE | `/api/applications/:id` | Delete application | None | A (own), C |
| GET | `/api/applications` | List applications, with optional `?status=` filter | None | M, C |
| GET | `/api/applications/:id` | View one application | None | M, C |
| GET | `/api/rankings` | View ranked eligible applicants | None | M, C |
| POST | `/api/evaluations` | Record committee decision | application_id, decision, remarks | M |
| GET | `/api/evaluations` | View recent decisions | None | M, C |
| POST | `/api/applications/:id/notify` | Send result notification | email | C |
| POST | `/api/pipeline/run` | Re-score and re-rank, with optional CSV upload | multipart | C |
| GET | `/api/pipeline/runs` | View latest pipeline stage runs | None | M, C |
| GET | `/api/health` | Health check | None | Public |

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

The rankings response above shows two example records.

## 9. External APIs (Z)

| API | Link | Used for | API Key |
|---|---|---|---|
| PSGC | https://psgc.gitlab.io/api/ | Province dropdown and residency checking; cached for 24 hours with a 5-second timeout | No |
| Resend | https://resend.com/docs | Result email notifications; 8-second timeout; simulated when `EMAIL_API_KEY` is empty | Optional, configured through environment variables |

**Payments:** Not used in this project.

## 10. Installation and run (D)

### Requirements

- Python 3.11 or later
- pip

### Setup

Create a virtual environment:

```bash
python -m venv .venv
```

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

**Windows Command Prompt:**

```cmd
.venv\Scripts\activate.bat
```

**macOS/Linux:**

```bash
source .venv/bin/activate
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

Seed the database:

```bash
python -m scripts.seed
```

Run the tests:

```bash
python -m unittest discover -s tests -v
```

Run the pipeline:

```bash
python -m pipeline.run
```

Start the development server:

```bash
python -m flask --app app run --debug --port 5050
```

Open the application at:

http://127.0.0.1:5050

**Production start command:**

```bash
gunicorn wsgi:app
```

## 11. Environment variables (D)

| Name | Purpose |
|---|---|
| `SECRET_KEY` | Signs the login session cookie |
| `DATABASE_PATH` | Sets the SQLite database file path |
| `EMAIL_API_KEY` | Resend API key; leave empty to use simulated sending |
| `EMAIL_FROM` | Sender address for email notifications |

Sensitive values should be stored in environment variables and should not be committed to the repository.

## 12. Database setup and sample data (D)

The database schema is defined in `db.py`.

Seed the database using:

```bash
python -m scripts.seed
```

The application also seeds the database automatically when it is empty.

| Item | Count |
|---|---:|
| Applicant users | 20 |
| Committee users | 20 |
| Coordinator users | 20 |
| Scholarships | 20 |
| Applications | 40 |
| Evaluations | 20 |
| Audit log | 20 |

The application records are based on a sample CSV containing 44 rows, with 4 rows rejected intentionally during processing.

### Sample Test Accounts

These accounts are for sample data and testing only.

**Password:** `Test@1234`

- Applicant: `applicant01@scholar.test`
- Committee: `committee01@scholar.test`
- Coordinator: `coordinator01@scholar.test`

## 13. Testing (J)

Run all tests using:

```bash
python -m unittest discover -s tests -v
```

**Test result:** 52 tests, all passing.

Saved output: `docs/test-results.txt`.

### Test Coverage

| Test file | Covers |
|---|---|
| `test_pipeline.py` | Pipeline stages, validation, boundary cases, duplicates, ranking, income tie-breaks, missing files, and overridden methods |
| `test_models_criteria.py` | Scoring classes, recursion, and protected/private attribute conventions |
| `test_api.py`, `test_auth_applicant_api.py` | API endpoints, login, role permissions, applicant workflow, and pipeline execution |
| `test_services.py` | PSGC and email API calls, including success, timeout, invalid payload, and failure cases |
| `test_db_seed.py` | Sample users, database records, hashed passwords, and repeated seeding |

Custom exceptions are also tested through the pipeline and service tests.

To save the test output:

```bash
python -m unittest discover -s tests -v > docs/test-results.txt 2>&1
```

### Test Results Screenshot

![Test results](docs/screenshots/test-results.png)

## 14. Deployment (D)

The application is deployed using a Render web service configured through `render.yaml`.

**Build command:**

```bash
pip install -r requirements.txt
```

**Start command:**

```bash
gunicorn wsgi:app
```

The required environment variables from Section 11 must be configured in the Render service settings.

The project uses Render's free web service plan. The free plan does not provide a permanent disk by default, so SQLite data stored on the service's local filesystem may be lost after a restart or redeployment. The application seeds the database when it is empty.

**Live application:** https://cs05-scholarship-screening-ranking.onrender.com

The Gunicorn dependency was added to `requirements.txt` through PR #5 to fix the deployment error where the Gunicorn command could not be found.

## 15. AI slop vs. engineered comparison (Z)

The project includes a comparison between an AI-generated interface and an engineered interface.

See `docs/ai-slop-guide.md` for the comparison process and the `/compare` page for the visual results.

### Desktop Comparison (1280 × 800)

**AI slop desktop**

![AI slop desktop](static/compare/slop-desktop.png)

**Engineered desktop**

![Engineered desktop](static/compare/engineered-desktop.png)

### Mobile Comparison (390 × 844)

**AI slop mobile**

![AI slop mobile](static/compare/slop-phone.png)

**Engineered mobile**

![Engineered mobile](static/compare/engineered-phone.png)

## 16. AI usage disclosure (Z)

The group used **ChatGPT** and **Claude** as AI assistance tools during the development of the system.

These tools were used to help generate code suggestions, assist with debugging, explain programming concepts, prepare documentation, and suggest possible improvements to the system.

The group reviewed, tested, and modified AI-generated suggestions and outputs to make sure they met the project requirements and worked as intended. The group takes full responsibility for the final implementation and submitted work.

## 17. Contributors

| Name | GitHub | Contributions |
|---|---|---|
| Danica Aballe Cabuay | [@danieclarence](https://github.com/danieclarence) | Database development, seed data, deployment configuration, architecture documentation, and Render deployment fix (PR #4 and PR #5) |
| Joseph Jr. Ramos Molina | [@jooo-zip](https://github.com/jooo-zip) | Pipeline development, scoring system, automated tests, and Mermaid pipeline diagram |
| Zheena Collene Velarde Molano | [@ziinigang](https://github.com/ziinigang) | GitHub repository creation, API development, login functionality, front-end development, external API integration, AI slop comparison, and AI usage documentation |
