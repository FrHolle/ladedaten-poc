#!/usr/bin/env bash
# One command to verify the whole project: formatting, lint, tests.
# Usage: ./check.sh            (needs .venv, see README)
set -euo pipefail
cd "$(dirname "$0")"

echo "1/3 Formatting (ruff format --check)"
.venv/bin/ruff format --check .

echo "2/3 Lint (ruff check)"
.venv/bin/ruff check .

echo "3/3 Tests (pytest)"
.venv/bin/pytest

echo "OK – all checks passed."
