#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 3 Unified Module Builder: Builds build/RTW_Unified/ safely without
modifying BloodWB/ or build/RustTheWheel_Warband/.

Architecture (verified by Phase 3A & 3B audits):
  - Uses BloodWB's clean Warband 1.174 table layout as the structural host
    (16/18 tables are strict supersets of RTW with +RTWOnly = 0).
  - Uses Phase 2 verified assets from build/RustTheWheel_Warband/:
      * Resource/ (24 BRFs, 0 cross-BRF duplicates)
      * SceneObj/ (421 SCOs, exact chest & Barter Faire coordinates untouched)
      * Textures/ (RTW dark UI + Bic/M1A1 + 30 BloodWB-only DDS + banners_g.dds)
      * Music/ & Sounds/ (all OGG slimmed, 100% mapped)
      * main.bmp (RTW dark cover art) & module.ini (24/24 BRFs, scan_module_sounds=1)
  - Cleans BloodWB hygiene defects WITHOUT shifting referenced variable indices:
      * variables.txt truncated cleanly to 0..769 (max bytecode TAG_VARIABLE = 769),
        stripping 648 duplicate/VC junk lines & trimming variable_uses.txt to 770.
      * scripts.txt trailing '# --- VC Formation AI ...' comment stripped.
  - Remaps music.txt (7 tracks) & sounds.txt (45 custom sounds) .wav -> .ogg
    (and natively resolves skins.txt snd_man_stun & snd_woman_yell!).
  - Injects all 16 RTW-only items (incl. itm_m1a1, itm_lighter, itm_swat*,
    itm_bloody*, itm_opium, etc.) right before itm_items_end and updates
    all 6 references to itm_items_end tag in scripts.txt.
  - Patches game_start bytecode (opcodes resolved dynamically from
    module_system_1174/header_operations.py) to implement the 1866-style
    2 major + 4 minor kingdom architecture:
      * All 18 towns + 36 other castles -> The Red (3) / The White (6)
      * 4 non-adjacent corner castles + nearest village -> 4 minor factions:
          - fac_kingdom_1 (Werewolves, NW):        p_castle_12 + p_village_61 -> Mortifera + 3
          - fac_kingdom_2 (Vampires, SW):          p_castle_14 + p_village_26 -> The_Black_Baron + 3
          - fac_kingdom_4 (Silver Dragon, NE):     p_castle_4  + p_village_67 -> Silver_Dragon + 3
          - fac_kingdom_5 (Brotherhood of Abel,SE):p_castle_30 + p_village_44 -> Cardinal_Aegis + 3
      * Buffs all 4 lone castle garrisons (3 extra cf_reinforce_party calls)
      * Deactivates knight_*_4..20 for each minor faction (slto_inactive + remove_party)
      * Sets Brotherhood hostile to Vampires/Werewolves (-20), neutral with Red/White (0)
      * Clears pf_disabled on p_zendar (Barter Faire)
  - Runs full post-build validation gate (Opcode Check A, counts, audio, skins, hygiene).
