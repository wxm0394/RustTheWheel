#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 0 + Phase 1 Verification, Resource Diff Inventory & Baseline Fixup Tool.

Covers:
  - Phase 0: module.ini manifest/sound flags, Music/Sounds cross-reference fixup,
             skins.txt voice sound cross-check, Textures/ junk quarantine.
  - Resource Diff: Full MD5 comparison of BloodWB vs RustTheWheel across Resource,
                   SceneObj, Textures, Music, Sounds, languages, and root files.
                   Writes docs/resource_diff_inventory.json.
  - Phase 1: rtw_port/ -> py3_out/ vs build/RustTheWheel_Warband/ build parity,
             variables.txt hygiene, scripts.txt integrity, and Warband 1.174 opcode Check A.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_RTW_BUILD = PROJECT_ROOT / "build" / "RustTheWheel_Warband"
DEFAULT_PY3_OUT = PROJECT_ROOT / "py3_out"
DEFAULT_BLOODWB = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/BloodWB")
DEFAULT_QUARANTINE = PROJECT_ROOT / "build" / "_quarantine_phase0"
DEFAULT_INVENTORY_OUT = PROJECT_ROOT / "docs" / "resource_diff_inventory.json"

JUNK_TEXTURE_NAMES = {"thumbs.db", "m1a1.mtl"}


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_module_ini(ini_path: Path) -> dict:
    text = ini_path.read_text(encoding="utf-8-sig", errors="replace")
    mod_resources = re.findall(r"^\s*load_mod_resource\s*=\s*([^\s#;]+)", text, re.MULTILINE)
    m_tex = re.search(r"^\s*scan_module_textures\s*=\s*(\d+)", text, re.MULTILINE)
    m_snd = re.search(r"^\s*scan_module_sounds\s*=\s*(\d+)", text, re.MULTILINE)
    return {
        "scan_module_textures": int(m_tex.group(1)) if m_tex else None,
        "scan_module_sounds": int(m_snd.group(1)) if m_snd else None,
        "load_mod_resource": mod_resources,
    }


