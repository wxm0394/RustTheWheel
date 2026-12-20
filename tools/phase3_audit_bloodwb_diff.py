#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 3A: Read-only full-table symbolic diff catalog (BloodWB vs RustTheWheel).

Both modules are Warband-format compiled TXT trees. This script parses the
symbolic IDs from every core table (without modifying any game file) and
produces docs/phase3_diff_catalog.json containing:
  - Exact IDs in BloodWB only / RTW only / shared for:
      factions, sounds, particle_systems, scene_props, map_icons, scenes,
      meshes, items, troops, party_templates, parties, scripts,
      mission_templates, presentations, game_menus, quests, strings
  - Full extracted inventories for EVERY bonus/hidden chest troop in BloodWB vs RTW
    (resolved to symbolic itm_* names!)
  - Full troop classification for BloodWB-only troops (4 minor factions,
    lords/ladies, companions, undead, Barter Faire merchants, booksellers,
    jedis/terminators, multiplayer)
  - Exact audio filename mismatches (BloodWB .wav -> Phase 2 .ogg mapping)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BLOODWB = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/BloodWB")
RTW_BUILD = PROJECT_ROOT / "build" / "RustTheWheel_Warband"
OUT_PATH = PROJECT_ROOT / "docs" / "phase3_diff_catalog.json"


def read_nonempty_lines(path: Path) -> list[str]:
    return [l.strip() for l in path.read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.strip()]


def parse_prefixed_ids(path: Path, prefix: str) -> tuple[int | None, list[str]]:
    lines = read_nonempty_lines(path)
    declared = None
    if len(lines) >= 2:
        try:
            declared = int(lines[1].split()[0])
        except (ValueError, IndexError):
            pass
    ids = []
    for line in lines[2:]:
        tok = line.split()[0]
        if tok.startswith(prefix):
            ids.append(tok)
    return declared, ids


def parse_factions(path: Path) -> list[dict]:
    lines = read_nonempty_lines(path)
    declared = int(lines[1].split()[0])
    out = []
    i = 2
    while i < len(lines) and len(out) < declared:
        parts = lines[i].split()
        if parts[0] == "0" and len(parts) > 1 and parts[1].startswith("fac_"):
            fid, name, flags, color = parts[1], parts[2], int(parts[3]), int(parts[4])
        else:
            fid, name, flags, color = parts[0], parts[1], int(parts[2]), int(parts[3])
        out.append({"idx": len(out), "id": fid, "name": name, "flags": flags, "color": color})
        i += 2  # skip relation matrix line
    return out


def parse_items(path: Path) -> list[dict]:
    lines = read_nonempty_lines(path)
    declared = int(lines[1].split()[0])
    out = []
    idx = 0
    for line in lines[2:]:
        toks = line.split()
        if toks and toks[0].startswith("itm_"):
            # itm_id name plural num_meshes mesh0 ... props caps price ...
            out.append({"idx": idx, "id": toks[0], "name": toks[1] if len(toks) > 1 else ""})
            idx += 1
            if idx >= declared:
                break
    return out


def parse_troops_with_items(path: Path, item_ids: list[str], faction_ids: list[str]) -> list[dict]:
    raw_lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    out = []
    i = 0
    n = len(raw_lines)
    while i < n:
        s = raw_lines[i].strip()
        if s.startswith("trp_"):
            parts = s.split()
            tid = parts[0]
            name = parts[1] if len(parts) > 1 else ""
            fac_idx = int(parts[6]) if len(parts) > 6 and parts[6].lstrip("-").isdigit() else -1
            fac_id = faction_ids[fac_idx] if 0 <= fac_idx < len(faction_ids) else str(fac_idx)
            # Next non-empty line is inventory (64 pairs of item_id modifier)
            inv_items = []
            if i + 1 < n:
                inv_toks = raw_lines[i + 1].strip().split()
                for j in range(0, len(inv_toks) - 1, 2):
                    try:
                        iid = int(inv_toks[j])
                        mod = int(inv_toks[j + 1])
                    except ValueError:
                        break
                    if iid >= 0:
                        iname = item_ids[iid] if iid < len(item_ids) else f"<oob:{iid}>"
                        inv_items.append({"item": iname, "imod": mod})
            out.append({"idx": len(out), "id": tid, "name": name, "faction": fac_id, "items": inv_items})
            i += 4
            continue
        i += 1
    return out