"""

from __future__ import annotations

import argparse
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

from tools.opcode_common import load_known_opcodes, resolve_header_operations_path
from tools.verify_checks import check_A

BLOODWB = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/BloodWB")
RTW_BUILD = PROJECT_ROOT / "build" / "RustTheWheel_Warband"
OUT_DIR = PROJECT_ROOT / "build" / "RTW_Unified"
REPORT_PATH = PROJECT_ROOT / "docs" / "phase3_build_report.json"

TAG_SHIFT = 56
TAG_TROOP = 5
TAG_FACTION = 6
TAG_PARTY = 9
TAG_SCRIPT = 13
TAG_ITEM = 4
TAG_LOCAL = 17


def tag(tag_type: int, idx: int) -> int:
    return (tag_type << TAG_SHIFT) | idx


def copy_dir_fresh(src: Path, dst: Path) -> int:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    return sum(1 for p in dst.rglob("*") if p.is_file())


def load_op_map() -> dict[str, int]:
    header_path = resolve_header_operations_path(None)
    known = load_known_opcodes(header_path)
    # known maps name -> (opcode, flags) or opcode -> name; normalize robustly
    op_map: dict[str, int] = {}
    for k, v in known.items():
        if isinstance(k, str) and isinstance(v, tuple):
            op_map[k] = int(v[0])
        elif isinstance(k, str) and isinstance(v, int):
            op_map[k] = v
        elif isinstance(k, int) and isinstance(v, tuple):
            op_map[str(v[0])] = k
    # Ensure core control-flow ops exist
    fallback = {
        "try_begin": 4,
        "else_try": 5,
        "try_end": 3,
        "try_for_range": 6,
        "store_sub": 2121,
        "store_mod": 2119,
        "assign": 2133,
        "eq": 31,
        "neq": 2147483679,
        "gt": 32,
        "ge": 30,
        "val_add": 2105,
        "val_mod": 2109,
        "call_script": 1,
        "store_faction_of_party": 2204,
        "party_get_slot": 521,
        "party_set_slot": 501,
        "troop_get_slot": 520,
        "troop_set_slot": 500,
        "party_is_active": 132,
        "remove_party": 1232,
        "party_set_flags": 1603,
        "set_relation": 1280,
    }
    for name, code in fallback.items():
        op_map.setdefault(name, code)
    return op_map


def enc_stmt(op: int, *params: int) -> list[str]:
    out = [str(op), str(len(params))]
    for p in params:
        out.append(str(p))
    return out


def build_game_start_post_patch(op: dict[str, int], first_free_local: int) -> tuple[int, list[str]]:
    """
    Compile surgical post-init Warband 1.174 bytecode appended to game_start:
      1. Ensure p_zendar (Barter Faire, 18) has pf_disabled (0x00000100 = 256) cleared.
      2. For every town p_town_1..18 (19..36) and castle p_castle_1..40 (37..76):
         if faction is in minor set (15,16,18,19), reassign alternating to
         The Red (17) / The White (20) via script_give_center_to_faction (108).
      3. Assign the 4 user-approved non-adjacent corner castles + nearest village:
           - castle_12 (48) + village_61 (137) -> fac_kingdom_1 (15) / lord 228 (Mortifera)
           - castle_14 (50) + village_26 (102) -> fac_kingdom_2 (16) / lord 229 (The_Black_Baron)
           - castle_4  (40) + village_67 (143) -> fac_kingdom_4 (18) / lord 231 (Silver_Dragon)
           - castle_30 (66) + village_44 (120) -> fac_kingdom_5 (19) / lord 232 (Cardinal_Aegis)
         And reassign all OTHER villages whose bound center (slot 120) belongs
         to Red/White so no orphaned minor-faction villages remain.
      4. Buff all 4 minor lone castle garrisons via 3 extra cf_reinforce_party calls.
      5. Downsize each minor faction to 1 leader + 3 active lieutenants (4 heroes):
         remove map parties and mark slto_inactive (0) for knight_*_4..20:
           kingdom_1: 237..254 (end excl.)
           kingdom_2: 257..274
           kingdom_4: 297..314
           kingdom_5: 317..334
      6. Set lore relations: Brotherhood (19) hostile (-20) to Vampires (16) &
         Werewolves (15); Red/White (17, 20) neutral (0) to all 4 minor factions.
    """
    NEG = 0x80000000
    op_neq = op["eq"] | NEG
    op_try_for = op["try_for_range"]
    op_try_begin = op["try_begin"]
    op_else_try = op["else_try"]
    op_try_end = op["try_end"]
    op_call = op["call_script"]
    op_store_fac = op["store_faction_of_party"]
    op_p_get_slot = op["party_get_slot"]
    op_p_set_slot = op["party_set_slot"]
    op_t_get_slot = op["troop_get_slot"]
    op_t_set_slot = op["troop_set_slot"]
    op_p_active = op["party_is_active"]
    op_rm_party = op["remove_party"]
    op_p_flags = op["party_set_flags"]
    op_assign = op["assign"]
    op_val_add = op["val_add"]
    op_val_mod = op["val_mod"]
    op_eq = op["eq"]
    op_gt = op["gt"]
    op_set_rel = op["set_relation"]

    # Allocate safe local slots right after game_start's existing locals (Warband cap is 128!)
    if first_free_local + 7 > 120:
        raise RuntimeError(f"Not enough free local slots in game_start: first_free_local={first_free_local}")
    loc_cur = tag(TAG_LOCAL, first_free_local + 0)
    loc_fac = tag(TAG_LOCAL, first_free_local + 1)
    loc_tog = tag(TAG_LOCAL, first_free_local + 2)
    loc_tgt = tag(TAG_LOCAL, first_free_local + 3)
    loc_bnd = tag(TAG_LOCAL, first_free_local + 4)
    loc_k = tag(TAG_LOCAL, first_free_local + 5)
    loc_lp = tag(TAG_LOCAL, first_free_local + 6)

    scr_give_fac = tag(TAG_SCRIPT, 108)
    scr_give_lord = tag(TAG_SCRIPT, 111)
    scr_reinforce = tag(TAG_SCRIPT, 119)

    fac_k1, fac_k2, fac_red, fac_k4, fac_k5, fac_white = (
        tag(TAG_FACTION, 15),
        tag(TAG_FACTION, 16),
        tag(TAG_FACTION, 17),
        tag(TAG_FACTION, 18),
        tag(TAG_FACTION, 19),
        tag(TAG_FACTION, 20),
    )
    minor_facs = (fac_k1, fac_k2, fac_k4, fac_k5)

    stmts: list[list[str]] = []
    def emit(opcode: int, *params: int) -> None:
        stmts.append(enc_stmt(opcode, *params))

    # 1. Ensure Barter Faire (p_zendar = 18) is visible/enabled (clear pf_disabled = 0x00000100 = 256)
    emit(op_p_flags, tag(TAG_PARTY, 18), 256, 0)

    # 2. Reassign all towns + castles currently owned by minor factions -> Red (17) / White (20)
    emit(op_assign, loc_tog, 0)
    emit(op_try_for, loc_cur, tag(TAG_PARTY, 19), tag(TAG_PARTY, 77))  # p_town_1 .. p_village_1
    emit(op_store_fac, loc_fac, loc_cur)
    emit(op_try_begin)
    emit(op_eq, loc_fac, fac_k1)
    emit(op_assign, loc_tgt, fac_red)
    emit(op_else_try)
    emit(op_eq, loc_fac, fac_k2)
    emit(op_assign, loc_tgt, fac_red)
    emit(op_else_try)
    emit(op_eq, loc_fac, fac_k4)
    emit(op_assign, loc_tgt, fac_white)
    emit(op_else_try)
    emit(op_eq, loc_fac, fac_k5)
    emit(op_assign, loc_tgt, fac_white)
    emit(op_else_try)
    emit(op_assign, loc_tgt, -1)
    emit(op_try_end)
    # Alternate Red/White cleanly when reassigning
    emit(op_try_begin)
    emit(op_gt, loc_tgt, 0)
    emit(op_try_begin)
    emit(op_eq, loc_tog, 0)
    emit(op_call, scr_give_fac, loc_cur, fac_red)
    emit(op_else_try)
    emit(op_call, scr_give_fac, loc_cur, fac_white)
    emit(op_try_end)
    emit(op_val_add, loc_tog, 1)
    emit(op_val_mod, loc_tog, 2)
    emit(op_try_end)
    emit(op_try_end)

    # 2b. Sync all villages to match their bound Red/White center BEFORE carving out the 4 minor enclaves
    emit(op_try_for, loc_cur, tag(TAG_PARTY, 77), tag(TAG_PARTY, 167))  # p_village_1 .. p_salt_mine
    emit(op_p_get_slot, loc_bnd, loc_cur, 120)  # slot_village_bound_center = 120
    emit(op_try_begin)
    emit(op_gt, loc_bnd, 0)
    emit(op_store_fac, loc_fac, loc_bnd)
    emit(op_call, scr_give_fac, loc_cur, loc_fac)
    emit(op_try_end)
    emit(op_try_end)

    # 3. Assign the 4 exact corner castles + nearest village to the 4 minor factions & leaders
    corner_assignments = [
        (48, 137, fac_k1, 228),  # Werewolves (NW): castle_12 + village_61 -> Mortifera
        (50, 102, fac_k2, 229),  # Vampires (SW):   castle_14 + village_26 -> The_Black_Baron
        (40, 143, fac_k4, 231),  # Silver Dragon(NE):castle_4  + village_67 -> Silver_Dragon
        (66, 120, fac_k5, 232),  # Brotherhood(SE): castle_30 + village_44 -> Cardinal_Aegis
    ]
    for castle_idx, village_idx, fac_t, lord_idx in corner_assignments:
        cp = tag(TAG_PARTY, castle_idx)
        vp = tag(TAG_PARTY, village_idx)
        lt = tag(TAG_TROOP, lord_idx)
        emit(op_call, scr_give_fac, cp, fac_t)
        emit(op_call, scr_give_lord, cp, lt, 0)
        emit(op_p_set_slot, vp, 120, cp)  # rebind slot_village_bound_center -> minor castle
        emit(op_call, scr_give_fac, vp, fac_t)
        emit(op_call, scr_give_lord, vp, lt, 0)
        # 4. Buff lone castle garrison (~1.5x survival buffer); wrap cf_ script so failure never aborts game_start
        for _ in range(3):
            emit(op_try_begin)
            emit(op_call, scr_reinforce, cp)
            emit(op_try_end)

    # 5. Downsize each minor faction to 1 leader + 3 named lieutenants (deactivate knight_*_4..20)
    inactive_ranges = [
        (237, 254),  # kingdom_1: keep 228 (Mortifera), 234..236
        (257, 274),  # kingdom_2: keep 229 (The_Black_Baron), 254..256
        (297, 314),  # kingdom_4: keep 231 (Silver_Dragon), 294..296
        (317, 334),  # kingdom_5: keep 232 (Cardinal_Aegis), 314..316
    ]
    for start_i, end_i in inactive_ranges:
        emit(op_try_for, loc_k, tag(TAG_TROOP, start_i), tag(TAG_TROOP, end_i))
        emit(op_t_get_slot, loc_lp, loc_k, 8)  # slot_troop_leaded_party = 8
        emit(op_try_begin)
        emit(op_gt, loc_lp, 0)
        emit(op_p_active, loc_lp)
        emit(op_rm_party, loc_lp)
        emit(op_try_end)
        emit(op_t_set_slot, loc_k, 8, -1)
        emit(op_t_set_slot, loc_k, 2, 0)  # slot_troop_occupation = slto_inactive (0)
        emit(op_try_end)

    # 6. Lore diplomacy: Brotherhood hostile to Vampires & Werewolves; Red/White start neutral with minors
    for a, b, val in [
        (fac_k5, fac_k1, -20),
        (fac_k5, fac_k2, -20),
        (fac_k1, fac_k5, -20),
        (fac_k2, fac_k5, -20),
        (fac_red, fac_k1, 0), (fac_red, fac_k2, 0), (fac_red, fac_k4, 0), (fac_red, fac_k5, 0),
        (fac_white, fac_k1, 0), (fac_white, fac_k2, 0), (fac_white, fac_k4, 0), (fac_white, fac_k5, 0),
    ]:
        emit(op_set_rel, a, b, val)

    # Flatten tokens
    tokens: list[str] = []
    for st in stmts:
        tokens.extend(st)
    return len(stmts), tokens


def patch_music_txt(src: Path, dst: Path, music_dir: Path) -> dict:
    lines = src.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    available = {p.name.casefold(): p.name for p in music_dir.iterdir() if p.is_file()}
    out = [lines[0]]
    remapped = 0
    missing = []
    for line in lines[1:]:
        s = line.strip()
        if not s:
            out.append(line)
            continue
        parts = s.split()
        fname = parts[0]
        if fname == "cant_find_this.ogg" or fname.casefold() in available:
            out.append(line)
            continue
        if fname.lower().endswith(".wav"):
            ogg = Path(fname).stem + ".ogg"
            if ogg.casefold() in available:
                parts[0] = available[ogg.casefold()]
                out.append(" ".join(parts))
                remapped += 1
                continue
        missing.append(fname)
        out.append(line)
    dst.write_text("\n".join(out) + "\n", encoding="utf-8")
    return {"remapped_wav_to_ogg": remapped, "missing": sorted(set(missing))}


def patch_sounds_txt(src: Path, dst: Path, sounds_dir: Path) -> dict:
    lines = src.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    available = {p.name.casefold(): p.name for p in sounds_dir.iterdir() if p.is_file()}
    # Find sample count line
    n_samples = int(lines[1].strip())
    out = [lines[0], lines[1]]
    remapped = 0
    for i in range(2, 2 + n_samples):
        parts = lines[i].strip().split()
        fname = parts[0]
        if fname.lower().endswith(".wav"):
            ogg = Path(fname).stem + ".ogg"
            if ogg.casefold() in available:
                parts[0] = available[ogg.casefold()]
                remapped += 1
        out.append(" " + " ".join(parts))
    out.extend(lines[2 + n_samples :])
    dst.write_text("\n".join(out) + "\n", encoding="utf-8")
    return {"samples": n_samples, "remapped_wav_to_ogg": remapped}


def clean_variables_txt(b_vars_path: Path, b_uses_path: Path, out_dir: Path, keep_count: int = 770) -> dict:
    raw_vars = [l.strip() for l in b_vars_path.read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.strip()]
    orig_total = len(raw_vars)
    seen: set[str] = set()
    kept: list[str] = []
    disambiguated: list[str] = []
    for idx, v in enumerate(raw_vars[:keep_count]):
        name = v.lstrip("$")
        if name in seen:
            new_name = f"{name}_slot{idx}"
            disambiguated.append(f"{idx}: {name} -> {new_name}")
            name = new_name
        seen.add(name)
        kept.append(name)
    dups = {k: c for k, c in Counter(kept).items() if c > 1}
    (out_dir / "variables.txt").write_text("\n".join(kept) + "\n", encoding="utf-8")
    if b_uses_path.is_file():
        uses = b_uses_path.read_text(encoding="utf-8-sig", errors="replace").split()
        trimmed_uses = uses[:keep_count] + ["0"] * max(0, keep_count - len(uses))
        (out_dir / "variable_uses.txt").write_text(" ".join(trimmed_uses) + "\n", encoding="utf-8")
    return {
        "original_lines": orig_total,
        "kept_lines": len(kept),
        "removed_junk_lines": orig_total - len(kept),
        "disambiguated_slots": disambiguated,
        "duplicates_in_kept": dups,
    }


def inject_rtw_items(b_items_path: Path, r_items_path: Path, dst_path: Path) -> dict:
    # Load RTW-only item IDs from phase3_diff_catalog.json
    cat_path = PROJECT_ROOT / "docs" / "phase3_diff_catalog.json"
    cat = json.loads(cat_path.read_text(encoding="utf-8"))
    rtw_only_ids = set(cat["tables"]["items"]["only_in_rtw"])

    # Extract full multi-line item blocks from RTW item_kinds1.txt
    r_lines = r_items_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    rtw_blocks: list[tuple[str, list[str]]] = []
    i = 2
    while i < len(r_lines):
        s = r_lines[i].strip()
        if s.startswith("itm_"):
            iid = s.split()[0]
            block = [r_lines[i]]
            j = i + 1
            while j < len(r_lines) and not r_lines[j].strip().startswith("itm_"):
                block.append(r_lines[j])
                j += 1
            if iid in rtw_only_ids:
                rtw_blocks.append((iid, block))
            i = j
        else:
            i += 1

    # Read BloodWB item_kinds1.txt and insert right BEFORE itm_items_end
    b_lines = b_items_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    declared_old = int(b_lines[1].strip())
    end_line_idx = next(idx for idx, l in enumerate(b_lines) if l.strip().startswith("itm_items_end "))

    out = list(b_lines[:end_line_idx])
    injected_ids = []
    for iid, block in rtw_blocks:
        out.extend(block)
        if out[-1].strip() != "":
            out.append("")
        injected_ids.append(iid)
    out.extend(b_lines[end_line_idx:])
    new_declared = declared_old + len(injected_ids)
    out[1] = str(new_declared)
    dst_path.write_text("\n".join(out) + "\n", encoding="utf-8")

    return {
        "declared_old": declared_old,
        "injected_count": len(injected_ids),
        "declared_new": new_declared,
        "old_items_end_idx": declared_old - 1,
        "new_items_end_idx": new_declared - 1,
        "injected_ids": injected_ids,
    }


def patch_scripts_txt(b_scripts_path: Path, dst_path: Path, old_items_end_idx: int, new_items_end_idx: int, op: dict[str, int]) -> dict:
    raw_lines = b_scripts_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    # Strip trailing '#' comment lines (VC placeholder)
    stripped_comments = 0
    lines = []
    for l in raw_lines:
        if l.lstrip().startswith("#"):
            stripped_comments += 1
            continue
        lines.append(l)

    # Trim trailing blank lines
    while lines and not lines[-1].strip():
        lines.pop()

    # Update exact itm_items_end tag references
    old_tag = str(tag(TAG_ITEM, old_items_end_idx))
    new_tag = str(tag(TAG_ITEM, new_items_end_idx))
    items_end_updated = 0
    for i in range(len(lines)):
        if old_tag in lines[i]:
            c = len(re.findall(rf"\b{old_tag}\b", lines[i]))
            if c:
                lines[i] = re.sub(rf"\b{old_tag}\b", new_tag, lines[i])
                items_end_updated += c

    # Locate game_start header + body line
    gs_hdr_idx = next(i for i, l in enumerate(lines) if l.strip() == "game_start -1")
    gs_body_idx = gs_hdr_idx + 1
    parts = lines[gs_body_idx].strip().split()
    orig_op_cnt = int(parts[0])
    loc_min = tag(TAG_LOCAL, 0)
    loc_max = tag(TAG_LOCAL + 1, 0)
    used_locals = [int(t) - loc_min for t in parts[1:] if t.isdigit() and loc_min <= int(t) < loc_max]
    first_free_local = (max(used_locals) + 1) if used_locals else 0
    patch_op_cnt, patch_tokens = build_game_start_post_patch(op, first_free_local)
    new_op_cnt = orig_op_cnt + patch_op_cnt
    new_body = " " + str(new_op_cnt) + " " + " ".join(parts[1:] + patch_tokens) + " "
    lines[gs_body_idx] = new_body

    dst_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "stripped_comments": stripped_comments,
        "items_end_refs_updated": items_end_updated,
        "game_start_ops_before": orig_op_cnt,
        "game_start_ops_added": patch_op_cnt,
        "game_start_ops_after": new_op_cnt,
    }


EXTRA_BYTECODE_TABLES = (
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
)


def update_items_end_refs_other_tables(out_dir: Path, old_items_end_idx: int, new_items_end_idx: int) -> dict[str, int]:
    """Update exact TAG_ITEM|old_items_end_idx references across all non-script bytecode TXT tables."""
    old_tag = str(tag(TAG_ITEM, old_items_end_idx))
    new_tag = str(tag(TAG_ITEM, new_items_end_idx))
    pat = re.compile(rf"\b{old_tag}\b")
    updated: dict[str, int] = {}
    for fname in EXTRA_BYTECODE_TABLES:
        fpath = out_dir / fname
        if not fpath.is_file():
            continue
        text = fpath.read_text(encoding="utf-8-sig", errors="replace")
        if old_tag not in text:
            continue
        new_text, count = pat.subn(new_tag, text)
        if count:
            fpath.write_text(new_text, encoding="utf-8")
            updated[fname] = count
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bloodwb", type=Path, default=BLOODWB)
    parser.add_argument("--rtw-build", type=Path, default=RTW_BUILD)
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    parser.add_argument("--report-out", type=Path, default=REPORT_PATH)
    args = parser.parse_args()

    out = args.out
    out.mkdir(parents=True, exist_ok=True)

    print("=" * 72)
    print(f"PHASE 3: BUILDING UNIFIED MODULE -> {out}")
    print("=" * 72)

    # 1. Copy Phase 2 verified binary assets
    asset_counts = {}
    for sub in ("Resource", "SceneObj", "Textures", "Music", "Sounds"):
        cnt = copy_dir_fresh(args.rtw_build / sub, out / sub)
        asset_counts[sub] = cnt
        print(f"  [ASSETS] Copied {sub}/ ({cnt} files)")

    # 2. Copy BloodWB clean Warband 1.174 compiled tables (skip dirty/patched files)
    skip_copy = {
        "module.ini", "config.ini", "main.bmp", "music.txt", "sounds.txt",
        "variables.txt", "variable_uses.txt", "item_kinds1.txt", "scripts.txt",
        "build_migration.py", "static_validation.py", "RUNTIME_STABILITY_TESTS.py",
        "VC_FORMATION_MIGRATION_VALIDATION.py", "BUILD_PIPELINE.md", "ASSET_AUDIT_REPORT.md",
        "presentations.txt.before_designer_port", "presentations.txt.pre_custom_battle.bak",
    }
    copied_tables = []
    for p in sorted(args.bloodwb.iterdir()):
        if p.is_file() and p.suffix == ".txt" and p.name not in skip_copy:
            shutil.copy2(p, out / p.name)
            copied_tables.append(p.name)
    print(f"  [TABLES] Copied {len(copied_tables)} BloodWB compiled TXT tables.")

    # 3. Copy RTW cover art + Phase 2 module.ini (set launcher name -> RTW_Unified)
    shutil.copy2(args.rtw_build / "main.bmp", out / "main.bmp")
    ini_text = (args.rtw_build / "module.ini").read_text(encoding="utf-8-sig")
    ini_text = re.sub(r"^module_name\s*=.*$", "module_name = RustTheWheel_Unified", ini_text, flags=re.MULTILINE)
    (out / "module.ini").write_text(ini_text, encoding="utf-8")
    print("  [CONFIG] Installed RTW main.bmp & module.ini (24/24 BRFs, scan_module_sounds=1).")

    # 4. Copy RTW languages/ temporarily (Phase 5 will merge cn_s + patch delta keys)
    copy_dir_fresh(args.rtw_build / "languages", out / "languages")

    # 5. Remap music.txt & sounds.txt (.wav -> Phase 2 .ogg)
    mus_res = patch_music_txt(args.bloodwb / "music.txt", out / "music.txt", out / "Music")
    snd_res = patch_sounds_txt(args.bloodwb / "sounds.txt", out / "sounds.txt", out / "Sounds")
    print(f"  [AUDIO]  music.txt remapped={mus_res['remapped_wav_to_ogg']}, missing={mus_res['missing']}")
    print(f"  [AUDIO]  sounds.txt samples={snd_res['samples']}, remapped={snd_res['remapped_wav_to_ogg']}")

    # 6. Clean variables.txt (keep 0..769, strip 648 junk/duplicate trailing lines)
    var_res = clean_variables_txt(args.bloodwb / "variables.txt", args.bloodwb / "variable_uses.txt", out, keep_count=770)
    print(f"  [VARS]   {var_res['original_lines']} -> {var_res['kept_lines']} (removed {var_res['removed_junk_lines']} junk lines, dups={len(var_res['duplicates_in_kept'])})")

    # 7. Inject 16 RTW-only items before itm_items_end
    itm_res = inject_rtw_items(args.bloodwb / "item_kinds1.txt", args.rtw_build / "item_kinds1.txt", out / "item_kinds1.txt")
    print(f"  [ITEMS]  {itm_res['declared_old']} -> {itm_res['declared_new']} (+{itm_res['injected_count']} RTW items, items_end {itm_res['old_items_end_idx']} -> {itm_res['new_items_end_idx']})")

    # 8. Patch scripts.txt (strip '#' comment, update items_end refs, append game_start minor faction setup)
    op_map = load_op_map()
    scr_res = patch_scripts_txt(args.bloodwb / "scripts.txt", out / "scripts.txt", itm_res["old_items_end_idx"], itm_res["new_items_end_idx"], op_map)
    extra_itm_refs = update_items_end_refs_other_tables(out, itm_res["old_items_end_idx"], itm_res["new_items_end_idx"])
    scr_res["items_end_refs_other_tables"] = extra_itm_refs
    print(f"  [SCRIPTS] stripped_comments={scr_res['stripped_comments']}, items_end_refs={scr_res['items_end_refs_updated']}, other_tables={extra_itm_refs}, game_start ops: {scr_res['game_start_ops_before']} -> {scr_res['game_start_ops_after']} (+{scr_res['game_start_ops_added']})")

    # 9. Automated Verification Gate on build/RTW_Unified/
    print("\n" + "=" * 72)
    print("PHASE 3 AUTOMATED VERIFICATION GATE (build/RTW_Unified/)")
    print("=" * 72)
    status_a, res_a = check_A(candidate_path=str(out / "scripts.txt"), output_dir=str(PROJECT_ROOT / "verification_results"))

    # Verify skins.txt sounds all exist in unified sounds.txt
    snd_lines = [l.strip() for l in (out / "sounds.txt").read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    n_s = int(snd_lines[1])
    snd_defs = {l.split()[0] for l in snd_lines[3 + n_s :] if l.split()[0].startswith("snd_")}
    skin_snds = sorted(set(re.findall(r"\bsnd_[A-Za-z0-9_]+", (out / "skins.txt").read_text(encoding="utf-8-sig"))))
    missing_skin_snds = [s for s in skin_snds if s not in snd_defs]
    print(f"[skins.txt] missing sounds={missing_skin_snds}")

    # Verify item count
    itm_lines = [l.strip() for l in (out / "item_kinds1.txt").read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    itm_decl = int(itm_lines[1])
    itm_parsed = sum(1 for l in itm_lines[2:] if l.startswith("itm_"))
    print(f"[item_kinds1.txt] declared={itm_decl}, parsed={itm_parsed}")

    # Verify scripts.txt has 0 '#' comment lines
    scr_comments = sum(1 for l in (out / "scripts.txt").read_text(encoding="utf-8-sig").splitlines() if l.lstrip().startswith("#"))
    print(f"[scripts.txt] comment lines={scr_comments}")

    overall = (
        status_a == "PASS"
        and not missing_skin_snds
        and not mus_res["missing"]
        and itm_decl == itm_parsed
        and scr_comments == 0
        and not var_res["duplicates_in_kept"]
    )
    report = {
        "out_dir": str(out),
        "assets": asset_counts,
        "tables_copied": copied_tables,
        "music": mus_res,
        "sounds": snd_res,
        "variables": var_res,
        "items": itm_res,
        "scripts": scr_res,
        "check_A_status": status_a,
        "skins_missing_sounds": missing_skin_snds,
        "item_count_ok": itm_decl == itm_parsed,
        "overall_pass": overall,
    }
    args.report_out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nPHASE 3 OVERALL GATE: {'PASS' if overall else 'FAIL'}")
    print(f"Report saved to: {args.report_out}")
    return 0 if overall else 1


if __name__ == "__main__":
    sys.exit(main())
