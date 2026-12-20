#!/usr/bin/env bash
# Phase 0 + Phase 1 One-Click Execution & Verification Gate
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

echo "=== [1/6] Git Baseline Tag & Feature Branch ==="
if ! git rev-parse -q --verify refs/tags/v0-rtw-baseline >/dev/null; then
  git tag -a v0-rtw-baseline -m "RTW 1.174 baseline before BloodWB merge"
  echo "Created tag: v0-rtw-baseline"
else
  echo "Tag v0-rtw-baseline already exists."
fi

CURRENT_BRANCH="$(git rev-parse --abbrev-ref HEAD)"
if [[ "$CURRENT_BRANCH" != "feat/rtw-blood-full-merge" ]]; then
  if git show-ref --verify --quiet refs/heads/feat/rtw-blood-full-merge; then
    git checkout feat/rtw-blood-full-merge
  else
    git checkout -b feat/rtw-blood-full-merge
  fi
fi

echo "=== [2/6] Phase 0 Binary Audio Cross-Copy & Junk Quarantine ==="
python3 tools/phase0_phase1_verify.py --fix-audio --clean-junk --skip-inventory || true

echo "=== [3/6] Phase 1 Clean Rebuild of rtw_port/ -> py3_out/ ==="
bash rtw_port/build_module.sh

echo "=== [4/6] Sync py3_out/*.txt -> build/RustTheWheel_Warband/ ==="
cp -f py3_out/*.txt build/RustTheWheel_Warband/

echo "=== [5/6] Run Existing Scanner & Decompiler Test Suites ==="
python3 tools/test_scanner.py
python3 tools/test_decompiler.py

echo "=== [6/6] Run Full Phase 0 + Phase 1 Gate & Resource Diff Inventory ==="
python3 tools/phase0_phase1_verify.py
