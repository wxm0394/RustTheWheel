#!/usr/bin/env bash
# Linux build script for rtw_port (Warband 1.174 Module System, Python 3)
# Mirrors rtw_port/build_module.bat with fail-fast execution and automatic export_dir creation.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python3}"
KEEP_CACHE=0

usage() {
  cat <<'EOF'
Usage: build_module.sh [OPTIONS]

Options:
  --python <bin>   Python interpreter to use (default: $PYTHON or python3)
  --keep-cache     Keep __pycache__ and *.pyc files after build
  -h, --help       Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --python)
      PYTHON="$2"
      shift 2
      ;;
    --keep-cache)
      KEEP_CACHE=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "ERROR: Unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "ERROR: Python interpreter not found: $PYTHON" >&2
  exit 1
fi

cd "$SCRIPT_DIR"

EXPORT_DIR="$("$PYTHON" -c 'import module_info; print(module_info.export_dir)')"
if [[ -z "$EXPORT_DIR" ]]; then
  echo "ERROR: module_info.export_dir is empty" >&2
  exit 1
fi

mkdir -p "$EXPORT_DIR"

echo "============================================================"
echo "RTW Warband 1.174 Module System Build (Linux)"
echo "  Workdir:    $SCRIPT_DIR"
echo "  Python:     $($PYTHON --version 2>&1)"
echo "  Export dir: $EXPORT_DIR"
echo "============================================================"

STEPS=(
  process_init.py
  process_global_variables.py
  process_strings.py
  process_skills.py
  process_music.py
  process_animations.py
  process_meshes.py
  process_sounds.py
  process_skins.py
  process_map_icons.py
  process_factions.py
  process_items.py
  process_scenes.py
  process_troops.py
  process_particle_sys.py
  process_scene_props.py
  process_tableau_materials.py
  process_presentations.py
  process_party_tmps.py
  process_parties.py
  process_quests.py
  process_info_pages.py
  process_scripts.py
  process_mission_tmps.py
  process_game_menus.py
  process_simple_triggers.py
  process_dialogs.py
  process_global_variables_unused.py
  process_postfx.py
)

TOTAL=${#STEPS[@]}
START_TS=$(date +%s)

for i in "${!STEPS[@]}"; do
  STEP_NUM=$((i + 1))
  SCRIPT="${STEPS[$i]}"
  printf "[%02d/%02d] Running %s...\n" "$STEP_NUM" "$TOTAL" "$SCRIPT"
  "$PYTHON" "$SCRIPT"
done

if [[ "$KEEP_CACHE" -eq 0 ]]; then
  echo "Cleaning __pycache__ and *.pyc..."
  find "$SCRIPT_DIR" -maxdepth 2 -type d -name "__pycache__" -exec rm -rf {} +
  find "$SCRIPT_DIR" -maxdepth 1 -type f -name "*.pyc" -delete
fi

END_TS=$(date +%s)
ELAPSED=$((END_TS - START_TS))
TXT_COUNT=$(find "$EXPORT_DIR" -maxdepth 1 -type f -name "*.txt" | wc -l | tr -d ' ')

echo "============================================================"
echo "Build finished successfully in ${ELAPSED}s."
echo "Exported ${TXT_COUNT} .txt files to: $EXPORT_DIR"
echo "============================================================"
