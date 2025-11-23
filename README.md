# Cademycode – Analytics Data Pipeline (Portfolio Version)

This repository contains a production-style **data engineering pipeline** that converts a messy operational SQLite database into a single analytics table, complete with **unit tests, logging, a changelog**, and **automated promotion** to a production folder via Bash (Git Bash compatible).

## Overview
- **Source**: `dev/cademycode.db` (SQLite)
- **Outputs**:
  - `pipeline` builds a flattened analytics table
  - `prod/` receives promoted artifacts on successful runs
- **Guardrails**: schema tests, join integrity check, data freshness check
- **Observability**: `logs/` and `changelog.csv`
- **Automation**: `scripts/run_pipeline.sh` (Bash) and `scripts/run_pipeline.ps1` (PowerShell)

## Repo Structure
```
cademycode-pipeline/
├─ dev/                         # Working area (inputs)
│  └─ cademycode.db            # Starter DB (provided)
├─ prod/                        # Production (promoted outputs)
│  └─ .gitkeep
├─ pipeline/
│  └─ cademycode_pipeline.py   # Main ETL + tests + logs + changelog
├─ scripts/
│  ├─ run_pipeline.sh          # Git Bash automation (dev -> prod)
│  └─ run_pipeline.ps1         # PowerShell automation (dev -> prod)
├─ tests/
│  └─ test_pipeline.py         # Example pytest guardrails
├─ logs/                       # Runtime logs (ignored by git)
│  └─ .gitkeep
├─ docs/
│  └─ writeup.md               # Portfolio writeup (high-level overview)
├─ requirements.txt
├─ .gitignore
└─ README.md                   # This file
```

## Quickstart (Git Bash)
```bash
# 1) Create venv and install deps (optional)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2) Run the pipeline (writes outputs + changelog + logs)
python ./pipeline/cademycode_pipeline.py   --src-db "./dev/cademycode.db"   --clean-db "./dev/cademycode_clean.db"   --out-csv "./dev/cademycode_analytics.csv"   --changelog "./dev/changelog.csv"   --log-dir "./logs"

# 3) Promote to production (only if tests passed)
bash ./scripts/run_pipeline.sh
```

## Quickstart (PowerShell)
```powershell
# 1) Create venv and install deps (optional)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2) Run the pipeline
python .\pipeline\cademycode_pipeline.py `
  --src-db ".\dev\cademycode.db" `
  --clean-db ".\dev\cademycode_clean.db" `
  --out-csv ".\dev\cademycode_analytics.csv" `
  --changelog ".\dev\changelog.csv" `
  --log-dir ".\logs"

# 3) Promote to production
powershell -ExecutionPolicy Bypass -File .\scripts\run_pipeline.ps1
```

## Tests (optional)
```bash
pip install pytest
pytest -q
```

## Notes
- `prod/` is ignored by `.gitignore`. In a real deployment, you may want to version production artifacts differently.
- The pipeline enforces schema stability and safe joins before promotion.
