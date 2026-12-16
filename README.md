# Scholarship Management and Ranking System

> Pangasinan State University · BS Information Technology IV-B · ELEC 4 (Python) · CS-05 · Group 2 · SY 2026-2027
>
> Section owners: **D** = Danica, **J** = Joseph, **Z** = Zheena.

## 1. Title, description, and live URL (D)

CS-05 helps a scholarship office manage **multiple public and private programs**. Applicants agree to the draft policies, confirm their email, find programs by location and submit evidence. Coordinators publish the rules and run screening. The committee reviews each program's ranking and makes decisions within the slot and public award limits. Applicants can follow their status and receive decisions in the system and by email.

**Local verification complete.** All four revisions and Revision 1.1 passed the team's walkthrough. On 16 December 2026 the team received verification and approval messages in one controlled Gmail inbox. See [testing and evidence](#13-testing-j) and [release requirements](#14-deployment-d).

- [Existing project URL](https://cs05-scholarship-screening-ranking.onrender.com) · The revised branch has not been merged or deployed.
- **Repository:** https://github.com/ziinigang/cs05-scholarship-screening-ranking
- **Architecture page:** `/architecture` when running this branch locally, or [`docs/architecture.html`](docs/architecture.html) in this repository

**Revision 1.1** · [Directory sources, API examples, browser checks and manual walkthrough](docs/psgc-integration.md).

**Post-presentation branch** · [Implementation report, walkthroughs, limitations and review steps](docs/post-presentation-revisions.md). Use fictional records only. Screenshots in this README are from the original presentation.

![Landing page](docs/screenshots/landing.png)

## 2. Problem statement, objectives, and intended users (D)

**Problem.** Scholarship offices run several programs at once (merit, need-based, leadership, STEM), each with its own sponsor, slots and rules. Screening is done by hand from paper forms and photocopied documents, so it is slow, rules are applied unevenly, slots are over- or under-awarded, and applicants do not know where their application stands.

**Objectives.**
1. Manage many scholarship programs in one place, each with slots, a deadline and its own eligibility rules.
2. Collect applications online together with image evidence (report card or Form 137, barangay certificate).
3. Apply the same rules to every applicant and rank them automatically and transparently inside each program.
4. Prevent approvals beyond a program’s slot count and let the committee decide who to waitlist.
5. Let applicants track their status (Pending, Under Review, Approved, Rejected, Waitlisted) and receive notices.
6. Keep an audit trail of decisions and program changes.
7. Separate geographic coverage from scoring, record policy agreement and verify control of the applicant's mailbox.
8. Prevent a second current public approval for a student in this database while allowing private awards.

**Intended users.**

| Role | What they do |
|---|---|
| Applicant | Registers, confirms email, applies, edits or withdraws own pending applications, uploads evidence and reads personal results |
| Committee member | Reviews documents, rankings, run history and audit entries. Only the committee records Approve, Reject, Hold or Waitlist decisions |
| Coordinator (administrator) | Manages programs, funding, coverage and slots. Runs screening, reviews applications and rankings, can delete applications, and sends notices. Only committee members can record decisions |

## 3. Features (Z)

Visitors can browse programs and read the policies without signing in. Both staff roles can export rankings. Registration creates an applicant account.

### Key features

| # | Feature | Where |
|---|---|---|
| 1 | **Multiple scholarship management.** Coordinators add, edit, close/reopen and delete programs. Each has a sponsor, slots, deadline, maximum GWA, income ceiling and residency target. Status is computed live: **Available**, **Full Slots** or **Closed** (closed by the coordinator or past the deadline). | `/manage-scholarships`, `/scholarships`, `routes/scholarship_routes.py`, `models/scholarship.py` |
| 2 | **Applicant registration and application.** New accounts must acknowledge the Privacy Notice and agree to the Terms. An applicant must verify their email to submit a new application. | `/register`, `/apply`, `routes/application_routes.py` |
| 3 | **Scholarship requirements as image evidence.** GWA: Grade 12 report card or Form 137 (**required**). Residency: barangay certificate of residency (**required**). Family income: annual amount entered in the application form (required); no supporting image upload required.| `services/documents.py`, `routes/document_routes.py` |
| 4 | **Automated ranking.** Weighted score (GWA 50%, family income 35%, residency 15%) using **each program's own** GWA limit, income ceiling and target province; ranked inside each program; ties favor lower income, then earlier pipeline input order. Applicants who meet the academic and income rules still need both required documents for online ranking. | `pipeline/`, `models/criteria.py` |
| 5 | **Application status monitoring.** Every application shows one of **Pending, Under Review, Approved, Rejected, Waitlisted** with a four-step timeline, document checklist and score breakdown. | `/applicant-dashboard`, `models/status.py` |
| + | **Slot monitoring.** Approvals are refused (409) when a program's slots are full; the committee waitlists instead. Rankings mark each applicant as *Within slots* or *Waitlist zone*. | `routes/evaluation_routes.py` |
| + | Committee dashboard per program with document viewer, score distribution chart, filters and **CSV export**. | `/dashboard`, `GET /api/rankings/export` |
| + | **Decision notices.** The coordinator saves one in-system notice per current decision. Repeating Notify skips the duplicate and its email. Verified recipients can receive the result through Resend. Email failure leaves the notice available. | `/notifications`, `services/email.py` |
| + | Search by availability, public or private funding and geographic coverage. Clear filters restores the full list. | `/scholarships` |
| + | Registration requires an initially unchecked agreement. The server stores its time and version. Only the newest verification link works, once, within 30 minutes. | `/privacy`, `/terms`, `/verify-email`, `services/verification.py` |
| + | Pipeline page (Mermaid diagram + last run per stage), audit trail, architecture page, AI slop comparison page. | `/pipeline`, `/audit-trail`, `/architecture`, `/compare` |
| + | Redesigned UI: forest green and gold, light and dark mode, self-hosted fonts, works on phones. | `static/css/style.css` |

### Award and location rules

- Choose Region, Province, then City or municipality from the complete local PSGC directory. Pateros, independent cities and other locations without a province are reached directly under their region. Choose **No province** in a region with both kinds of locations.
- Region includes all programs serving that region. Province includes that province and its dependent cities and municipalities. A town includes its own programs and the applicable province. All geographic searches include nationwide programs. Nationwide only returns just those programs. Unspecified and unresolved coverage remains visible without geographic filtering.
- Coverage does not affect eligibility or residency points. The scoring field remains `target_province`.
- A student may apply to several public programs. Only the latest **Approve** decision for each application counts. Pending, Hold, Reject and Waitlist consume no award or slot. One current public award and multiple private awards can coexist, subject to program rules.
- The committee approval transaction checks the registered account or the trimmed, case-insensitive student number, including paper CSV records. It excludes the same application. Unknown funding requires coordinator review before approval or when a matching existing award could be public. This check covers only records in this database. A rank or slot conflict never creates a decision automatically.

### Screenshots

These original presentation images illustrate the interface at that time. The [walkthrough record](docs/post-presentation-revisions.md#completed-manual-checks) documents the later policy, geography, award and email checks.

| Main screens | Related screens |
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
| Language and runtime | Python 3.11 or newer (revision tests ran on 3.14.7) |
| Framework | Flask 3.1.3 (blueprints, Jinja templates, sessions) |
| Database | SQLite (schema version 7, `PRAGMA user_version`) |
| Frontend | HTML, CSS, vanilla JavaScript; Mermaid 10 from jsDelivr on the Pipeline page; Plus Jakarta Sans and Fraunces fonts, self-hosted in `static/fonts` (SIL Open Font License) |
| Testing | `unittest` and `unittest.mock` (185 tests) |
| Production server | Gunicorn 22.0.0 serving `wsgi:app` |
| Hosting configuration | Render Free in `render.yaml`, with ephemeral storage |

Installed Python modules (requirements.txt plus packaging, which is automatically installed as a dependency of Gunicorn):

| Module | Version | Why |
|---|---|---|
| Flask | 3.1.3 | Web framework |
| Werkzeug | 3.1.9 | Flask's WSGI toolkit; password hashing |
| Jinja2 | 3.1.6 | Templates |
| MarkupSafe | 3.0.4 | Safe HTML escaping (Jinja) |
| itsdangerous | 2.2.0 | Signed session cookies |
| click | 8.5.1 | Flask command line |
| blinker | 1.9.0 | Flask signals |
| requests | 2.34.2 | PSGC publication refresh and Resend requests |
| urllib3 | 2.8.0 | Used by requests |
| certifi | 2026.11.20 | TLS certificates for requests |
| charset-normalizer | 3.5.3 | Used by requests |
| idna | 3.21 | Used by requests |
| python-dotenv | 1.2.4 | Loads `.env` |
| gunicorn | 22.0.0 | Production server on Render |
| packaging | 26.4 | Installed automatically as a gunicorn dependency |

The [pinned requirements](requirements.txt) cover the web app. Python's standard library handles SQLite, CSV processing, token generation and hashing. Image checks use file signatures. The seed script generates sample PNGs with `zlib` and `struct`. The optional geographic browser check uses a locally installed Chrome or Chromium.

## 5. System architecture (D)

Open `/architecture` locally or [`docs/architecture.html`](docs/architecture.html) (a self-contained copy made with `python -m scripts.export_architecture`). It shows the status legend, the six layers with their connectors, the build and deployment pipeline, the processing pipeline, four runtime flows and what is not built yet.

```mermaid
flowchart TB
  U["Applicant, committee member or coordinator"] --> UI["Jinja pages and JavaScript"]
  UI -->|"Session, JSON or multipart"| F["Flask routes and role checks"]
  F --> A["Registration, agreement and verification"]
  F --> G["Scholarships, funding and residence"]
  F --> P["Applications, images and five-stage pipeline"]
  F --> D["Committee decisions and coordinator notices"]
  A -->|"Policy version, digest and expiry"| DB[("SQLite schema 7")]
  G -->|"Coverage and location codes"| DB
  P -->|"Scores and ranks per program"| DB
  P --> FS["Uploads and CSV reports beside SQLite"]
  D -->|"Check slots and current awards, save notice once"| DB
  PSA["PSA release or pinned mirror"] -->|"Reviewed refresh"| DIR["Validated local PSGC directory"]
  DIR --> G
  DIR -->|"Public directory, 24-hour cache"| UI
  A -->|"Single-use link"| M["Shared email service"]
  D -->|"Verified recipient after saving notice"| M
  M -->|"Disabled or disallowed"| SIM["Simulated without sending"]
  M -->|"Allowed request"| RS["Resend API"]
  RS -->|"Successful response with ID"| ACCEPT["Provider acceptance"]
  RS -.->|"Check receipt separately"| INBOX["Recipient inbox"]
```

Flask serves the local walkthrough. The Render configuration uses Gunicorn. The email service applies the sender, recipient and origin rules in [section 11](#11-environment-variables-d). The coordinator's notification is saved before the email request, so applicants retain access even during a provider outage.

![Original presentation architecture page](docs/screenshots/architecture.png)

## 6. Pipeline (J)

```mermaid
flowchart LR
  A["Acquire CSV and saved applications"] --> V["Validate fields and locations"]
  V --> C["Clean names and remove duplicates"]
  V -->|Invalid| X["Rejection reason"]
  C -->|Duplicate| X
  C --> P["Process eligibility, scores and ranks per program"]
  P --> S["Store results"]
  S --> DB[("SQLite")]
  S --> R["CSV report"]
  DB --> API["GET /api/rankings"]
  API --> G["Staff dashboard"]
```

As coordinator, choose **Run now** without a file to process saved applications. Upload a CSV to include paper records. The optional `python -m pipeline.run` command imports the bundled sample CSV and writes to the database. Use it only with an explicitly isolated shell `DATABASE_PATH`. See the [pipeline guide](docs/pipeline.md).

| Stage | File | Input | Output |
|---|---|---|---|
| Acquire | `pipeline/acquire.py` | Optional CSV (rows without `scholarship_id` get the chosen program) and the applications already in the database, read 100 rows at a time | Raw row dictionaries; online applications carry the set of uploaded document types, CSV rows are marked as paper submissions |
| Validate | `pipeline/validate.py` | Raw rows | Typed rows. Rejects missing fields, GWA outside 1.00–5.00, negative or non-numeric income, optional essay score outside 0–100, conflicting location identifiers or an invalid `scholarship_id` (custom exceptions) |
| Clean | `pipeline/clean.py` | Typed rows | Trimmed, title-cased rows; missing scholarship filled; duplicates of (scholarship, student number) dropped using a `set` |
| Process | `pipeline/process.py` | Clean rows + each program's rules | Status (`eligible`, `ineligible`, `pending`), score, rank and reason. Check GWA and income first. Missing online evidence keeps otherwise eligible submissions pending. Ranks restart per program |
| Store | `pipeline/store.py` | Processed rows | Upserted into `applications` on (scholarship, student number); every stage logged in `pipeline_runs`; report saved to `processed/last_run_report.csv` beside the database |

**Geographic data.** The server checks the PSGC hierarchy, resolves names and carries the ten-digit `locality_code` through screening and storage. Independent cities and Pateros can have an empty province. Legacy CSVs retain place names. Only unambiguous matches get codes. Scholarship coverage filters browsing and has no scoring weight.

**Scoring weights** come from `config.WEIGHTS`. Each criterion has a maximum raw score of 100.

| Criterion | Weight | Raw score for an eligible application |
|---|---:|---|
| GWA | 50% | `(5 − GWA) / 4 × 100` |
| Annual family income | 35% | `(1 − income / program ceiling) × 100` |
| Residency | 15% | 100 for a matching target province, otherwise 0 |

**Eligibility** (per program, defaults in `config.py`): GWA at or better than the program's maximum (default 2.00), annual family income at or below the program's ceiling (default PHP 250,000), and both required documents uploaded for online applications.

**Tie-breaking** uses higher score first, then lower family income, then the earlier input order. The pipeline rounds the weighted total to two decimal places before ranking. The optional `essay_score` is validated and stored for reference only. It has no effect on eligibility, score or rank once valid.

**Worked example.** GWA 1.50 earns 43.75 points. Annual income of PHP 120,000 against a PHP 250,000 ceiling earns 18.20. Matching the target province adds 15. The total is **76.95**. See [the automated example](tests/test_revisions.py) and the separate [team observations](#manual-walkthrough).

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
| Inheritance and polymorphism | `pipeline/base.py` `PipelineStage` → `AcquireStage`, `ValidateStage`, `CleanStage`, `ProcessStage`, `StoreStage` override `run()`; `models/criteria.py` `Criterion` → three criteria override `score()`, and `IncomeCriterion`/`ResidencyCriterion` extend `__init__` with `super()`; `tests/form_checks.py` `FormChecks` shared by the engineered and slop test classes |
| Git and GitHub | This repository (feature branches and pull requests) |

## 8. RESTful API (Z)

The API uses cookie-based sessions. Send JSON for form fields and multipart data for files. File downloads return images or CSV. A 204 response has no body. The routes report validation errors as JSON.

```json
{ "error": "GWA must be 1.00 to 5.00" }
```

The table covers all 37 API operations. Examples show selected fields from fictional records. A protected API returns 401 for a missing session and 403 for a disallowed role. HTML pages can redirect with 302. Other outcomes include 400 for invalid input, 404 for unavailable resources, 409 for conflicts, 413 for oversized requests, 429 for throttling, 500 for a server error and 503 for an unavailable directory.

**Roles:** P = public, A = applicant, M = committee member, C = coordinator, Any = any signed-in user.

| Method | Path | Description | Request body | Sample response | Role |
|---|---|---|---|---|---|
| POST | `/api/auth/register` | Create account, sign in and request confirmation | `name, email, password, policy_accepted: true` and current `policy_version` from the form | `201 {"email_verified":false,"verification":{"mode":"simulated"},...}` / `400` invalid agreement or stale policy / `409` existing email | P |
| POST | `/api/auth/verify-email` | Consume one unexpired link without changing login | JSON `token` | `200` or `400` for invalid, expired or used | P |
| POST | `/api/auth/resend-verification` | Rotate link for own unverified account | – | `200 {"mode":"accepted"}`, `409` or `429` with Retry-After | A |
| POST | `/api/auth/login` | Sign in | `email, password` | `200 {"id":21,"role":"committee","email_verified":false,...}` / `400` / `401` | P |
| POST | `/api/auth/logout` | Clear the session | – | `204` | P |
| GET | `/api/auth/me` | Current user and `email_verified` | – | `200 {"id":21,"role":"committee",...}` / `401` | Any |
| GET | `/api/stats` | Totals for the landing page | – | `{"scholarships":20,"available":16,"total_slots":198,...}` | P |
| GET | `/api/scholarships` | Combine `q` (title or sponsor), `status`, `funding_type`, `region_code`, `province_code`, `locality_code` or choose `coverage=nationwide` | – | `{"scholarships":[{"id":1,"status":"Available","slots":12,"approved":6,...}]}` / `400` / `503` | P |
| GET | `/api/scholarships/:id` | Program with coverage fields, `funding_type` and slot counts | – | `{"id":1,"title":"Provincial Government Merit Scholarship",...}` / `404` | P |
| POST | `/api/scholarships` | Create a program | `title, sponsor, slots, funding_type, coverage, region_code, province_code, locality_code, max_gwa, income_ceiling, target_province, deadline, state, description` | `201 {"id":21,"status":"Available",...}` / `400` | C |
| PUT | `/api/scholarships/:id` | Edit, close or reopen a program | POST fields. To retain unresolved legacy coverage, add `keep_coverage: true` and omit location fields | `200 {...}` / `400` / `404` / `409` for capacity or funding conflict | C |
| DELETE | `/api/scholarships/:id` | Delete a program without applications | – | `204` / `409` | C |
| GET | `/api/psgc/directory` | Full public PSGC snapshot, parent codes, counts and source | – | `200` or `304` with matching ETag, `503` on invalid snapshot | P |
| GET | `/api/psgc/provinces` | Legacy sorted names from the same directory | – | `{"provinces":["Abra",...]}` / `503` | Any |
| GET | `/api/document-types` | Document checklist | – | `{"document_types":[{"doc_type":"gwa_proof","required":true,...}]}` | P |
| POST | `/api/applications` | Apply after verification (403 otherwise) | `scholarship_id, student_no, name, gwa, income, region_code, province_code (if applicable), locality_code, essay_score (optional)` | `201 {"id":44,"status":"pending","tracking_status":"Pending"}` / `400` / `404` / `409` | A |
| GET | `/api/my-applications` | All my applications with status, documents, breakdown | – | `{"applications":[{"tracking_status":"Under Review","documents_missing":[],...}]}` | A |
| GET | `/api/my-application` | My latest application | – | `{...}` / `404` | A |
| PUT | `/api/applications/:id` | Edit my pending application | Applicant fields as above. Program is fixed. Use `keep_location: true` to retain an unresolved legacy address | `200 {"id":44,"status":"pending"}` / `400` / `404` / `409` | A |
| DELETE | `/api/applications/:id` | Withdraw own pending application or coordinator deletion | – | `204` / `403` / `409` | A (own), C |
| GET | `/api/applications` | List; `?status=`, `?scholarship_id=` | – | `{"applications":[{...,"tracking_status":"Approved"}]}` | M, C |
| GET | `/api/applications/:id` | One application | – | `{...}` / `404` | M, C |
| POST | `/api/applications/:id/documents` | Upload or replace an image | multipart: `doc_type, file` | `201 {"id":48,"label":"Grade 12 report card or Form 137","size":"1.2 KB","url":"/api/documents/48/file"}` / `400` / `409` / `413` | A (own) |
| GET | `/api/applications/:id/documents` | List documents and what is missing | – | `{"documents":[...],"missing":["residency_proof"]}` | A (own), M, C |
| GET | `/api/documents/:id/file` | View the image | – | image bytes / `404` | A (own), M, C |
| DELETE | `/api/documents/:id` | Remove an image while pending | – | `204` / `409` | A (own) |
| GET | `/api/rankings` | Ranked eligible applicants; `?scholarship_id=` adds the program and slot zones | – | see below | M, C |
| GET | `/api/rankings/export` | CSV report, optional `?scholarship_id=` | – | `text/csv` file | M, C |
| POST | `/api/evaluations` | Committee decision with slot and public award checks | `application_id, decision (approve\|reject\|hold\|waitlist), remarks` | `201 {"decision":"waitlist","tracking_status":"Waitlisted"}` / `400` / `404` / `409` | M |
| GET | `/api/evaluations` | Recent decisions | – | `{"evaluations":[...]}` | M, C |
| GET | `/api/audit-log` | Audit trail | – | `{"audit_logs":[{"action":"evaluation",...}]}` | M, C |
| POST | `/api/applications/:id/notify` | In-system notice plus conditional email | – | `201 {"already_notified":false,"email":{"mode":"simulated"}}` or `200` for duplicates / `404` / `409` for no decision or unlinked CSV record | C |
| GET | `/api/my-notifications` | My notifications | – | `{"notifications":[{"title":"...: Approved","is_read":0}]}` | A |
| POST | `/api/my-notifications/:id/read` | Mark as read | – | `200` / `404` | A |
| POST | `/api/pipeline/run` | Re-screen and re-rank all programs | Optional multipart `file`, `scholarship_id` for rows missing a program | `200 {"run_id":"...","stages":[...],"rejected":[...]}` / `400` / `413` | C |
| GET | `/api/pipeline/runs` | Last run per stage | – | `{"run_id":"...","stages":[{"stage":"Acquire","status":"done",...}]}` | M, C |
| GET | `/api/health` | Health check | – | `{"status":"ok"}` | P |

Public HTML pages include `/privacy`, `/terms` and `/verify-email`. Registration requires a name of at least two characters, a valid mailbox, a password of at least eight characters and the Boolean `true` for agreement. The browser sends the policy version. The server defaults an omitted version to the current draft and rejects stale versions. The database stores a SHA-256 digest of the confirmation token. Confirmation consumes it without signing anyone in. The API never returns the raw token. Resending replaces the previous link and is limited to one request per minute and five attempts per hour including registration.

Funding is required on create and edit (`public` or `private`). Coverage is `unspecified`, `nationwide`, `province` or `municipality`. Cities and municipalities both use `coverage=municipality`. Store ten-digit codes as strings to retain leading zeros. `coverage_code` identifies the covered province or locality. `locality_code` identifies an applicant’s residence. Leave province empty for a direct child of a region. The server checks supplied parents and accepts unambiguous legacy name pairs. Region alone is a browsing filter. Nationwide only excludes other geographic choices. Status accepts Available, Full Slots and Closed. Invalid hierarchies return 400. Try [Urdaneta City](http://127.0.0.1:5050/api/scholarships?region_code=0100000000&province_code=0105500000&locality_code=0105546000&funding_type=public&status=Available) or [Pateros](http://127.0.0.1:5050/api/scholarships?locality_code=1381701000).

Committee approval returns 409 for an incompatible screening result, exhausted slots, a public award conflict or funding that needs review. A repeated Notify returns `already_notified: true` and reuses the recorded outcome. An email failure does not remove the in-system notice. See [email states](docs/post-presentation-revisions.md#revision-4--email-verification-and-notices).

**Sample ranking** from `GET /api/rankings?scholarship_id=1` (selected fields from the first item). The total uses unrounded inputs. Displayed components are rounded separately.

```json
{
  "id": 40, "scholarship_id": 1, "rank": 1, "student_no": "2026-0040",
  "funding_type": "public", "gwa": 1.57, "income": 180000.0, "score": 67.67,
  "decision": "approve", "tracking_status": "Approved", "slot_zone": "Within slots",
  "score_breakdown": {
    "gwa": {"points": 42.88, "out_of": 50.0},
    "income": {"points": 9.8, "out_of": 35.0},
    "residency": {"points": 15.0, "out_of": 15.0}
  }
}
```

**Sample: `GET /api/scholarships/1`:**

```json
{
  "id": 1, "title": "Provincial Government Merit Scholarship", "sponsor": "Provincial Government",
  "slots": 12, "approved": 6, "remaining_slots": 6, "applicants": 18, "status": "Available",
  "state": "open", "max_gwa": 1.75, "income_ceiling": 250000.0, "target_province": "Pangasinan",
  "coverage": "province", "coverage_code": "0105500000", "coverage_province": "Pangasinan", "coverage_municipality": "",
  "funding_type": "public"
}
```

## 9. External APIs (Z)

| API | Link | Used for | Key | Failure handling |
|---|---|---|---|---|
| Philippine Standard Geographic Code | [PSA Q3 2026 release](https://psa.gov.ph/classification/psgc) | Geographic directory for browsing, management and applications | Public workbook | Verified JSON in the repository, loaded once per process, browser cache 24 hours. Refresh uses 5 s connect and 20 s read timeouts. |
| Resend | https://resend.com/docs | Account confirmation and committee decisions | Key, sender and application origin in section 11, including [local testing](#controlled-local-email-testing) | 8 s timeout. Missing configuration simulates without sending. A provider ID records acceptance. Confirm delivery separately |

During the Revision 1.1 comparison the [third-party GitLab API](https://psgc.gitlab.io/api/) served June 2022 data. The [PSA API](https://psa.gov.ph/classifications-api/psgc) required a token and listed releases only through Q2 2024. The local release uses the 30 September 2026 publication, released 12 October, with 18 regions, 82 provinces, 149 cities and 1,493 municipalities. The direct workbook URL returned 403 during the original comparison. The [pinned mirror](https://github.com/rbillyjames0221/psgc-api/blob/983285a08dc9929c65f020dd59f632818cd91333/seed/PSGC-3Q-2026-Publication-Datafile.xlsx) supplied the workbook. No applicant details leave the application for geography.

`python -m scripts.refresh_psgc` reproduces the pinned release after integrity checks and preserves the local file on failure. A provider outage does not interrupt normal geographic browsing. A missing or corrupt local directory returns 503. Browsers can revalidate the cached snapshot with an ETag. The refresh command stays on the pinned release. Review new PSA workbooks, update the expected hashes and counts, test hierarchy changes and restart the application before adopting a new release. See [source validation and update procedures](docs/psgc-integration.md).

**Payments:** not used. The system does not collect money.

## 10. Installation and run (D)

Use Python 3.11 or later. For the local revision, start in the existing `feature/post-presentation-revisions` checkout. The public default branch will include these changes only after an approved merge and publication. To obtain the published repository in a new folder, run:

```bash
git clone https://github.com/ziinigang/cs05-scholarship-screening-ranking.git
cd cs05-scholarship-screening-ranking
```

From the project root, create the environment once with `python -m venv .venv` (or `python3 -m venv .venv` on systems that use `python3`). Activate it in each new shell.

| Shell | Command |
|---|---|
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows Command Prompt | `.venv\Scripts\activate.bat` |
| macOS / Linux | `source .venv/bin/activate` |

```bash
python -m pip install -r requirements.txt
python -m pip check
python -m pip list
python -m unittest discover -s tests -v
```

For an offline demonstration, use the [isolated PowerShell setup](docs/post-presentation-revisions.md#safe-local-walkthrough). It selects a fresh temporary database, generates a session secret and disables outbound email. For a separate local installation, copy [`.env.example`](.env.example) to `.env` only if that file does not already exist. Set a unique `SECRET_KEY` and choose a new, isolated `DATABASE_PATH` before starting Flask. Startup initializes or migrates the selected database.

```bash
python -m flask --app app --no-debug run --host 127.0.0.1 --port 5050
```

Open [the local application](http://127.0.0.1:5050) and check [health](http://127.0.0.1:5050/api/health). Use the [role walkthrough](#try-each-role) with fictional data. Stop the server with Ctrl+C. To exercise real inbox delivery, use a fresh PowerShell session and the separate [controlled email instructions](#controlled-local-email-testing).

Optional commands include `python -m scripts.export_architecture` to rebuild the standalone diagram and the [form comparison tests](#15-ai-slop-vs-engineered-comparison-z) in section 15.

## 11. Environment variables (D)

| Name | Purpose | Example (`.env.example`) |
|---|---|---|
| `SECRET_KEY` | Signs the session cookie | `change-me` |
| `DATABASE_PATH` | SQLite file; uploaded images go to an `uploads/` folder next to it | `data/app.db` |
| `EMAIL_API_KEY` | Resend sending credential, kept server-side | *(blank)* |
| `EMAIL_FROM` | Bare address on a domain authorized in Resend, or the local test sender below | *(blank)* |
| `EMAIL_TEST_MODE` | Only `true` enables the local Resend test sender. Keep disabled in production. | `false` |
| `EMAIL_TEST_RECIPIENT` | Single mailbox associated with the Resend account. Ignored when test mode is off. | *(blank)* |
| `APP_BASE_URL` | Public HTTPS origin in production or the loopback origin matching the local server in section 10 | `http://127.0.0.1:5050` |
| `PRIVACY_CONTACT` | Institution-approved privacy contact displayed in the draft | *(blank)* |

Keep secrets out of Git, logs and screenshots. For production, [verify the sending domain in Resend](https://resend.com/docs/dashboard/domains/introduction), configure the key, sender and public HTTPS origin, and leave test mode off. All `@resend.dev` senders are blocked by default. Disable click tracking for verification links. Fictional `@scholar.test` recipients always simulate. Use the seeded applicants for offline demonstrations.

### Controlled local email testing

This opt-in mode can send real mail. [Resend restricts the test sender](https://resend.com/docs/knowledge-base/403-error-resend-dev-domain) to the address associated with your Resend account. Both verification and decision emails require `onboarding@resend.dev`, a valid matching recipient and an HTTP or HTTPS loopback origin such as `http://127.0.0.1:5050`, `http://localhost:5050` or `http://[::1]:5050`. Use a bare origin without credentials, path, query or fragment. The app compares addresses case-insensitively and never forwards another applicant's mail to the test inbox. Missing settings, other senders and mismatches keep the message simulated.

Stop any previous server on port 5050. Open a fresh PowerShell window in the project root with the key already configured in the environment or local `.env`. This session uses a fresh database in a new temporary directory and generates a separate session secret.

```powershell
$env:SECRET_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
$env:EMAIL_TEST_MODE = 'true'
$env:EMAIL_TEST_RECIPIENT = (Read-Host 'Email address associated with your Resend account').Trim()
$env:EMAIL_FROM = 'onboarding@resend.dev'
$env:APP_BASE_URL = 'http://127.0.0.1:5050'
$demo = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())) -ErrorAction Stop
$env:DATABASE_PATH = Join-Path $demo.FullName 'mail-test.db'
.\.venv\Scripts\python.exe -m flask --app app --no-debug run --host 127.0.0.1 --port 5050 --no-reload --no-debugger
```

Register the same address at [local registration](http://127.0.0.1:5050/register) using fictional details. Open the newest link on this computer within 30 minutes and confirm it once. Wait 60 seconds between requests. The limit is five attempts per hour including registration. Stop Flask with Ctrl+C and close this PowerShell window to discard the overrides. The temporary database remains in the new directory.

| Result | What to check |
|---|---|
| `simulated` | The app made no send request. Check the configuration and recipient. |
| `accepted` | Resend returned a [successful response](https://resend.com/docs/api-reference/emails/send-email) with a message ID. Delivery is still unconfirmed. |
| Confirmed delivery | Check for [`email.delivered`](https://resend.com/docs/webhooks/event-types) in Resend, which confirms receipt by the destination mail server. Check the inbox and spam folder separately. |

The app does not consume delivery webhooks. On 16 December 2026 the team separately confirmed receipt of both messages in Gmail using the local configuration above. See [mail testing and failure modes](docs/post-presentation-revisions.md#revision-4--email-verification-and-notices).

## 12. Database setup and sample data (D)

Schema version **7** lives in `db.py`. Back up SQLite, uploads and reports together while writers are stopped. Rehearse on an isolated copy. Startup calls `init_db`. The older v0/v1 path rebuilds affected tables and can normalize invalid slot counts. Rehearse those layouts separately. Versions 3–7 add columns without rebuilding v2 tables. Existing policy and verification dates remain null. Unspecified coverage is independent of the target province. Only explicit matching original funding descriptions and sponsors are classified automatically. Version 7 maps only reliable locations to nullable TEXT identifiers. Original names, scores and approvals are retained. See the [migration checklist](docs/post-presentation-revisions.md#database-and-migration).

```mermaid
erDiagram
  users |o--o{ applications : "submits"
  scholarships ||--o{ applications : "receives"
  applications ||--o{ documents : "has"
  applications ||--o{ evaluations : "decided by"
  users ||--o{ evaluations : "committee member"
  applications ||--o{ notifications : "about"
  users ||--o{ notifications : "receives"
  users |o--o{ audit_log : "performs"
  evaluations |o--o{ notifications : "source decision"
  users {
    int id PK
    text email UK
    text role
    text password_hash
    text policy_accepted_at
    text policy_version
    text email_verified_at
    text verification_token_hash
    int verification_expires_at
    int verification_sent_at
    int verification_window_at
    int verification_count
  }
  notifications {
    int id PK
    int user_id FK
    int application_id FK
    int evaluation_id FK
    text email_status
    text email_provider_id
    text decision
    int is_read
  }
  scholarships {
    int id PK
    text funding_type "public | private | null"
    text coverage
    text coverage_code "nullable PSGC province or locality"
    text coverage_province
    text coverage_municipality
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
    text locality_code "nullable PSGC city or municipality"
    text province "empty for verified direct regional children"
    text municipality
    real gwa
    real income
    real essay_score "optional record only"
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
    text decided_at
  }
  audit_log {
    int id PK
    int user_id FK
    text action
    text created_at
  }
  pipeline_runs {
    int id PK
    text run_id
    text stage
    text status
    int records_in
    int records_out
    int rejected
    real seconds
  }
```

The diagram shows selected fields from all eight tables. The [version-by-version migration guide](docs/post-presentation-revisions.md#database-and-migration) lists the additions from v3 through v7 and the integrity checks to run before reopening a database. An applicant can submit to several programs. A program and student number form a unique pair. Paper records may have no account. Each application can have multiple document types, evaluations and notices. A result notice can reference its source evaluation. `audit_log` stores staff actions, `pipeline_runs` stores stage metrics, and the `latest_decisions` view reads the last evaluation for each application.

**Do not run `python -m scripts.seed` on an existing database.** That explicit command resets records and sample files. Automatic startup checks all eight tables before inserting demo data. Only freshly seeded fictional applicants are marked verified. Previously seeded addresses cannot receive mail. Use a new demo folder to try the following accounts without losing existing data.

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
| Pipeline stage records | 10 |

The [sample CSV](data/raw/applications_sample.csv) has 44 rows across six programs. Four rows deliberately exercise rejection for a missing name, GWA 7.50, negative income and a duplicate student number.

### Sample test accounts

The shared password for the **fictional demonstration accounts only** is `Test@1234`. Each role has accounts numbered 01 through 20. Never reuse this public sample password for real accounts.

| Account | Use it to see |
|---|---|
| `applicant01@scholar.test` | A fresh applicant with no applications: apply from scratch |
| `applicant02@scholar.test` | Two applications: one screened, one Pending with a missing document |
| `applicant03@scholar.test` … `applicant20@scholar.test` | Applicants with decided applications and notifications |
| `committee01@scholar.test` | Rankings, documents, decisions, waitlist and slot limit |
| `coordinator01@scholar.test` | Manage scholarships, run the pipeline, send notifications |

### Try each role

Use separate browser profiles or sign out between roles. On a fresh demo the fictional applicant accounts are already verified. New registrations must confirm a real mailbox before applying. Previously seeded accounts keep their existing verification state and fictional addresses cannot receive mail.

1. **Coordinator.** Open Manage scholarships. Create an available program, select funding and coverage, and set the slot count and scoring rules.
2. **Applicant.** Use applicant01, browse by location and funding, select the program and enter fictional details. Upload the two required images. Check Pending in My applications.
3. **Coordinator.** Open Pipeline and choose Run now without a CSV. Review stage counts and rejected rows.
4. **Committee member.** Open Dashboard, select the program, inspect documents and the score breakdown, then save a decision. Check capacity and the public award rule before approval.
5. **Coordinator and applicant.** Send the result once from the staff dashboard. Repeating Notify should reuse the notice. As the applicant, read it under Notifications. A fictional mailbox produces a simulated email. For a real local test, follow [section 11](#controlled-local-email-testing).

## 13. Testing (J)

### Automated regression

```bash
python -m unittest discover -s tests -v
```

**185 passed, 0 failures, 0 errors, 0 skipped** in 86.672 seconds on 16 December 2026 with Windows and Python 3.14.7. The [regression record](docs/revision-test-results.txt) lists all cases. Tests used temporary databases, disabled dotenv loading and mocked external requests. The populated v2 and v6 migration checks compared every original column in all eight tables after repeated initialization and checked integrity and foreign keys.

Separately, the [headless Chrome check](tests/geography_browser.py) passed at 390 and 1344 CSS pixels. These two viewport checks are outside the 185-test count. The earlier [PSGC source comparison](docs/psgc-integration.md) records the directory provenance.

| Test file | Covers |
|---|---|
| `test_pipeline.py` | Every stage with positive, negative and boundary cases (empty CSV, unreadable CSV, GWA 1.00/5.00/5.01, essay 0/100/100.5, income 0 and 250,000/250,001, duplicates per program, upsert, failed stage status), per-program rules and ranks, report file, `assertRaises` for every pipeline exception |
| `test_models_criteria.py` | Scoring classes, recursion, protected/private attributes, overridden methods |
| `test_scholarships.py` | `Scholarship` model (Available/Full/Closed, deadline boundary, own rules), `ScholarshipError`, coordinator CRUD, role checks, applying to several programs, closed/full programs refused |
| `test_documents.py` | Image signature checks, size limit boundary, `DocumentError`, upload/replace/delete, privacy (other applicants get 404), staff view, missing documents keep an application Pending, locked after screening |
| `test_status_and_slots.py` | The five tracking statuses, slot limit (409), waitlist, CSV export, applicant monitoring, email failure path, page guards and 404 pages |
| `test_api.py`, `test_auth_applicant_api.py` | Auth, roles, applicant workflow, evaluations rules, notifications, pipeline endpoints |
| `test_services.py` | Verified local directory, rejected refreshes, timeouts, loopback and recipient restrictions, production sender checks and mocked mail responses |
| `test_geography.py` | Complete release, regions, independent cities, names, mismatches, CSV and residency, populated v6 upgrade |
| `python -m tests.geography_browser` | Separate Chrome check for cascading filters, clearing, application and management at 390 and 1344 CSS pixels |
| `test_db_seed.py` | 20+ users per role, 20+ rows per main table, hashed passwords, repeat seeding, unique constraint |
| `test_coverage.py`, `test_awards.py` | Combined location and funding filters, classification, CSV identity, concurrency, slot and public approval limits |
| `test_privacy.py`, `test_verification.py` | Versioned agreement, legacy login, token expiry and rotation, throttling, verification gate, email outcomes and duplicates |
| `test_revisions.py` | Fresh schema, repeated populated v2 upgrades, CSV-only startup, end-to-end application, score, CSV export and notification |
| `test_form_quality.py` | The nine shared form checks against the engineered form (section 15) |

### Manual walkthrough

The team confirmed all of the following locally. The test used fictional application records and supporting documents.

| Revision | What the team observed |
|---|---|
| 1 and 1.1 · Geography | Region, province, city and municipality dropdowns cascaded correctly, including NCR and independent cities. Clearing filters, creating a scholarship with coverage and selecting an applicant's residence worked. |
| 2 · Awards | The same applicant applied to two public and two private scholarships. The pipeline produced **76.95**. The first public approval succeeded. The second displayed “This student already has an approved public scholarship in this system.” Both private approvals succeeded. Changing the first public decision to Hold allowed the second public approval. |
| 3 · Policies | Both drafts opened. The checkbox started unchecked and the form rejected missing agreement. Registration succeeded after agreement. The team inspected the isolated SQLite database and confirmed the acknowledgment timestamp and `draft-2026-12-16` policy version. |
| 4 · Verification | The system prevented an unverified applicant from applying. Resend accepted the verification request. Gmail received the message. The link opened, confirmation succeeded and the form became available. |
| 4 · Decision | The applicant submitted the form with fictional documents. The pipeline ran and the committee approved the application. The coordinator sent the result and Gmail received the approval email. The team confirmed the in-system notice and duplicate prevention. |

**Email evidence, 16 December 2026.** The team checked one controlled Gmail inbox using Resend's `onboarding@resend.dev` sender and a loopback application URL. The two inbox receipts are manual observations. No provider delivery event or new screenshot is claimed. Reaching arbitrary applicants requires a verified sending domain.

### Screenshot evidence

The [saved historical output](docs/test-results.txt) and the original screenshot below each show **128 tests**. They are earlier runs. The original interface images in sections 1, 3, 5 and 15 also predate the revisions. The [current automated record](docs/revision-test-results.txt) contains the latest test names and result.

![Original presentation test run showing 128 tests](docs/screenshots/test-results.png)

## 14. Deployment (D)

The [existing project URL](https://cs05-scholarship-screening-ranking.onrender.com) belongs to the earlier project. This branch was tested locally and awaits approval for merge, publication and deployment.

### Deployment procedure after approval

1. Check [`render.yaml`](render.yaml). It describes a Python web service on the free plan. The build command is `pip install -r requirements.txt` and the start command is `gunicorn wsgi:app`. Review auto-deploy settings before publishing a branch or merging.
2. Before a real rollout, stop writers, back up SQLite, uploaded files and reports together and prove a restore in isolation. Rehearse the [schema 7 migration](docs/post-presentation-revisions.md#database-and-migration). Startup runs migrations automatically. Keep the previous code and backup available for rollback.
3. Choose durable storage. The Blueprint uses `data/app.db` by default. To keep SQLite, use a service with a [persistent disk](https://render.com/docs/disks) and set `DATABASE_PATH` under its mount. Keep the adjacent `uploads/` and `processed/` folders on that disk. The bundled PSGC directory must remain available to the app.
4. Keep the generated `SECRET_KEY` private and stable. Set `EMAIL_API_KEY`, an authorized `EMAIL_FROM`, the public HTTPS `APP_BASE_URL` and the approved `PRIVACY_CONTACT` through Render. Leave `EMAIL_TEST_MODE` off and `EMAIL_TEST_RECIPIENT` unset. Restrict staff access and remove shared demonstration access before handling real records.
5. After a separately authorized deployment, check `/api/health`, the directory, login and document access. Verify a registration and a decision message with the production sender and an authorized recipient. Recheck that data survives a restart.

### Limits and next steps

| Area | Remaining work |
|---|---|
| Policy drafts | Obtain institutional approval for wording, privacy contact, retention, deletion and handling of older accounts. Update and archive policy versions when approved. |
| Email | Verify the sending domain for arbitrary recipients. Provider acceptance alone cannot establish inbox placement. |
| Hosting | [Render Free](https://render.com/docs/free) loses local data on spin-down, restart or redeploy. Keep it limited to fictional demonstrations. Confirm backups and recovery on persistent storage. |
| Directory | Review future PSGC releases, test changed codes and update the pinned snapshot. Staff still need to check residency evidence. |
| Public awards | Only current approvals recorded in CS-05 can be matched. Consistent student numbers matter for paper records. External awards require a separate institutional check. |

**Earlier deployment experience**

| Limit | Effect | What we did |
|---|---|---|
| No permanent disk | SQLite, images and generated reports can be lost on spin-down, restart or redeploy | `create_app` inserts fictional examples only when all eight tables are empty. This cannot restore previous records |
| Sleeps after 15 minutes without traffic | The first request takes about a minute | Open the live URL a few minutes before presenting |
| Missing `gunicorn` at first | The start command failed | Added `gunicorn` to `requirements.txt` (PR #5) |

## 15. AI slop vs. engineered comparison (Z)

The unreviewed one-prompt version is kept in [`ai-slop/`](ai-slop/) (never deployed). The `/compare` page shows both versions side by side. Process: [`docs/ai-slop-guide.md`](docs/ai-slop-guide.md).

| Desktop (1280 × 800) | Phone (390 × 844) |
|---|---|
| **Before:** ![Slop desktop](static/compare/slop-desktop.png) | **Before:** ![Slop phone](static/compare/slop-phone.png) |
| **After:** ![Engineered desktop](static/compare/engineered-desktop.png) | **After:** ![Engineered phone](static/compare/engineered-phone.png) |

**Application form comparison**

| Row | AI slop | Engineered (this system) |
|---|---|---|
| Code structure | One HTML file with inline CSS and script; no backend | Flask blueprints (`routes/`), `services/`, `models/`, a five-stage `pipeline/` |
| Readability | Hard-coded province list and limits inside the page | Rules and limits in `config.py`; small functions with docstrings |
| Validation | Only a GWA range check in the browser | Browser checks plus server-side `check_row` on every POST/PUT; image signature and size checks |
| Error handling | `alert()` pop-up; says "submitted successfully" although nothing is saved | One `{"error": ...}` format, custom exceptions, inline messages, focus moves to the bad field, local PSGC directory with clear errors if unavailable |
| Security | No accounts; nothing stored | Hashed passwords, role checks on protected endpoints and pages, `?` placeholders, private document URLs |
| Accessibility | Labels only; no live region | Labels, `role="alert"` messages, visible focus ring, keyboard-usable tabs and dialogs, light and dark mode |
| Responsiveness | Single centered column | Grid layouts, off-canvas sidebar, tested at 390 px |
| Performance | Nothing cached | Local PSGC directory cached by browsers for 24 h, indexes on applications, evaluations, notifications; self-hosted fonts |
| Tests | None | 185 unittest cases with external calls mocked |
| Documentation | None | This README, architecture page, pipeline diagram |

**Proof with tests.** `tests/form_checks.py` holds nine checks (labels, student number, municipality, image uploads for GWA and residency, live region, no `alert()`, annual income wording, server rejects GWA 9, server rejects an empty name). The same class runs against both versions:

| Version | Command | Result |
|---|---|---|
| Engineered | `python -m unittest tests.test_form_quality -v` | **9 / 9 pass** |
| AI slop | `python -m unittest discover -s ai-slop -p "test_*.py" -v` | **8 of 9 fail** (only the label check passes); saved in [`docs/slop-test-results.txt`](docs/slop-test-results.txt) |

## 16. AI usage disclosure (Z)

The group used ChatGPT, Claude and Codex as assistants.

- **ChatGPT:** code suggestions, debugging help, explanations of Python and Flask concepts, documentation drafts.
- **Claude:** the multiple-scholarship redesign (scholarship management, document uploads, per-program ranking and slot limits, status tracking), the forest green and gold UI redesign, new unit tests, the form-quality comparison tests, screenshots and the original README update.
- **AI slop sample:** the `ai-slop/` form was generated from a single short prompt and kept unreviewed on purpose.

- **Codex** assisted with the four post-presentation revisions and Revision 1.1, controlled local email mode, migration checks, automated tests, browser checks and documentation. The team supplied the manual observations in section 13. The revision branch awaits group review and institutional policy approval.

## 17. Contributors

The table preserves the group's original contribution record. Earlier merges are recorded in the repository history. The post-presentation work is on `feature/post-presentation-revisions` based on `main` at `f312b75`. See the [commit history and review procedure](docs/post-presentation-revisions.md#review-and-merge). Publishing, merging and deploying each require approval.

| Name | GitHub | Contributions |
|---|---|---|
| Danica Aballe Cabuay | [@danieclarence](https://github.com/danieclarence) | Render deployment and configuration, system architecture documentation, deployment testing and verification, and README requirements checklist updates. |
| Joseph Jr. Ramos Molina | [@jooo-zip](https://github.com/jooo-zip) | Pipeline development, scoring system, automated tests, and Mermaid pipeline diagram |
| Zheena Collene Velarde Molano | [@ziinigang](https://github.com/ziinigang) | GitHub repository creation, API development, login functionality, front-end development, external API integration, AI slop comparison, and AI usage documentation |

---

## Appendix: ELEC4 requirements checklist

How this system meets each item of *ELEC4 Python Case Study Project: Requirements and Guides (SY 2026-2027)*.

| Guide section | Requirement | Status | Where |
|---|---|---|---|
| 1.1 | Working deployed system, 20+ users per role, 20+ records per main table | Demo data checked locally. Revision awaits deployment | Section 14; seed counts in section 12 |
| 1.2 / 3 | Local run: venv, `pip install`, `pip list`, tests, Flask server | ✅ | Section 10 |
| 1.3 / 4 | `python -m unittest discover -s tests -v` passes | ✅ 185 tests | Section 13 |
| 4 | Each stage: positive, negative and boundary tests | ✅ | `tests/test_pipeline.py` (`TestStageEdgeCases`) |
| 4 | Class methods incl. inherited/overridden | ✅ | `test_models_criteria.py`, `test_scholarships.py`, `test_pipeline.py` |
| 4 | `assertRaises` for every custom exception | ✅ | `AcquireError`, `MissingFieldError`, `InvalidGWAError`, `InvalidIncomeError`, `InvalidScoreError`, `InvalidScholarshipError`, `DuplicateApplicationError`, `ScholarshipError`, `DocumentError`, `PSGCServiceError`, `EmailServiceError` |
| 4 | API tests with the Flask test client | ✅ | `test_api.py`, `test_auth_applicant_api.py`, `test_scholarships.py`, `test_documents.py`, `test_status_and_slots.py` |
| 4 | External calls mocked | ✅ | `test_services.py`, `tests/helpers.py` |
| 4 | Saved test output + screenshot | Current text and historical screenshot | [185-test run](docs/revision-test-results.txt), [128-test screenshot](docs/screenshots/test-results.png) |
| 1.4 / 2 | Every syllabus topic in working code, mapped in README | ✅ | Section 7 |
| 1.5 / 5 | Pipeline stages, run log, Mermaid in README and `docs/pipeline.md`, Pipeline page | ✅ | Section 6, `/pipeline` |
| 1.6 / 6 | RESTful API, JSON, status codes, validation on every POST/PUT, one error format, endpoint table with sample responses | ✅ | Section 8 |
| 1.7 / 7 | External API with timeout, friendly failure, cache, documented | ✅ | Section 9 |
| 1.8 / 8 | Payments | Not applicable (no money collected) | Section 9 |
| 1.9 / 9 | UI before/after, one feature before/after, comparison table, tests on both versions, Compare page | ✅ | Section 15, `/compare`, `ai-slop/` |
| 1.10 / 11 | Architecture page in the system and `docs/architecture.html`, legend, layers, deployment, pipeline, 2+ flows, not-built note, light/dark, phone | ✅ | `/architecture`, `docs/architecture.html` |
| 3 | `data/raw/` sample CSV with 20+ rows, `data/processed/` output | ✅ | `data/raw/applications_sample.csv` (44 rows), `data/processed/last_run_report.csv` (created when the pipeline runs) |
| 3 | `.env.example`, `.gitignore`, no secrets | ✅ | Section 11 |
| 1.11 / 12 | Every member a contributor with real commits, feature branches, PRs | ✅ | Earlier feature branches and merged pull requests #1 through #13. See section 17 |
| 13 | README with all 17 sections in order | ✅ | This file |
| 14 | Deployment, start command, environment and free-tier notes | Configuration documented. Release pending | Section 14 |