def parse_sounds(path: Path) -> tuple[list[str], list[str]]:
    lines = read_nonempty_lines(path)
    n_samples = int(lines[1].split()[0])
    samples = [l.split()[0] for l in lines[2 : 2 + n_samples]]
    defs = [l.split()[0] for l in lines[3 + n_samples :] if l.split()[0].startswith("snd_")]
    return samples, defs


def parse_scripts(path: Path) -> list[str]:
    lines = read_nonempty_lines(path)
    names = []
    for l in lines[2:]:
        if l.startswith("#"):
            continue
        toks = l.split()
        if len(toks) == 2 and toks[1] == "-1":
            names.append(toks[0])
    return names


def parse_simple_list_ids(path: Path, first_tok_prefix: str = "", skip_header_lines: int = 2) -> list[str]:
    lines = read_nonempty_lines(path)
    out = []
    for l in lines[skip_header_lines:]:
        toks = l.split()
        if not toks:
            continue
        tok = toks[0]
        if first_tok_prefix:
            if tok.startswith(first_tok_prefix):
                out.append(tok)
        else:
            out.append(tok)
    return out


def parse_map_icons(path: Path) -> list[str]:
    lines = read_nonempty_lines(path)
    declared = int(lines[1].split()[0])
    out = []
    i = 2
    while i < len(lines) and len(out) < declared:
        toks = lines[i].split()
        out.append(toks[0])
        # Last token is trigger count
        n_trig = int(toks[-1]) if toks[-1].isdigit() else 0
        i += 1 + n_trig
    return out


def parse_particle_systems(path: Path) -> list[str]:
    return parse_simple_list_ids(path, "psys_", 2)


def parse_menus(path: Path) -> list[str]:
    return parse_simple_list_ids(path, "menu_", 2)


def parse_mission_templates(path: Path) -> list[str]:
    return parse_simple_list_ids(path, "mst_", 2)


def parse_presentations(path: Path) -> list[str]:
    return parse_simple_list_ids(path, "prsnt_", 2)


def parse_party_templates(path: Path) -> list[str]:
    return parse_simple_list_ids(path, "pt_", 2)


def parse_parties(path: Path) -> list[str]:
    lines = read_nonempty_lines(path)
    out = []
    for l in lines[2:]:
        toks = l.split()
        if len(toks) > 3 and toks[3].startswith("p_"):
            out.append(toks[3])
    return out


def parse_meshes(path: Path) -> list[str]:
    lines = read_nonempty_lines(path)
    out = []
    for l in lines[1:]:
        toks = l.split()
        if toks and toks[0].startswith("mesh_"):
            out.append(toks[0])
        elif len(toks) >= 2 and toks[1].isdigit():
            out.append(toks[0])
    return out


def list_diff(b_ids: list[str], r_ids: list[str]) -> dict:
    bs = set(b_ids)
    rs = set(r_ids)
    return {
        "bloodwb_count": len(b_ids),
        "rtw_count": len(r_ids),
        "shared_count": len(bs & rs),
        "only_in_bloodwb_count": len(bs - rs),
        "only_in_rtw_count": len(rs - bs),
        "only_in_bloodwb": [x for x in b_ids if x not in rs],
        "only_in_rtw": [x for x in r_ids if x not in bs],
    }


