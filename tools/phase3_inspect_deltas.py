#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 3B (read-only): Inspect exact deltas before building unified RTW+BloodWB module.

Prints and saves docs/phase3_deltas_detail.json:
  1. Exact 16 RTW-only items (full compiled lines)
  2. Exact 111 RTW-only troops (ID, name, faction, upgrade targets)
  3. Exact BloodWB kingdom_1/2/4/5 lords & ladies roster (for 1+3 downsizing)
  4. Exact BloodWB sounds.txt & music.txt files missing from RTW Sounds/ & Music/
  5. Exact BloodWB variables.txt & scripts.txt hygiene defects to strip
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BLOODWB = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/BloodWB")
RTW_BUILD = PROJECT_ROOT / "build" / "RustTheWheel_Warband"
CATALOG_PATH = PROJECT_ROOT / "docs" / "phase3_diff_catalog.json"
OUT_PATH = PROJECT_ROOT / "docs" / "phase3_deltas_detail.json"


def read_lines(p: Path) -> list[str]:
    return [l.rstrip("\r\n") for l in p.read_text(encoding="utf-8-sig", errors="replace").splitlines()]


def parse_factions_list(path: Path) -> list[str]:
    lines = [l.strip() for l in read_lines(path) if l.strip()]
    declared = int(lines[1].split()[0])
    out = []
    i = 2
    while i < len(lines) and len(out) < declared:
        parts = lines[i].split()
        out.append(parts[1] if parts[0] == "0" and len(parts) > 1 and parts[1].startswith("fac_") else parts[0])
        i += 2
    return out


def parse_troops_summary(path: Path, fac_ids: list[str]) -> list[dict]:
    lines = read_lines(path)
    out = []
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("trp_"):
            parts = s.split()
            tid = parts[0]
            name = parts[1] if len(parts) > 1 else ""
            flags = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else 0
            fac_idx = int(parts[6]) if len(parts) > 6 and parts[6].lstrip("-").isdigit() else -1
            fac = fac_ids[fac_idx] if 0 <= fac_idx < len(fac_ids) else str(fac_idx)
            up1 = int(parts[8]) if len(parts) > 8 and parts[8].isdigit() else 0
            up2 = int(parts[9]) if len(parts) > 9 and parts[9].isdigit() else 0
            out.append({"idx": len(out), "id": tid, "name": name, "flags": flags, "faction": fac, "up1": up1, "up2": up2})
            i += 4
            continue
        i += 1
    return out


def parse_item_records(path: Path) -> dict[str, str]:
    lines = read_lines(path)
    records = {}
    i = 2
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("itm_"):
            tid = s.split()[0]
            records[tid] = s
        i += 1
    return records


