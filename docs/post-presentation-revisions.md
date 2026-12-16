# CS-05 post-presentation revision report

**Updated 16 December 2026 · Local branch `feature/post-presentation-revisions` · Base `main` at `f312b75`**

**All four revisions and Revision 1.1 passed the team's local walkthrough.** On 16 December 2026 the team received both the verification and approval messages in a controlled Gmail inbox. This branch remains local. Production delivery, deployment and institutional approval are separate release decisions.

The [Revision 1.1 report](psgc-integration.md) covers the public geographic sources and earlier browser checks. The [current regression record](revision-test-results.txt) covers automated checks with temporary databases and mocked external services.

## Completed manual checks

The team supplied these results from its local walkthrough. The instructions under each revision include extra cases for future rehearsals. Only the observations below are attributed to the team.

| Revision | User-confirmed result |
|---|---|
| 1 and 1.1 · Location | Cascading region, province, city and municipality filters worked, including NCR and independent cities. Clearing the filters worked. The coordinator created programs with geographic coverage and the applicant selected a residence. |
| 2 · Awards | One applicant applied to two public and two private programs. The pipeline produced **76.95**. After the first public approval, the second was blocked with “This student already has an approved public scholarship in this system.” Both private approvals succeeded. Changing the first public decision to Hold allowed the second public approval. |
| 3 · Policies | Both policy pages opened. The checkbox started unchecked. Submitting without agreement showed validation feedback. Registration succeeded after agreement. The team independently inspected the isolated SQLite database and confirmed the acknowledgment timestamp and policy version `draft-2026-12-16`. |
| 4 · Verification | The unverified applicant could not apply. Resend accepted the verification request and Gmail received the message. Opening the link and confirming the address unlocked the form. The applicant submitted an application with fictional documents. |
| 4 · Result | The pipeline completed, the committee approved the application and the coordinator sent the result. Gmail received the approval email. The team also confirmed the in-system applicant notice and duplicate prevention. |

**Scope of the email evidence.** The 16 December 2026 test used `onboarding@resend.dev`, one controlled Gmail recipient and a local application URL. The team's inbox observations establish receipt of these two messages. No provider delivery event or new screenshot is claimed. The [presentation screenshots](../README.md#screenshots) show earlier screens. The [historical test screenshot](screenshots/test-results.png) shows 128 tests. The current 185-test run is recorded separately as text.

## Starting point

At the start, the checkout was clean. The existing Flask app had applicant, coordinator and committee sessions, program-specific eligibility, a cached PSGC province lookup, document uploads, committee evaluations, a latest-decision view, slot counts, rankings, CSV reports and in-system notifications. SQLite was at schema version 2. Search and availability filters existed. The program's target province supplied residency points. Registration immediately signed in the user. The optional Resend integration used a fallback sender and could not establish mailbox ownership.

The implementation keeps the Flask blueprints, SQLite, Jinja, JavaScript, existing styling and dependencies. The [architecture diagram](architecture.html), [REST reference and data model](../README.md) and [pipeline guide](pipeline.md) describe the revised system.

## Safe local walkthrough

Start in the repository with dependencies installed in the virtual environment. These PowerShell commands create an isolated demo folder under the system temporary directory. They set values only for this shell and disable outbound email. Use a new folder for each rehearsal.

```powershell
.\.venv\Scripts\Activate.ps1
$demo = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()))
$env:DATABASE_PATH = Join-Path $demo.FullName 'demo.db'
$env:PYTHON_DOTENV_DISABLED = '1'
$env:FLASK_SKIP_DOTENV = '1'
$env:EMAIL_TEST_MODE = 'false'
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
$env:APP_BASE_URL = 'http://127.0.0.1:5050'
$env:EMAIL_API_KEY = ''
$env:EMAIL_FROM = ''
python -m flask --app app run --port 5050
```

