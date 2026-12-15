# Processing pipeline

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

| Stage | File | Input | Output |
|---|---|---|---|
| Acquire | `pipeline/acquire.py` | Optional CSV path (rows without `scholarship_id` get the chosen program), database connection | Raw row dictionaries. Stored applications are read 100 rows at a time; online ones carry the set of uploaded document types, CSV rows are paper submissions (`documents = None`) |
| Validate | `pipeline/validate.py` | Raw rows | Typed rows; bad rows rejected with a reason (`MissingFieldError`, `InvalidGWAError`, `InvalidIncomeError`, `InvalidScoreError`, `InvalidScholarshipError`) |
| Clean | `pipeline/clean.py` | Typed rows | Trimmed, normalized rows; missing scholarship filled; duplicate (scholarship, student number) pairs dropped using a `set` (`DuplicateApplicationError`) |
| Process | `pipeline/process.py` | Clean rows and each scholarship's rules (`models/scholarship.py`) | Each row gets status, score, rank and reason. Missing required documents → `pending`. Fails the program's GWA or income rule → `ineligible`. Otherwise `eligible`, scored and ranked inside its program |
| Store | `pipeline/store.py` | Processed rows | Rows upserted into `applications` on (scholarship, student number); each stage logged in `pipeline_runs`; `pipeline/run.py` writes `data/processed/last_run_report.csv` |

Every stage inherits from `PipelineStage` (`pipeline/base.py`) and overrides `run()`. `execute()` records records in, records out, rejects, status (`done` or `failed`) and seconds.

Default rule values (weights, GWA limit, income ceiling, required documents) are in `config.py`; each scholarship can override the GWA limit, income ceiling and target province.

## How the revisions interact with the pipeline

Revision 1.1 passes an optional `locality_code` through Acquire, Validate and Store. A valid independent locality can have an empty province. Its code identifies the region without manufacturing a province for scoring. Legacy CSVs retain the original name fields. Only reliable name pairs receive a code. A supplied code and contradictory names cause a validation rejection. See the [PSGC reference](psgc-integration.md).

Verified applicants can submit online. Imported paper applications still use the CSV path. Coverage narrows the browsing list only. Eligibility uses GWA, income and, for online submissions, document completeness. Each program's separate target province determines the 15 residency points. The weights remain 50% GWA, 35% income and 15% residency. An optional essay score is validated when supplied and has no weight.

For example, GWA 1.50 earns 43.75 points. Annual income of PHP 120,000 against a PHP 250,000 ceiling earns 18.20. Matching the target adds 15, for a total of **76.95**. The integration test in [test_revisions.py](../tests/test_revisions.py) checks this result with a different coverage province and no essay.

After ranking, only the committee decides. Approval checks slots and current public awards inside one SQLite write transaction. A waitlist entry requires a committee decision. A coordinator can then send a notice. See the [revision guide](post-presentation-revisions.md) for identity matching, email and migration checks.

Use **Run now** on the Pipeline page as a coordinator to process existing records without a file. The command `python -m pipeline.run` includes the default sample CSV and writes results, so use it only in a disposable demo environment.
