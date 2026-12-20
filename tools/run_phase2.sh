#!/usr/bin/env bash
# Phase 2 One-Click Binary Asset Merge & Verification
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

python3 tools/phase2_merge_assets.py

echo ""
echo "=== Re-running Phase 0/1 Gate to confirm module.ini & baseline stay green ==="
python3 tools/phase0_phase1_verify.py --skip-inventory
