#!/usr/bin/env bash
# Phase 6: Generate staged Thinny Atlantic map + parties + 2D preview PNG
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

python3 tools/phase6_generate_thinny_map.py