def main() -> int:
    b_facs = parse_factions(BLOODWB / "factions.txt")
    r_facs = parse_factions(RTW_BUILD / "factions.txt")
    b_fac_ids = [f["id"] for f in b_facs]
    r_fac_ids = [f["id"] for f in r_facs]

    b_items = parse_items(BLOODWB / "item_kinds1.txt")
    r_items = parse_items(RTW_BUILD / "item_kinds1.txt")
    b_item_ids = [x["id"] for x in b_items]
    r_item_ids = [x["id"] for x in r_items]

    b_troops = parse_troops_with_items(BLOODWB / "troops.txt", b_item_ids, b_fac_ids)
    r_troops = parse_troops_with_items(RTW_BUILD / "troops.txt", r_item_ids, r_fac_ids)
    b_trp_ids = [t["id"] for t in b_troops]
    r_trp_ids = [t["id"] for t in r_troops]

    # Chest inventory audit (both BloodWB and RTW)
    b_chests = [t for t in b_troops if "chest" in t["id"].lower()]
    r_chests = [t for t in r_troops if "chest" in t["id"].lower()]

    # Categorize BloodWB-only troops
    r_trp_set = set(r_trp_ids)
    b_only_trps = [t for t in b_troops if t["id"] not in r_trp_set]
    trp_cats: dict[str, list[dict]] = {
        "multiplayer": [],
        "minor_kingdom_1_werewolves": [],
        "minor_kingdom_2_vampires": [],
        "minor_kingdom_4_silver_dragon": [],
        "minor_kingdom_5_brotherhood": [],
        "npcs_companions": [],
        "merchants_booksellers_barter": [],
        "undead_and_easter": [],
        "other": [],
    }
    for t in b_only_trps:
        tid = t["id"].lower()
        fac = t["faction"]
        entry = {"id": t["id"], "name": t["name"], "faction": fac, "item_count": len(t["items"])}
        if "multiplayer" in tid or fac.startswith("fac_mp_"):
            trp_cats["multiplayer"].append(entry)
        elif fac == "fac_kingdom_1" or tid.startswith("kingdom_1") or tid.startswith("trp_kingdom_1") or tid.startswith("trp_knight_1") or "werewolf" in tid:
            trp_cats["minor_kingdom_1_werewolves"].append(entry)
        elif fac == "fac_kingdom_2" or tid.startswith("trp_kingdom_2") or tid.startswith("trp_knight_2") or "vampire" in tid:
            trp_cats["minor_kingdom_2_vampires"].append(entry)
        elif fac == "fac_kingdom_4" or tid.startswith("trp_kingdom_4") or tid.startswith("trp_knight_4") or "dragon" in tid or "ninja" in tid:
            trp_cats["minor_kingdom_4_silver_dragon"].append(entry)
        elif fac == "fac_kingdom_5" or tid.startswith("trp_kingdom_5") or tid.startswith("trp_knight_5") or "abel" in tid or "brotherhood" in tid:
            trp_cats["minor_kingdom_5_brotherhood"].append(entry)
        elif tid.startswith("trp_npc"):
            trp_cats["npcs_companions"].append(entry)
        elif any(k in tid for k in ("bookseller", "zendar", "barter", "merchant", "chest", "vendor", "dealer", "salesman")):
            trp_cats["merchants_booksellers_barter"].append(entry)
        elif any(k in tid for k in ("zombie", "revenant", "nightmare", "jedi", "terminator", "undead")):
            trp_cats["undead_and_easter"].append(entry)
        else:
            trp_cats["other"].append(entry)

    b_snd_samples, b_snd_defs = parse_sounds(BLOODWB / "sounds.txt")
    r_snd_samples, r_snd_defs = parse_sounds(RTW_BUILD / "sounds.txt")

    # Check which BloodWB sound sample files exist as .ogg in RTW Sounds/ (after Phase 2 slimming)
    rtw_snd_dir = RTW_BUILD / "Sounds"
    rtw_snd_files_lower = {p.name.casefold(): p.name for p in rtw_snd_dir.iterdir() if p.is_file()}
    wav_to_ogg_map = {}
    for s in sorted(set(b_snd_samples)):
        if s.lower().endswith(".wav"):
            ogg = Path(s).stem + ".ogg"
            if ogg.casefold() in rtw_snd_files_lower:
                wav_to_ogg_map[s] = rtw_snd_files_lower[ogg.casefold()]

    _, b_spr_ids = parse_prefixed_ids(BLOODWB / "scene_props.txt", "spr_")
    _, r_spr_ids = parse_prefixed_ids(RTW_BUILD / "scene_props.txt", "spr_")
    _, b_scn_ids = parse_prefixed_ids(BLOODWB / "scenes.txt", "scn_")
    _, r_scn_ids = parse_prefixed_ids(RTW_BUILD / "scenes.txt", "scn_")
    _, b_qst_ids = parse_prefixed_ids(BLOODWB / "quests.txt", "qst_")
    _, r_qst_ids = parse_prefixed_ids(RTW_BUILD / "quests.txt", "qst_")
    _, b_str_ids = parse_prefixed_ids(BLOODWB / "strings.txt", "str_")
    _, r_str_ids = parse_prefixed_ids(RTW_BUILD / "strings.txt", "str_")

    catalog = {
        "tables": {
            "factions": list_diff(b_fac_ids, r_fac_ids),
            "sounds_defs": list_diff(b_snd_defs, r_snd_defs),
            "sounds_samples": list_diff(b_snd_samples, r_snd_samples),
            "particle_systems": list_diff(
                parse_particle_systems(BLOODWB / "particle_systems.txt"),
                parse_particle_systems(RTW_BUILD / "particle_systems.txt"),
            ),
            "scene_props": list_diff(b_spr_ids, r_spr_ids),
            "map_icons": list_diff(
                parse_map_icons(BLOODWB / "map_icons.txt"),
                parse_map_icons(RTW_BUILD / "map_icons.txt"),
            ),
            "scenes": list_diff(b_scn_ids, r_scn_ids),
            "meshes": list_diff(
                parse_meshes(BLOODWB / "meshes.txt"),
                parse_meshes(RTW_BUILD / "meshes.txt"),
            ),
            "items": list_diff(b_item_ids, r_item_ids),
            "troops": list_diff(b_trp_ids, r_trp_ids),
            "party_templates": list_diff(
                parse_party_templates(BLOODWB / "party_templates.txt"),
                parse_party_templates(RTW_BUILD / "party_templates.txt"),
            ),
            "parties": list_diff(
                parse_parties(BLOODWB / "parties.txt"),
                parse_parties(RTW_BUILD / "parties.txt"),
            ),
            "scripts": list_diff(
                parse_scripts(BLOODWB / "scripts.txt"),
                parse_scripts(RTW_BUILD / "scripts.txt"),
            ),
            "mission_templates": list_diff(
                parse_mission_templates(BLOODWB / "mission_templates.txt"),
                parse_mission_templates(RTW_BUILD / "mission_templates.txt"),
            ),
            "presentations": list_diff(
                parse_presentations(BLOODWB / "presentations.txt"),
                parse_presentations(RTW_BUILD / "presentations.txt"),
            ),
            "game_menus": list_diff(
                parse_menus(BLOODWB / "menus.txt"),
                parse_menus(RTW_BUILD / "menus.txt"),
            ),
            "quests": list_diff(b_qst_ids, r_qst_ids),
            "strings": list_diff(b_str_ids, r_str_ids),
        },
        "audio_wav_to_ogg_map": wav_to_ogg_map,
        "bloodwb_bonus_chests": b_chests,
        "rtw_bonus_chests": r_chests,
        "bloodwb_only_troops_categorized": trp_cats,
        "bloodwb_factions_full": b_facs,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=" * 72)
    print("PHASE 3A: SYMBOLIC FULL-TABLE DIFF CATALOG (BloodWB vs RTW)")
    print("=" * 72)
    for name, d in catalog["tables"].items():
        print(
            f"  [{name:18s}] BloodWB={d['bloodwb_count']:4d} | RTW={d['rtw_count']:4d} | "
            f"Shared={d['shared_count']:4d} | +BloodOnly={d['only_in_bloodwb_count']:4d} | +RTWOnly={d['only_in_rtw_count']:4d}"
        )
    print(f"\nAudio .wav -> .ogg mappings ready in RTW Sounds/: {len(wav_to_ogg_map)}")
    print(f"Bonus/hidden chests: BloodWB={len(b_chests)}, RTW={len(r_chests)}")
    for c in b_chests:
        print(f"  - {c['id']} ({c['name']}): {len(c['items'])} items")
    print("\nBloodWB-only troop categories:") 
    for cat, items in trp_cats.items():
        print(f"  - {cat}: {len(items)}")
    print(f"\nSaved catalog to: {OUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
