#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEV="$ROOT/dev"
PROD="$ROOT/prod"
LOGS="$ROOT/logs"
PIPELINE="$ROOT/pipeline/cademycode_pipeline.py"
CHANGELOG="$DEV/changelog.csv"
CLEAN_DB="$DEV/cademycode_clean.db"
ANALYTICS_CSV="$DEV/cademycode_analytics.csv"

mkdir -p "$LOGS" "$PROD"

echo "Running pipeline..."
python "$PIPELINE" \
  --src-db "$DEV/cademycode.db" \
  --clean-db "$CLEAN_DB" \
  --out-csv "$ANALYTICS_CSV" \
  --changelog "$CHANGELOG" \
  --log-dir "$LOGS"

echo "Pipeline completed."

if [[ ! -f "$CHANGELOG" ]]; then
  echo "ERROR: changelog not found at $CHANGELOG"; exit 1
fi

LAST_LINE=$(tail -n 1 "$CHANGELOG")
LAST_NOTES=$(echo "$LAST_LINE" | awk -F',' '{print $NF}')

if echo "$LAST_NOTES" | grep -qi "FAILED"; then
  echo "❌ Pipeline failed. Skipping promotion."
  exit 1
fi

echo "✔ Pipeline succeeded. Promoting to prod/ ..."
cp "$CLEAN_DB" "$PROD/"
cp "$ANALYTICS_CSV" "$PROD/"
cp "$CHANGELOG" "$PROD/"
cp "$LOGS/pipeline.log" "$PROD/pipeline.log" || true

echo "✔ Promotion complete: $PROD"
