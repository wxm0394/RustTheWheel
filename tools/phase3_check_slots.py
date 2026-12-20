#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Quick read-only probe on BloodWB bytecode before running Phase 3 unified builder.
Checks:
  1. Exact max TAG_VARIABLE index referenced across ALL compiled BloodWB *.txt files
  2. Exact script indices of give_center_to_faction, give_center_to_lord,
     cf_reinforce_party, create_kingdom_hero_party, randomly_start_war_peace,
     diplomacy_start_war_between_kingdoms, diplomacy_start_peace_between_kingdoms
  3. Exact troop/faction/party/item boundary indices in BloodWB
  4. Any references to itm_items_end (so appending 16 RTW items is 100% safe)
  5. First 35 lines of BloodWB/sounds.txt and BloodWB/music.txt check
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BLOODWB = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/BloodWB")

TAG_SHIFT = 56
TAG_VARIABLE = 2
TAG_ITEM = 4

BYTECODE_FILES = [
    "scripts.txt",
    "menus.txt",
    "mission_templates.txt",
    "presentations.txt",
    "conversation.txt",
    "simple_triggers.txt",
    "triggers.txt",
    "tableau_materials.txt",
    "scene_props.txt",
    "item_kinds1.txt",
    "map_icons.txt",
]

TARGET_SCRIPTS = {
    "game_start",
    "give_center_to_faction",
    "give_center_to_faction_aux",
    "give_center_to_lord",
    "change_troop_faction",
    "cf_reinforce_party",
    "create_kingdom_hero_party",
    "randomly_start_war_peace",
    "diplomacy_start_war_between_kingdoms",
    "diplomacy_start_peace_between_kingdoms",
    "assign_lords_to_empty_centers",
}


def main() -> int:
    # 1. Script indices
    lines = [l.strip() for l in (BLOODWB / "scripts.txt").read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.strip()]
    script_idx = {}
    idx = 0
    for l in lines[2:]:
        if l.startswith("#"):
            continue
        toks = l.split()
        if len(toks) == 2 and toks[1] == "-1":
            if toks[0] in TARGET_SCRIPTS:
                script_idx[toks[0]] = idx
            idx += 1
    print(f"Total BloodWB scripts: {idx}")
    print("Target script indices:") 
    for k in sorted(TARGET_SCRIPTS):
        print(f"  {k:40s} = {script_idx.get(k)}")

    # 2. Item count & itm_items_end index
    itm_lines = [l.strip() for l in (BLOODWB / "item_kinds1.txt").read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.strip()]
    itm_ids = [l.split()[0] for l in itm_lines[2:] if l.split()[0].startswith("itm_")]
    items_end_idx = itm_ids.index("itm_items_end") if "itm_items_end" in itm_ids else -1
    items_end_tag = (TAG_ITEM << TAG_SHIFT) | items_end_idx if items_end_idx >= 0 else -1
    print(f"\nBloodWB items: total={len(itm_ids)}, itm_items_end idx={items_end_idx}, tag={items_end_tag}")

    # 3. Scan max TAG_VARIABLE index and itm_items_end tag references
    max_var_idx = -1
    max_var_file = ""
    items_end_refs = {}
    var_tag_min = TAG_VARIABLE << TAG_SHIFT
    var_tag_max = (TAG_VARIABLE + 1) << TAG_SHIFT
    for fname in BYTECODE_FILES:
        p = BLOODWB / fname
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        hit_end = 0
        for m in re.finditer(r"\b(\d{16,20})\b", text):
            val = int(m.group(1))
            if var_tag_min <= val < var_tag_max:
                vi = val - var_tag_min
                if vi > max_var_idx:
                    max_var_idx = vi
                    max_var_file = fname
            elif val == items_end_tag:
                hit_end += 1
        if hit_end:
            items_end_refs[fname] = hit_end

    b_vars = [l.strip() for l in (BLOODWB / "variables.txt").read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    clean_count = sum(1 for v in b_vars if not v.startswith("$"))
    print(f"variables.txt: total_lines={len(b_vars)}, clean_no_dollar={clean_count}, first_dollar_idx={next((i for i, v in enumerate(b_vars) if v.startswith('$')), -1)}")
    print(f"MAX TAG_VARIABLE index actually referenced in bytecode: {max_var_idx} (in {max_var_file})")
    print(f"References to itm_items_end tag: {items_end_refs}")

    # 4. Exact faction & key party/troop indices
    fac_lines = [l.strip() for l in (BLOODWB / "factions.txt").read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    facs = []
    i = 2
    while i < len(fac_lines) and len(facs) < int(fac_lines[1]):
        parts = fac_lines[i].split()
        facs.append(parts[1] if parts[0] == "0" and parts[1].startswith("fac_") else parts[0])
        i += 2
    print("\nKingdom factions:")
    for fid in ("fac_kingdom_1", "fac_kingdom_2", "fac_kingdom_3", "fac_kingdom_4", "fac_kingdom_5", "fac_kingdom_6", "fac_kingdoms_end"):
        print(f"  {fid:20s} = {facs.index(fid)}")

    p_lines = [l.strip() for l in (BLOODWB / "parties.txt").read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    parties = [l.split()[3] for l in p_lines[2:] if len(l.split()) > 3 and l.split()[3].startswith("p_")]
    print("\nKey parties:")
    for pid in ("p_zendar", "p_town_1", "p_town_18", "p_castle_1", "p_castle_4", "p_castle_12", "p_castle_14", "p_castle_30", "p_castle_40", "p_village_1", "p_village_26", "p_village_44", "p_village_61", "p_village_67", "p_village_90"):
        print(f"  {pid:16s} = {parties.index(pid)}")

    # Check exact troop indices for minor lords and knights 1..20
    trp_lines = (BLOODWB / "troops.txt").read_text(encoding="utf-8-sig", errors="replace").splitlines()
    trps = [l.strip().split()[0] for l in trp_lines if l.strip().startswith("trp_")]
    print("\nMinor lord/knight ranges:")
    for k in (1, 2, 4, 5):
        li = trps.index(f"trp_kingdom_{k}_lord")
        k1 = trps.index(f"trp_knight_{k}_1")
        k4 = trps.index(f"trp_knight_{k}_4")
        k20 = trps.index(f"trp_knight_{k}_20")
        print(f"  kingdom_{k}: lord={li}, knight_{k}_1={k1}, knight_{k}_4..20={k4}..{k20}")

    # Check variable_uses.txt length
    vu_path = BLOODWB / "variable_uses.txt"
    if vu_path.is_file():
        vu = vu_path.read_text(encoding="utf-8-sig").split()
        print(f"\nvariable_uses.txt entries: {len(vu)}")

    # 5. Check whether BloodWB scripts.txt game_start already sets p_castle_12 etc.
    gs_idx = script_idx.get("game_start", 0)
    gs_body = lines[4].split()
    gs_op_cnt = int(gs_body[0])
    print(f"\ngame_start declared op count: {gs_op_cnt}, tokens: {len(gs_body)}")

    # 6. Check BloodWB/scripts.txt verify opcode check A on clean BloodWB
    return 0


if __name__ == "__main__":
    sys.exit(main())
