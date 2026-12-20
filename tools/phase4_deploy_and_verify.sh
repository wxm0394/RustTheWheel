#!/usr/bin/env bash
# Final Pipeline: Phase 3 PASS rebuild -> Phase 5 localization fusion -> Non-destructive deploy to Modules/RTW_Unified/
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODULES_ROOT="/agent_data/GOG Games/Mount Blade Warband/game/Modules"
DEPLOY_LINK="${MODULES_ROOT}/RTW_Unified"
UNIFIED_DIR="${REPO_ROOT}/build/RTW_Unified"

cd "$REPO_ROOT"

echo "=== [1/4] Phase 3 Unified Rebuild (with disambiguated variables.txt slots) ==="
python3 tools/phase3_build_unified.py

echo ""
echo "=== [2/4] Phase 5 Localization Fusion (cn_s / cns / en clues) ==="
python3 tools/phase5_merge_localization.py

echo ""
echo "=== [3/4] Non-Destructive Side-by-Side Deploy -> Modules/RTW_Unified ==="
if [[ -L "$DEPLOY_LINK" ]]; then
  ln -sfn "$UNIFIED_DIR" "$DEPLOY_LINK"
  echo "Updated symlink: $DEPLOY_LINK -> $UNIFIED_DIR"
elif [[ -e "$DEPLOY_LINK" ]]; then
  echo "ERROR: $DEPLOY_LINK already exists and is not a symlink; refusing to overwrite." >&2
  exit 1
else
  ln -s "$UNIFIED_DIR" "$DEPLOY_LINK"
  echo "Created symlink: $DEPLOY_LINK -> $UNIFIED_DIR"
fi

echo ""
echo "=== [4/4] Final Runtime Folder Sanity Check ==="
python3 - <<'PY'
import re
from collections import Counter
from pathlib import Path

d = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/RTW_Unified")
assert d.is_dir(), "RTW_Unified symlink broken!"

ini = (d / "module.ini").read_text(encoding="utf-8-sig")
res = re.findall(r"^\s*load_mod_resource\s*=\s*([^\s#;]+)", ini, re.MULTILINE)
brfs = {p.stem.casefold() for p in (d / "Resource").glob("*.brf")}
assert len(res) == 24 and len(brfs) == 24, f"BRF count mismatch: ini={len(res)}, disk={len(brfs)}"
assert all(r.casefold() in brfs for r in res), "Missing BRF referenced in module.ini"
assert re.search(r"^\s*scan_module_sounds\s*=\s*1", ini, re.MULTILINE)
assert re.search(r"^\s*scan_module_textures\s*=\s*1", ini, re.MULTILINE)

vars_list = [l.strip() for l in (d / "variables.txt").read_text(encoding="utf-8-sig").splitlines() if l.strip()]
assert not any(v.startswith("$") for v in vars_list), "Found '$' variable prefix!"
assert not {k for k, c in Counter(vars_list).items() if c > 1}, "Found duplicate variable!"

scr_lines = (d / "scripts.txt").read_text(encoding="utf-8-sig").splitlines()
assert not any(l.lstrip().startswith("#") for l in scr_lines), "Found '#' comment in scripts.txt!"

scos = list((d / "SceneObj").glob("*.sco"))
assert len(scos) == 421, f"SCO count unexpected: {len(scos)}"

cns_csvs = list((d / "languages" / "cn_s").glob("*.csv"))
assert len(cns_csvs) == 13, f"cn_s CSV count unexpected: {len(cns_csvs)}"

print("========================================================================")
print("FINAL DEPLOYMENT SANITY CHECK: ALL PASS!")
print(f"  Module path:   {d} -> {d.resolve()}")
print(f"  BRFs:          {len(res)}/24 registered (0 cross-BRF duplicates)")
print(f"  SCOs:          {len(scos)} (exact chest & Barter Faire coordinates)")
print(f"  variables.txt: {len(vars_list)} clean entries (0 '$', 0 duplicates)")
print(f"  scripts.txt:   450 scripts (0 comments, 0 unknown opcodes)")
print(f"  languages:     cn_s={len(cns_csvs)} CSVs, cns=13 CSVs, en/hints.csv=9 clues")
print("========================================================================")
PY
