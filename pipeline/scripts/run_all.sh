#!/usr/bin/env bash
# Rebuild everything from raw exports. Usage: bash scripts/run_all.sh [/path/to/finops] [YYYY-MM]
set -euo pipefail
ROOT="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
S="$ROOT/scripts"
python3 "$S/01_generate_mock_exports.py" "$ROOT"     # skip when using real exports
python3 "$S/02_normalize_allocate.py" "$ROOT"
python3 "$S/05_optimization_scorecard.py" "$ROOT"
python3 "$S/03_build_reports.py" "$ROOT" ${2:-}
python3 "$S/04_export_workbook.py" "$ROOT"
python3 "$S/06_build_review_deck.py"   # review deck files; publish separately
