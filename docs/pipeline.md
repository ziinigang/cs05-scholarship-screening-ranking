# Processing pipeline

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

| Stage | File | Input | Output |
|---|---|---|---|
| Acquire | `pipeline/acquire.py` | optional CSV path, database connection | list of raw row dictionaries |
| Validate | `pipeline/validate.py` | raw rows | typed rows; bad rows rejected with a reason (custom exceptions) |
| Clean | `pipeline/clean.py` | typed rows | trimmed, normalized rows; duplicates dropped using a `set` |
| Process | `pipeline/process.py` | clean rows | each row gets status, score, rank, reason |
| Store | `pipeline/store.py` | processed rows | rows upserted into `applications`; each stage logged in `pipeline_runs` |

Rule values (weights, GWA limit, income ceiling) are in `config.py`. Run it with `python -m pipeline.run`.