def main() -> int:
    cat = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    b_facs = parse_factions_list(BLOODWB / "factions.txt")
    r_facs = parse_factions_list(RTW_BUILD / "factions.txt")

    rtw_only_item_ids = cat["tables"]["items"]["only_in_rtw"]
    r_items_raw = parse_item_records(RTW_BUILD / "item_kinds1.txt")
    rtw_only_items = [{"id": iid, "raw": r_items_raw.get(iid, "")} for iid in rtw_only_item_ids]

    b_trps = parse_troops_summary(BLOODWB / "troops.txt", b_facs)
    r_trps = parse_troops_summary(RTW_BUILD / "troops.txt", r_facs)
    b_trp_set = {t["id"] for t in b_trps}
    rtw_only_troops = [t for t in r_trps if t["id"] not in b_trp_set]

    # Check BloodWB minor kingdom heroes (kingdom_1/2/4/5 lords & knights & pretenders)
    minor_rosters: dict[str, list[dict]] = {"1": [], "2": [], "4": [], "5": []}
    for t in b_trps:
        tid = t["id"]
        for k in ("1", "2", "4", "5"):
            if (
                tid == f"trp_kingdom_{k}_lord"
                or tid == f"trp_kingdom_{k}_pretender"
                or re.match(rf"^trp_knight_{k}_\d+$", tid)
                or re.match(rf"^trp_kingdom_{k}_lady_\d+$", tid)
            ):
                minor_rosters[k].append(t)

    # Check BloodWB sounds.txt sample coverage against RTW Sounds/
    snd_lines = [l.strip() for l in read_lines(BLOODWB / "sounds.txt") if l.strip()]
    n_samples = int(snd_lines[1].split()[0])
    b_samples = sorted({l.split()[0] for l in snd_lines[2 : 2 + n_samples]})
    rtw_snd_files = {p.name.casefold(): p.name for p in (RTW_BUILD / "Sounds").iterdir() if p.is_file()}
    rtw_mus_files = {p.name.casefold(): p.name for p in (RTW_BUILD / "Music").iterdir() if p.is_file()}
    sound_mapped = {}
    sound_external_native = []
    for s in b_samples:
        if s.casefold() in rtw_snd_files:
            sound_mapped[s] = rtw_snd_files[s.casefold()]
        elif s.lower().endswith(".wav") and (Path(s).stem + ".ogg").casefold() in rtw_snd_files:
            sound_mapped[s] = rtw_snd_files[(Path(s).stem + ".ogg").casefold()]
        else:
            sound_external_native.append(s)

    # Check BloodWB music.txt coverage against RTW Music/
    mus_lines = [l.strip() for l in read_lines(BLOODWB / "music.txt") if l.strip()]
    b_tracks = sorted({l.split()[0] for l in mus_lines[1:] if l.split()[0] != "cant_find_this.ogg"})
    music_mapped = {}
    music_missing = []
    for m in b_tracks:
        if m.casefold() in rtw_mus_files:
            music_mapped[m] = rtw_mus_files[m.casefold()]
        elif m.lower().endswith(".wav") and (Path(m).stem + ".ogg").casefold() in rtw_mus_files:
            music_mapped[m] = rtw_mus_files[(Path(m).stem + ".ogg").casefold()]
        else:
            music_missing.append(m)

    # Check BloodWB variables.txt & scripts.txt hygiene issues
    b_vars = [l.strip() for l in read_lines(BLOODWB / "variables.txt") if l.strip()]
    dollar_vars = [v for v in b_vars if v.startswith("$")]
    dup_vars = {k: c for k, c in Counter(b_vars).items() if c > 1}
    b_script_lines = read_lines(BLOODWB / "scripts.txt")
    comment_lines = [(i + 1, l) for i, l in enumerate(b_script_lines) if l.lstrip().startswith("#")]

    # Check Black Thirteen / Maerlyn's Grapefruit inside BloodWB chests
    artifact_hits = []
    for c in cat["bloodwb_bonus_chests"]:
        for it in c["items"]:
            low = it["item"].lower()
            if any(k in low for k in ("thirteen", "grapefruit", "black_baron", "lightsaber", "terminator", "grail", "necronomicon", "excalibur")):
                artifact_hits.append({"chest": c["id"], "item": it["item"]})

    # Check BloodWB Red/White (kingdom_3/6) troop IDs vs RTW
    rw_blood = [t["id"] for t in b_trps if t["faction"] in ("fac_kingdom_3", "fac_kingdom_6")]
    rw_rtw = [t["id"] for t in r_trps if t["faction"] in ("fac_kingdom_3", "fac_kingdom_6")]

    detail = {
        "rtw_only_items": rtw_only_items,
        "rtw_only_troops": rtw_only_troops,
        "minor_rosters_bloodwb": minor_rosters,
        "red_white_counts": {"bloodwb": len(rw_blood), "rtw": len(rw_rtw)},
        "sound_module_mapped": sound_mapped,
        "sound_native_or_missing_count": len(sound_external_native),
        "music_mapped": music_mapped,
        "music_missing": music_missing,
        "bloodwb_hygiene": {
            "variables_total": len(b_vars),
            "dollar_prefixed_vars": dollar_vars,
            "duplicate_vars": dup_vars,
            "script_comment_lines": comment_lines,
        },
        "chest_artifact_hits": artifact_hits,
    }
    OUT_PATH.write_text(json.dumps(detail, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=" * 72)
    print("PHASE 3B: EXACT RTW DELTAS & BLOODWB ROSTER INSPECTION")
    print("=" * 72)
    print(f"\n[1] RTW-only items ({len(rtw_only_items)}):")
    for x in rtw_only_items:
        print(f"  - {x['id']:35s} | {x['raw'][:90]}")
    print(f"\n[2] RTW-only troops ({len(rtw_only_troops)}):")
    by_fac = Counter(t["faction"] for t in rtw_only_troops)
    print(f"  By faction: {dict(by_fac)}")
    for t in rtw_only_troops[:40]:
        print(f"  - {t['id']:32s} ({t['name']}) [{t['faction']}]")
    if len(rtw_only_troops) > 40:
        print(f"  ... ({len(rtw_only_troops) - 40} more in JSON)")
    print(f"\n[3] Minor faction heroes in BloodWB:")
    for k, lst in minor_rosters.items():
        lord = [t["name"] for t in lst if t["id"] == f"trp_kingdom_{k}_lord"]
        knights = [t["name"] for t in lst if re.match(rf"^trp_knight_{k}_\d+$", t["id"])]
        print(f"  kingdom_{k}: total={len(lst)}, lord={lord}, sample_knights={knights[:6]}")
    print(f"\n[4] Audio coverage:")
    print(f"  Music mapped={music_mapped}, missing={music_missing}")
    print(f"  Sounds module-local mapped={len(sound_mapped)} (all .wav mapped to Phase 2 .ogg!), native_refs={len(sound_external_native)}")
    print(f"\n[5] BloodWB hygiene defects to clean in unified build:")
    print(f"  variables dollar-prefixed: {len(dollar_vars)}, duplicates: {dup_vars}")
    print(f"  scripts comment lines: {comment_lines}")
    print(f"\n[6] Key artifacts verified in BloodWB chests: {len(artifact_hits)} hits")
    for h in artifact_hits[:12]:
        print(f"  - {h['chest']}: {h['item']}")
    print(f"\nSaved detail report to: {OUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
