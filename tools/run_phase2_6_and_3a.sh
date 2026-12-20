#!/usr/bin/env bash
# Phase 2.6 (BRF zero-duplicate dedup) + Phase 3A (full-table symbolic diff catalog)
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

python3 tools/phase2_dedup_splatterhouse.py
echo ""
python3 tools/phase3_audit_bloodwb_diff.py
