# Processing pipeline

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

| Stage | File | Input | Output |
|---|---|---|---|
| Acquire | `pipeline/acquire.py` | Optional CSV path (rows without `scholarship_id` get the chosen program), database connection | Raw row dictionaries. Stored applications are read 100 rows at a time; online ones carry the set of uploaded document types, CSV rows are paper submissions (`documents = None`) |
| Validate | `pipeline/validate.py` | Raw rows | Typed rows; bad rows rejected with a reason (`MissingFieldError`, `InvalidGWAError`, `InvalidIncomeError`, `InvalidScoreError`, `InvalidScholarshipError`) |
| Clean | `pipeline/clean.py` | Typed rows | Trimmed, normalized rows; missing scholarship filled; duplicate (scholarship, student number) pairs dropped using a `set` (`DuplicateApplicationError`) |
| Process | `pipeline/process.py` | Clean rows and each scholarship's rules (`models/scholarship.py`) | Each row gets status, score, rank and reason. A failed GWA or income check gives `ineligible`. Otherwise missing required documents give `pending`. Only `eligible` applicants receive a rank within the program |
| Store | `pipeline/store.py` | Processed rows | Rows upserted into `applications` on (scholarship, student number); each stage logged in `pipeline_runs`; `pipeline/run.py` writes `processed/last_run_report.csv` next to the selected database |

Every stage inherits from `PipelineStage` (`pipeline/base.py`) and overrides `run()`. `execute()` logs input count, output count, rejects, status (`done` or `failed`) and seconds.

Default rule values (weights, GWA limit, income ceiling, required documents) are in `config.py`; each scholarship can override the GWA limit, income ceiling and target province.

## How the revisions interact with the pipeline

Revision 1.1 passes an optional `locality_code` through Acquire, Validate and Store. A valid independent locality can have an empty province. Its code identifies the region without manufacturing a province for scoring. Legacy CSVs retain the original name fields. Only reliable name pairs receive a code. A supplied code and contradictory names cause a validation rejection. See the [PSGC reference](psgc-integration.md).

Verified applicants can submit online. Imported paper applications still use the CSV path. Coverage narrows the browsing list only. Eligibility uses GWA, income and, for online submissions, document completeness. Each program's separate target province determines the 15 residency points. The weights remain 50% GWA, 35% income and 15% residency. An optional essay score is validated and stored for reference only. It has no effect on ranking. Ties on the two-decimal score favor lower income, then earlier pipeline input order.

For example, GWA 1.50 earns 43.75 points. Annual income of PHP 120,000 against a PHP 250,000 ceiling earns 18.20. Matching the target adds 15, for a total of **76.95**. The integration test in [test_revisions.py](../tests/test_revisions.py) checks this result with a different coverage province and no essay.

After ranking, only the committee decides. Approval checks slots and current public awards inside one SQLite write transaction. A waitlist entry requires a committee decision. A coordinator can then send a notice. The team observed the same score of **76.95** in its [four-program walkthrough](post-presentation-revisions.md#completed-manual-checks). See the [revision guide](post-presentation-revisions.md) for identity matching, email and migration checks.

Use **Run now** on the Pipeline page as a coordinator to process existing records without a file. The command `python -m pipeline.run` imports the default sample CSV and writes results. It reads `DATABASE_PATH` from the shell through `config.py` without starting Flask. Use it only in a disposable demo with an explicit temporary database path.
