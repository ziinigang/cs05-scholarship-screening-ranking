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
| Process | `pipeline/process.py` | Clean rows and each scholarship's rules (`models/scholarship.py`) | Each row gets status, score, rank and reason. Missing required documents or essay score → `pending`. Fails the program's GWA or income rule → `ineligible`. Otherwise `eligible`, scored and ranked inside its program |
| Store | `pipeline/store.py` | Processed rows | Rows upserted into `applications` on (scholarship, student number); each stage logged in `pipeline_runs`; `pipeline/run.py` writes `data/processed/last_run_report.csv` |

Every stage inherits from `PipelineStage` (`pipeline/base.py`) and overrides `run()`. `execute()` records records in, records out, rejects, status (`done` or `failed`) and seconds.

Default rule values (weights, GWA limit, income ceiling, required documents) are in `config.py`; each scholarship can override the GWA limit, income ceiling and target province.

Run it with `python -m pipeline.run`, or press **Run now** on the Pipeline page as a coordinator.
