#!/usr/bin/env bash
# Phase 3: Build unified RTW + BloodWB module into build/RTW_Unified/ and verify
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

python3 tools/phase3_build_unified.py