Open [the local application](http://127.0.0.1:5050). Use the [fictional accounts](../README.md#sample-test-accounts) in README section 12. Use separate browser profiles or log out between roles. The fresh demonstration includes preverified fictional applicant accounts. New registrations still require a valid link. Stop the server with Ctrl+C. Keep the demo folder private and separate from real records.

## Revision 1 and 1.1 — Geographic coverage

Originally, public filters listed only names entered on programs. Revision 1.1 replaces that list with the full PSA Q3 2026 hierarchy. [Source data, API examples, checks and limitations](psgc-integration.md) are included separately. The [provider comparison](psgc-provider-comparison.csv) records differences from the older third-party service.

Browse, Manage scholarships and Apply share `static/js/geography.js` and `templates/_geography.html`. They load `GET /api/psgc/directory` from Flask. The source is a checksum-verified local snapshot. Location inputs never require external requests. The backend checks string codes and parent relationships and preserves unconfirmed legacy names.

A region includes its local programs and nationwide programs. A province includes its own programs, dependent localities and nationwide programs. A city or municipality includes its exact matches, its applicable province and nationwide programs. Independent cities do not inherit province coverage. Unspecified and unresolved coverage remains visible without a location filter. The residency target remains a separate scoring rule.

**Repeat the check**

1. As coordinator, create three available programs with the same search word. Select Nationwide, Ilocos Region → Pangasinan, and Ilocos Region → Pangasinan → Lingayen respectively. Set the third scoring province to Tarlac. Reopen each record.
2. Search for the word on Browse Scholarships. Select Available, Ilocos Region, Pangasinan, then Lingayen. Check for all three. Choose Urdaneta City and expect two, then Nationwide only and expect one.
3. Choose NCR → Pateros or CAR → No province → Baguio City. Search for an unmatched term and check the empty message. Clear filters resets the location, search, status and funding controls.
4. Verify that applicants can submit their actual residence, including cities without a province. The directory confirms the location exists. Staff still review proof of residence.

## Revision 2 — Public and private awards

**Purpose.** Multiple applications remain useful while a student waits for decisions. The committee's approval is the point at which an award consumes a slot.

**Implementation.** Creation and edits require `funding_type` of `public` (government-funded) or `private`. Cards, details, management, applicant and staff summaries, and program and application JSON show the type. The committee endpoint obtains a SQLite writer lock with `BEGIN IMMEDIATE` before reading the latest decisions. Another writer must wait for this decision and its audit entry to commit or roll back. The next check sees the committed result. Coordinator edits use the same locking rule when checking slots or reclassifying to public.

- Only the latest evaluation per application counts. An approval remains current until superseded. There is no academic-year expiry rule. Pending, Hold, Reject and Waitlist do not consume awards. The system never chooses a waitlist decision automatically.
- Students can apply to several public programs. One current public award may coexist with multiple private awards, subject to eligibility and slots. Repeating approval on the same application consumes no additional slot. A conflicting approval returns 409 with a reason.
- `routes/common.py` matches by the same registered account **or** a matching trimmed, case-insensitive student number. A CSV row can match an online application by student number without an account. Names and email addresses are not used. The institution must ensure consistent and unique student numbers. Different identifiers across unlinked records can miss a match. Shared incorrect numbers can cause false matches.
- An unclassified program needs coordinator review before a new approval. A matching unclassified existing award also requires review before another public approval. Older decisions remain intact. Staff must reconcile any historical conflicts. External scholarships are outside the database.

**Repeat the check**

1. Create two public and two private programs with open deadlines, one slot each, GWA limit 2.00 and income ceiling PHP 250,000. Edit each to confirm its type persists. Try leaving the type blank and check the error. Filter by each funding type.
2. Using the fresh applicant01 account, apply to all four with the same fictional student number, GWA 1.50, annual income 120000 and two sample PNGs for each program. Leave the essay blank. Set the program target and applicant province to Pangasinan for the 76.95 example.
3. As coordinator run the pipeline without a file. As committee open each ranking. Approve the first public application and repeat the decision. Confirm one slot is used. Try approving the second public application and expect a conflict. Approve both private applications.
4. Change the first public decision to Hold. Approve the second public application. Verify the first slot reopened. Try changing an approved private program to public and expect a conflict. Check that a coordinator cannot record a committee evaluation.
5. For paper matching, use another empty public program. Import one fictional row with the same student number in different letter case and no user account. Use the CSV header in [the import test](../tests/test_awards.py). Try approving it while the student already holds a public award. Check the refusal. The two concurrency tests in that file exercise simultaneous approvals for one student and for the last slot.

## Revision 3 — Registration and policy drafts

**Purpose.** Applicants can read the information about processing and terms before agreeing. The database records which version they accepted and when.

**Implementation.** `templates/register.html` links to public `/privacy` and `/terms` pages. The required checkbox starts clear. A failed submission focuses the control and announces the error. `routes/auth_routes.py` accepts only the JSON boolean `true` for `policy_accepted`. The browser submits `policy_version`. A stale version is rejected. If a direct API client omits the version the server records its current version. SQLite supplies the UTC timestamp. Older accounts keep null fields and can still sign in.

The drafts draw on the [Philippine Data Privacy Act of 2012, particularly sections 11, 13 and 16–20](https://privacy.gov.ph/data-privacy-act/). The school must confirm the responsible institution, privacy contact, lawful basis for processing sensitive information, authorized processing and disclosures, retention and deletion schedule, support procedures and final wording. Confirm whether to collect agreements from legacy users. The checkbox alone cannot establish legal compliance. Version and archive approved texts when they change. Set `PRIVACY_CONTACT` only after approval and change `config.POLICY_VERSION` when publishing new terms.

**Repeat the check**

1. Open Register while signed out. Read both drafts using the keyboard. Verify the original form remains open, the checkbox is unchecked and the contact is marked pending if unconfigured.
2. Enter fictional registration details and submit without agreement. Check the inline error and focus. Use the API test in [test_privacy.py](../tests/test_privacy.py) to check missing, false, string, numeric and stale inputs without creating accounts.
3. Accept and submit once. Verify the account is created even with email disabled. In the isolated database inspect only the agreement fields for that account. Confirm a non-null timestamp and `draft-2026-12-16` for new accounts. Prior agreement versions remain unchanged.
4. Sign in to an older sample account. Verify it still works and the migration has left its missing agreement fields empty.

## Revision 4 — Email verification and notices

**Purpose.** A mailbox owner must confirm their address before a new application. Decision notices must survive an email failure.

**Implementation.** Registration checks ordinary ASCII mailbox syntax and signs in the user. `services/verification.py` generates a 256-bit random value and saves only its SHA-256 digest, expiry and rate-limit information. The email link uses the configured app origin and a URL fragment. Browsers omit fragments from requests. The page removes the fragment from the address bar and requires an explicit button press to POST the token. A single conditional update verifies the account and clears the digest. No login is transferred. The API returns no raw token. Keep mail tracking and request-body logging disabled for confirmation links and requests.

A link lasts 30 minutes. Resend is restricted to the signed-in applicant's own address, with 60 seconds between requests and five attempts per one-hour window including registration. Each attempt replaces any earlier link. Simulated and failed attempts count. Legacy users remain signed in or may log in again, read prior applications, work on pending records and request a link. A new application checks the database for verification and returns 403 until confirmed. Staff and CSV workflows remain separate.

`routes/evaluation_routes.py` commits one in-system notice before calling `services/email.py`. An identical decision, including another save of that decision, reuses the notice. A later change away and back allows a new notice for new evaluation-linked records. Older notices without an evaluation reference conservatively suppress the same decision. An unlinked CSV application has no inbox. Result messages contain the program, decision, tracking status and dashboard instructions. Grades, income, rank, documents and committee remarks are omitted.

| Outcome | Meaning and follow-up |
|---|---|
| `simulated` | No request went to Resend. Check the key, sender, app origin and recipient. In test mode, check all three local restrictions below. Fictional `@scholar.test` accounts always simulate. |
| `unverified` | The decision is in the system. The address has not been confirmed, so the email copy was skipped. |
| `pending` or `unknown` | The attempt is in progress, the outcome was not recorded or the row predates tracking. Reconcile with the provider. |
| `failed` | The app could not confirm acceptance. A timeout can leave the provider outcome uncertain. Check the provider before manual follow-up. |
| `accepted` | Resend returned a 2xx response and a message ID. The app stores the provider ID on the result notice. |
| Confirmed delivery | Check the [Resend delivery event](https://resend.com/docs/webhooks/event-types) for receipt by the destination mail server. Inspect the controlled inbox separately to confirm actual receipt. There is no automated delivery webhook or automatic retry. |

**Repeat the simulation without credentials**

1. Register an approved fictional test identity with the email settings blank. Check the simulation message and the dashboard resend prompt. Ensure a new application is blocked and earlier applications remain visible for a legacy user.
2. Request another link immediately. Expect a wait message and HTTP 429. After 60 seconds, try again. No raw link should appear in any app response.
3. On a decided application for a fresh demo applicant, click Notify twice as coordinator. Confirm one in-system notice and a simulation message. Sign in as that applicant and mark it read. Use [the mocked verification tests](../tests/test_verification.py) to exercise confirmation, reuse, expiration, outages and concurrent clicks without contacting Resend.

**Controlled local delivery passed on 16 December 2026**

Follow the [PowerShell instructions](../README.md#controlled-local-email-testing) to use an isolated database. With `EMAIL_TEST_MODE=true`, both verification and decision mail require the sender `onboarding@resend.dev`, a loopback `APP_BASE_URL` and an exact case-insensitive match between the intended recipient and the single `EMAIL_TEST_RECIPIENT`. Use [the email associated with the Resend account](https://resend.com/docs/knowledge-base/403-error-resend-dev-domain). The app never redirects a different applicant's mail. Test mode defaults to off, which blocks every `@resend.dev` sender.

The [completed checks](#completed-manual-checks) record actual receipt. In a repeat test, use the same computer to open the loopback link. Record acceptance, any provider events observed and mailbox receipt separately. The API reports acceptance only when Resend returns a successful response with an ID.

**Before production rollout with a verified domain**

1. Leave `EMAIL_TEST_MODE` disabled and `EMAIL_TEST_RECIPIENT` unset. Obtain approval, a controlled recipient and a sending address on a [verified Resend domain](https://resend.com/docs/dashboard/domains/introduction). Use an isolated environment without real applicant data. Set `EMAIL_API_KEY`, a bare `EMAIL_FROM` address and the correct HTTPS `APP_BASE_URL` through the environment. Disable link tracking and restart the test process. Never paste keys or links into reports.
2. Register the controlled address. Check the provider request, delivery event and actual inbox, including spam. Wait for the cooldown, resend and verify that the older link fails. Confirm the newest link, refresh the dashboard and test a second use. For expiry use a separate controlled registration and wait at least 30 minutes.
3. Apply, upload fictional documents, run the pipeline, record a committee decision, then click Notify twice. Confirm a single app notice, a single result email request, correct program and status, dashboard link and absence of sensitive details. Record the time, redacted evidence and inbox result separately. This checklist applies to the production configuration.

## Database and migration

| Version | Additions to the original v2 schema | Existing rows |
|---|---|---|
| 3 | `scholarships.coverage`, `coverage_province`, `coverage_municipality` | Unspecified with empty place names |
| 4 | `scholarships.funding_type` | Null unless both sponsor and original explicit funding suffix match Provincial Government or Private Donor Fund |
| 5 | `users.policy_accepted_at`, `policy_version` | Null, with no invented acceptance |
| 6 | `users.email_verified_at`, `verification_token_hash`, `verification_expires_at`, `verification_sent_at`, `verification_window_at`, `verification_count` | Null dates and hash, zero attempts. Link and limit times use Unix seconds. |
| 6 | `notifications.evaluation_id`, `email_status`, `email_provider_id` | Null references and provider IDs, unknown outcome |
| 7 | `scholarships.coverage_code`, `applications.locality_code` | Nullable ten-digit text identifiers. Only unambiguous matches are filled. No existing names, rankings or decisions are edited. |

1. Stop writers, back up the database consistently together with uploads and generated reports, and prove a restore works in a separate folder. Rehearse there first. Do not run the explicit reset command `python -m scripts.seed` on a database you want to keep.
2. `db.init_db` reads `PRAGMA user_version`. The older v0/v1 path rebuilds affected tables and normalizes invalid slot counts. Review those layouts separately. The populated migration evidence here covers v2 and v6. Starting from version 2, it checks column names, adds missing fields and commits the new version. Reopening version 7 does not repeat the changes. Restore a verified backup to roll back.
3. Compare application identifiers, scores, rankings, documents, decisions, notices and audit rows before and after. Check `PRAGMA user_version` equals 7, `PRAGMA integrity_check` returns ok, and `PRAGMA foreign_key_check` returns no rows. Verify another restart leaves the records unchanged.
4. Review unknown coverage and funding, student-number quality, and any existing conflicting awards with authorized staff. Do not fabricate confirmations. If a migration or comparison fails, keep writers stopped and restore the verified pre-upgrade backup with the matching software before reopening.

Automatic demo setup checks all eight tables under a write lock. This protects CSV-only databases that have no user accounts. It generates its sample input in a temporary directory. Existing databases, including old demonstration accounts, receive no automatic verification. The new demo fixture explicitly marks newly inserted fictional applicants verified for offline practice. The old reserved test addresses cannot receive mail. Use a separate fresh demo rather than resetting an old one.

## Verification record

The automated results below cover the four revisions, geographic integration and local email mode. The initial baseline ran on an isolated copy of the starting revision. Subsequent checks used temporary SQLite databases and mock external calls. Focused runs overlap and should not be added to the full-suite total.

| Check | Passed | Failures / errors |
|---|---:|---:|
| Original full suite, Python 3.14.7 | 131 | 0 / 0 |
| Location and scholarships | 26 | 0 / 0 |
| Funding, approval, slots, roles and browsing | 65 | 0 / 0 |
| Agreement, authentication and status | 33 | 0 / 0 |
| Verification, services, applicant, notice and privacy | 49 | 0 / 0 |
| Migration, seed and full journey | 9 | 0 / 0 |
| Upload cleanup and regression | 19 | 0 / 0 |
| Original post-presentation discovery | 164 | 0 / 0 |
| Revision 1.1 discovery | 176 | 0 / 0 |
| Final local discovery, including mocked test-mode mail | **185** | **0 / 0** |

The final discovery run took **86.672 seconds** on Windows with Python 3.14.7. It had zero skips. Dotenv loading was disabled. Email requests were simulated or mocked. [Test names and final output](revision-test-results.txt) are included. The migration test constructed a populated v2 fixture and compared every original column across eight tables after repeated initialization. Both fresh and migrated schemas passed integrity and foreign-key checks. The real development and deployed databases were not migrated in this session.

The 14 December Chrome headless checks on a temporary local server at 390 and 1344 CSS pixels covered combined browsing and reset, required coordinator funding and municipal creation with mocked province suggestions, unchecked agreement feedback and focus, simulated registration, and confirmation with an intercepted test link. They checked page overflow. These checks do not certify screen reader support, physical mobile devices, other browsers or a running Render deployment. The later Gmail demonstration is recorded under [Completed manual checks](#completed-manual-checks).

The 16 December rerun of `python -m tests.geography_browser` passed at both 390 and 1344 CSS pixels using the bundled release. These [geographic browser checks](psgc-integration.md#verification-and-manual-walkthrough) are separate from unittest discovery. The v6 upgrade test also compared every original column across all eight populated tables and checked integrity and foreign keys after two starts.

A separate startup check used a fresh demo database, matched all 37 documented API operations to Flask routes, checked the three sample roles and verified the seeded counts and ranking example. The credential review checked repository text and reachable local Git history for common secret formats and sensitive filenames. It found public examples and test fixtures, with no apparent live credentials. Local environment files and private databases were excluded.

## Files and code map

For follow-up files see the [Revision 1.1 inventory](psgc-integration.md). The following table describes the first four revisions. Paths are relative to the repository root. Names within a directory are grouped below. Use the Git commands below for the exact diff.

| Area | Created | Modified |
|---|---|---|
| Startup, data, configuration | — | `.env.example`, `app.py`, `config.py`, `db.py`, `render.yaml`, `models/scholarship.py`, `scripts/seed.py` |
| Routes and services | `services/verification.py` | `services/email.py`, `routes/application_routes.py`, `routes/auth_routes.py`, `routes/common.py`, `routes/evaluation_routes.py`, `routes/page_routes.py`, `routes/scholarship_routes.py` |
| Browser | `templates/privacy.html`, `templates/terms.html`, `templates/verify-email.html` | `static/css/style.css`, `static/js/app.js` and templates `applicant-dashboard.html`, `apply.html`, `base_app.html`, `base_public.html`, `dashboard.html`, `manage-scholarships.html`, `register.html`, `scholarship-detail.html`, `scholarships.html` |
| Tests in `tests/` | `test_awards.py`, `test_coverage.py`, `test_privacy.py`, `test_verification.py`, `test_revisions.py` | `helpers.py`, `test_api.py`, `test_auth_applicant_api.py`, `test_documents.py`, `test_form_quality.py`, `test_scholarships.py`, `test_services.py`, `test_status_and_slots.py` |
| Documentation and help | `docs/post-presentation-revisions.md`, `docs/revision-test-results.txt` | `README.md`, `docs/architecture.html`, `docs/ai-slop-guide.md`, `docs/pipeline.md`, `scripts/export_architecture.py`, `templates/architecture.html`, `templates/compare.html`, `templates/index.html` |

## API and roles

| Caller | New or changed surface |
|---|---|
| Public | `GET /privacy`, `/terms`, `/verify-email`. `POST /api/auth/register` checks agreement and email format. `POST /api/auth/verify-email` consumes a link. `GET /api/scholarships` combines `q`, `status`, `funding_type`, `region_code`, `province_code`, `locality_code` or nationwide coverage. Program list and detail return coverage and type. |
| Signed-in user | Login and `GET /api/auth/me` return `email_verified`. The original province list remains available to signed-in clients. All selectors use the public directory. |
| Applicant | `POST /api/auth/resend-verification` is account-bound. `POST /api/applications` requires confirmation. Own application responses include funding. Applicant withdrawal through `DELETE /api/applications/:id` is limited to pending submissions, matching the UI. |
| Coordinator | `POST /api/scholarships` and `PUT /api/scholarships/:id` validate classification and geography. `POST /api/applications/:id/notify` reports the saved notice and email outcome separately. |
| Committee | `POST /api/evaluations` serializes capacity and public approval checks. Both staff roles see funding in application lists, details and JSON rankings. CSV format is preserved. |

For a presentation, follow one request from the page to its Flask route, then to the database and back. Browser guidance helps the applicant fix a mistake quickly. The route enforces the same rule for a direct API client. A database transaction keeps a multi-step decision consistent under simultaneous requests. A token digest allows a link to be checked without saving a usable link. A versioned agreement shows what was accepted and when. The five-stage pipeline continues to rank candidates, while the committee controls decisions.

## Review and merge

The revision branch starts from `f312b75`. The location, classification, policy and mail commits are `2d26c22`, `7535dfd`, `fb71f69` and `0545239`. Commit `8b1ee82` guards startup against seeding over imported records. Commit `bef498b` adds workflow and migration regression coverage. The original report was committed as `e578513`. Revision 1.1 ends at `00d550d`. Commit `daf8ab9` limits Resend testing to one matching recipient and a loopback URL.

1. Inspect the branch and files. Confirm there are no unreviewed changes. Check that `main` is still the intended base.
2. Use the virtual environment and run the complete suite. Review the completed walkthroughs and migration checks. Recheck any workflow affected by later changes. Review the draft policies, pending owner decisions, email configuration and operational limitations separately.
3. If the base changes, review the differences and rerun tests before merging. After express approval only, merge locally using the second block or use the team's approved pull request workflow. Keep publishing and deployment separate.

```powershell
git status --short --branch
git log --oneline --reverse main..feature/post-presentation-revisions
git diff --name-status main...feature/post-presentation-revisions
git diff --check main...feature/post-presentation-revisions
git diff main...feature/post-presentation-revisions
python -m unittest discover -s tests -v
```

The following example has **not** been executed. After explicit approval, use it only when `main` remains an ancestor of the reviewed branch. A fast-forward preserves the individual commits and stops on divergence. Review automatic deployment settings before publishing changes.

```powershell
git switch main
git merge --ff-only feature/post-presentation-revisions
python -m unittest discover -s tests -v
```

Before any live use, restrict staff accounts, remove shared demo access, use stable private secrets and persistent storage, approve backup and retention procedures, and check delivery again with an authorized production domain. Review each future PSGC release before replacing the bundled directory. The [Render free service documentation](https://render.com/docs/free) describes the loss of local data on restart. A working demo is insufficient evidence of durable storage or institutional approval.
