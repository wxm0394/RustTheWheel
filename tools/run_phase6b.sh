#!/usr/bin/env bash
# Phase 6B: Apply Thinny Atlantic v7 map + full settlement overhaul to RTW_Unified
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

python3 tools/phase6b_apply_thinny_overhaul.py