def check_phase0(rtw_dir: Path, fix_audio: bool = False, clean_junk: bool = False) -> tuple[bool, dict]:
    print("=" * 72)
    print("PHASE 0: RTW BASELINE INTEGRITY & RESOURCE FIXUP")
    print("=" * 72)
    ok = True
    report: dict = {"actions": [], "warnings": [], "errors": []}

    # 1. module.ini & Resource/*.brf
    ini_info = parse_module_ini(rtw_dir / "module.ini")
    res_dir = rtw_dir / "Resource"
    local_brfs = {p.stem.casefold(): p.name for p in res_dir.iterdir() if p.is_file() and p.suffix.casefold() == ".brf"}
    ini_brfs = ini_info["load_mod_resource"]
    ini_keys = {Path(x).stem.casefold() for x in ini_brfs}

    missing_brf = [x for x in ini_brfs if Path(x).stem.casefold() not in local_brfs]
    unregistered_brf = [v for k, v in sorted(local_brfs.items()) if k not in ini_keys]
    print(f"[module.ini] scan_module_textures={ini_info['scan_module_textures']}, scan_module_sounds={ini_info['scan_module_sounds']}")
    print(f"[Resource/]  module.ini={len(ini_brfs)}, local BRFs={len(local_brfs)}, missing={len(missing_brf)}, unregistered={len(unregistered_brf)}")
    if ini_info["scan_module_textures"] != 1 or ini_info["scan_module_sounds"] != 1:
        report["errors"].append("module.ini must have scan_module_textures=1 and scan_module_sounds=1")
        ok = False
    if missing_brf:
        report["errors"].append(f"Missing BRFs listed in module.ini: {missing_brf}")
        ok = False
    if unregistered_brf:
        report["warnings"].append(f"Unregistered local BRFs: {unregistered_brf}")

    # 2. music.txt vs Music/ (plus cross-copy from Sounds/ if --fix-audio)
    music_dir = rtw_dir / "Music"
    sounds_dir = rtw_dir / "Sounds"
    music_lines = [l.strip() for l in (rtw_dir / "music.txt").read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    music_refs = sorted({l.split()[0] for l in music_lines[1:] if l.split()[0] != "cant_find_this.ogg"})
    missing_music = []
    for fname in music_refs:
        target = music_dir / fname
        if not target.is_file():
            alt = sounds_dir / fname
            if fix_audio and alt.is_file():
                shutil.copy2(alt, target)
                report["actions"].append(f"Copied missing music {fname} from Sounds/ -> Music/")
            else:
                missing_music.append(fname)
    print(f"[Music/]     referenced={len(music_refs)}, missing={missing_music}")
    if missing_music:
        report["errors"].append(f"Missing files in Music/: {missing_music}")
        ok = False

    # 3. sounds.txt custom module audio vs Sounds/ (plus cross-copy from Music/ if --fix-audio)
    snd_lines = [l.strip() for l in (rtw_dir / "sounds.txt").read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    sample_count = int(snd_lines[1])
    sample_files = [l.split()[0] for l in snd_lines[2 : 2 + sample_count]]
    # Check which sample files exist in Music/ or Sounds/ (module custom audio)
    music_files_set = {p.name for p in music_dir.iterdir() if p.is_file()}
    sounds_files_set = {p.name for p in sounds_dir.iterdir() if p.is_file()}
    missing_custom_sounds = []
    for fname in sorted(set(sample_files)):
        if fname not in sounds_files_set and fname in music_files_set:
            if fix_audio:
                shutil.copy2(music_dir / fname, sounds_dir / fname)
                sounds_files_set.add(fname)
                report["actions"].append(f"Copied missing custom sound {fname} from Music/ -> Sounds/")
            else:
                missing_custom_sounds.append(fname)
    print(f"[Sounds/]    samples={sample_count}, custom-in-Music-only missing from Sounds/={missing_custom_sounds}")
    if missing_custom_sounds:
        report["errors"].append(f"Custom sounds referenced in sounds.txt missing from Sounds/: {missing_custom_sounds}")
        ok = False

    # 4. skins.txt snd_* cross-check against sounds.txt
    sound_defs = {l.split()[0] for l in snd_lines[3 + sample_count :] if l.split()[0].startswith("snd_")}
    skins_text = (rtw_dir / "skins.txt").read_text(encoding="utf-8-sig", errors="replace")
    skin_snds = sorted(set(re.findall(r"\bsnd_[A-Za-z0-9_]+", skins_text)))
    missing_skin_snds = [s for s in skin_snds if s not in sound_defs]
    print(f"[skins.txt]  referenced sounds={len(skin_snds)}, missing from sounds.txt={missing_skin_snds}")
    if missing_skin_snds:
        report["warnings"].append(
            f"skins.txt references Warband sounds not yet in RTW sounds.txt (will resolve in Phase 3/4 sound merge): {missing_skin_snds}"
        )

    # 5. Textures/ junk check
    tex_dir = rtw_dir / "Textures"
    junk_found = [p for p in tex_dir.iterdir() if p.is_file() and p.name.casefold() in JUNK_TEXTURE_NAMES]
    if clean_junk and junk_found:
        DEFAULT_QUARANTINE.mkdir(parents=True, exist_ok=True)
        for p in junk_found:
            dst = DEFAULT_QUARANTINE / p.name
            shutil.move(str(p), str(dst))
            report["actions"].append(f"Quarantined junk file Textures/{p.name} -> {dst}")
        junk_found = []
    print(f"[Textures/]  junk files remaining={[p.name for p in junk_found]}")
    if junk_found:
        report["warnings"].append(f"Non-texture junk files in Textures/: {[p.name for p in junk_found]}")

    for act in report["actions"]:
        print(f"  [FIXED] {act}")
    for warn in report["warnings"]:
        print(f"  [WARN]  {warn}")
    for err in report["errors"]:
        print(f"  [ERROR] {err}")
    print(f"Phase 0 status: {'PASS' if ok else 'FAIL'}")
    return ok, report


def diff_dir_bucket(blood_dir: Path, rtw_dir: Path, recursive: bool = False) -> dict:
    def collect(root: Path) -> dict[str, Path]:
        if not root.is_dir():
            return {}
        it = root.rglob("*") if recursive else root.iterdir()
        return {
            str(p.relative_to(root)): p
            for p in it
            if p.is_file() and p.name.casefold() != "readme.txt"
        }

    b_files = collect(blood_dir)
    r_files = collect(rtw_dir)
    b_keys = set(b_files)
    r_keys = set(r_files)
    only_blood = sorted(b_keys - r_keys)
    only_rtw = sorted(r_keys - b_keys)
    both = sorted(b_keys & r_keys)
    identical = []
    different = []
    for k in both:
        if md5_file(b_files[k]) == md5_file(r_files[k]):
            identical.append(k)
        else:
            different.append(
                {
                    "file": k,
                    "bloodwb_size": b_files[k].stat().st_size,
                    "rtw_size": r_files[k].stat().st_size,
                    "bloodwb_md5": md5_file(b_files[k]),
                    "rtw_md5": md5_file(r_files[k]),
                }
            )
    return {
        "bloodwb_count": len(b_files),
        "rtw_count": len(r_files),
        "only_in_bloodwb_count": len(only_blood),
        "only_in_rtw_count": len(only_rtw),
        "identical_count": len(identical),
        "different_count": len(different),
        "only_in_bloodwb": only_blood,
        "only_in_rtw": only_rtw,
        "different": different,
    }


def generate_resource_inventory(bloodwb_dir: Path, rtw_dir: Path, out_path: Path) -> dict:
    print("\n" + "=" * 72)
    print("FULL RESOURCE DIFF INVENTORY (BloodWB vs RustTheWheel)")
    print("=" * 72)
    if not bloodwb_dir.is_dir():
        print(f"WARNING: BloodWB directory not accessible: {bloodwb_dir}")
        return {}

    inventory = {
        "bloodwb_dir": str(bloodwb_dir),
        "rtw_dir": str(rtw_dir),
        "buckets": {
            "Resource": diff_dir_bucket(bloodwb_dir / "Resource", rtw_dir / "Resource"),
            "SceneObj": diff_dir_bucket(bloodwb_dir / "SceneObj", rtw_dir / "SceneObj"),
            "Textures": diff_dir_bucket(bloodwb_dir / "Textures", rtw_dir / "Textures"),
            "Music": diff_dir_bucket(bloodwb_dir / "Music", rtw_dir / "Music"),
            "Sounds": diff_dir_bucket(bloodwb_dir / "Sounds", rtw_dir / "Sounds"),
            "languages": diff_dir_bucket(bloodwb_dir / "languages", rtw_dir / "languages", recursive=True),
        },
        "root_extras": {
            "bloodwb_has_game_variables_txt": (bloodwb_dir / "game_variables.txt").is_file(),
            "rtw_has_game_variables_txt": (rtw_dir / "game_variables.txt").is_file(),
            "main_bmp_identical": (
                md5_file(bloodwb_dir / "main.bmp") == md5_file(rtw_dir / "main.bmp")
                if (bloodwb_dir / "main.bmp").is_file() and (rtw_dir / "main.bmp").is_file()
                else False
            ),
        },
    }
    for name, data in inventory["buckets"].items():
        print(
            f"  [{name:10s}] BloodWB={data['bloodwb_count']:4d} | RTW={data['rtw_count']:4d} | "
            f"+BloodOnly={data['only_in_bloodwb_count']:3d} | +RTWOnly={data['only_in_rtw_count']:3d} | "
            f"SameMD5={data['identical_count']:4d} | DiffMD5={data['different_count']:3d}"
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(inventory, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved full resource diff inventory to: {out_path}")
    return inventory


def check_phase1(py3_out: Path, rtw_build: Path) -> tuple[bool, dict]:
    print("\n" + "=" * 72)
    print("PHASE 1: rtw_port/ BUILD PARITY & HYGIENE VERIFICATION")
    print("=" * 72)
    ok = True
    report: dict = {"files_checked": 0, "mismatches": [], "errors": []}

    py3_txts = sorted(p.name for p in py3_out.iterdir() if p.is_file() and p.suffix == ".txt")
    report["files_checked"] = len(py3_txts)
    for fname in py3_txts:
        src = py3_out / fname
        dst = rtw_build / fname
        if not dst.is_file():
            report["errors"].append(f"Missing in build dir: {fname}")
            ok = False
            continue
        if sha256_file(src) != sha256_file(dst):
            report["mismatches"].append(
                {"file": fname, "py3_out_size": src.stat().st_size, "build_size": dst.stat().st_size}
            )

    # variables.txt hygiene: no '$' prefix, no duplicate lines
    var_lines = [l.strip() for l in (py3_out / "variables.txt").read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    dollar_vars = [v for v in var_lines if v.startswith("$")]
    dup_vars = [k for k, c in Counter(var_lines).items() if c > 1]
    if dollar_vars:
        report["errors"].append(f"variables.txt contains '$' prefixed entries: {dollar_vars[:10]}")
        ok = False
    if dup_vars:
        report["errors"].append(f"variables.txt contains duplicates: {dup_vars[:10]}")
        ok = False

    # scripts.txt hygiene: no trailing '#' comment lines
    script_lines = (py3_out / "scripts.txt").read_text(encoding="utf-8-sig").splitlines()
    comment_lines = [i + 1 for i, l in enumerate(script_lines) if l.lstrip().startswith("#")]
    if comment_lines:
        report["errors"].append(f"scripts.txt contains comment lines at: {comment_lines}")
        ok = False

    # Warband 1.174 Opcode Check A on py3_out/scripts.txt
    try:
        from tools.verify_checks import check_A
        status_a, res_a = check_A(
            candidate_path=str(py3_out / "scripts.txt"),
            output_dir=str(PROJECT_ROOT / "verification_results"),
        )
        report["opcode_check_A"] = status_a
        if status_a != "PASS":
            report["errors"].append(f"Opcode Check A failed: {res_a.get('unknown_opcodes')}")
            ok = False
    except Exception as exc:
        report["errors"].append(f"Failed to run Opcode Check A: {exc}")
        ok = False

    print(f"[Parity]     py3_out txt files={len(py3_txts)}, SHA-256 diffs vs build={len(report['mismatches'])}")
    if report["mismatches"]:
        for m in report["mismatches"]:
            print(f"  [DIFF]  {m['file']}: py3_out={m['py3_out_size']}B vs build={m['build_size']}B")
    print(f"[Hygiene]    variables={len(var_lines)}, dollar_prefix={len(dollar_vars)}, dups={len(dup_vars)}, script_comments={len(comment_lines)}")
    for err in report["errors"]:
        print(f"  [ERROR] {err}")
    print(f"Phase 1 status: {'PASS' if ok else 'FAIL'}")
    return ok, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rtw-build", type=Path, default=DEFAULT_RTW_BUILD)
    parser.add_argument("--py3-out", type=Path, default=DEFAULT_PY3_OUT)
    parser.add_argument("--bloodwb", type=Path, default=DEFAULT_BLOODWB)
    parser.add_argument("--inventory-out", type=Path, default=DEFAULT_INVENTORY_OUT)
    parser.add_argument("--fix-audio", action="store_true", help="Copy missing Wolves/Wind/Frogs/Birds/Crickets.ogg across Music/ and Sounds/")
    parser.add_argument("--clean-junk", action="store_true", help="Move Thumbs.db and M1A1.mtl out of Textures/ to build/_quarantine_phase0/")
    parser.add_argument("--skip-inventory", action="store_true")
    args = parser.parse_args()

    p0_ok, _ = check_phase0(args.rtw_build, fix_audio=args.fix_audio, clean_junk=args.clean_junk)
    if not args.skip_inventory:
        generate_resource_inventory(args.bloodwb, args.rtw_build, args.inventory_out)
    p1_ok, _ = check_phase1(args.py3_out, args.rtw_build)

    print("\n" + "=" * 72)
    overall = p0_ok and p1_ok
    print(f"OVERALL PHASE 0 + PHASE 1 GATE: {'PASS' if overall else 'ACTION NEEDED'}")
    print("=" * 72)
    return 0 if overall else 1


if __name__ == "__main__":
    sys.exit(main())
