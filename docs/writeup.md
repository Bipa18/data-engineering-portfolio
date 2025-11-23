# Portfolio Writeup — Cademycode Data Pipeline

**Goal**: Build a reliable, observable data pipeline that converts messy operational data into a clean, analytics-ready dataset.

## Cleaning & Transformation
- Parse JSON `contact_info` → `email`, `phone`, `mailing_address`, `city`, `state`, `zip`, `country`
- Normalize types: numeric IDs, `dob` to datetime, categorical `sex` to {M, F, U}
- Deduplicate by `uuid`
- Derived features: `age_years`, `courses_per_hour`
- Safe left-joins to build a single flattened analytics table

## Guardrails (Unit Tests)
- **Schema match** vs. previous analytics (prevents drift breaking dashboards)
- **Join integrity**: analytics rows ≥ student rows (no row loss)
- **New-data check**: warn on stale or identical runs

## Observability
- `logs/pipeline.log` and `logs/pipeline_error.log`
- `dev/changelog.csv` versioned with UTC timestamp + quality metrics

## Automation
- `scripts/run_pipeline.sh` (Git Bash) and `scripts/run_pipeline.ps1`
- Only promotes to `prod/` if tests pass and changelog marks success

## Why this matters
- Shows real-world engineering practice: validation, logging, promotion gate, reproducibility.
