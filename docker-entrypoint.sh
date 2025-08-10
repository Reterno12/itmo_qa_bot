#!/usr/bin/env sh
set -e

# Options (can be overridden via env):
: "${RUN_TESTS:=1}"
: "${RUN_PREPARE:=1}"

PY="python"

echo "[entrypoint] Using Python: $(python --version)"

if [ "$RUN_TESTS" = "1" ]; then
  echo "[entrypoint] Running tests..."
  $PY -m pytest -q || {
    echo "[entrypoint] Tests failed" >&2
    exit 1
  }
else
  echo "[entrypoint] Skipping tests (RUN_TESTS=$RUN_TESTS)"
fi

if [ "$RUN_PREPARE" = "1" ]; then
  echo "[entrypoint] Preparing data (parse -> download -> prepare_plans -> dedup)..."
  $PY -m src.parsing_clean
  $PY -m src.download_plan || true
  $PY -m src.prepare_study_plans || true
  $PY -m src.deduplicate
else
  echo "[entrypoint] Skipping data preparation (RUN_PREPARE=$RUN_PREPARE)"
fi

echo "[entrypoint] Starting bot..."
exec $PY -m src.bot
