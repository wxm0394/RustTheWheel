#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 8: Port SnS_remake's embedded Troop Tree Viewer & All-Items Viewer
into RTW_Unified's Report Menu (`menu_reports`).

Compiled directly to standard Warband 1.174 bytecode (zero WSE2 dependency):
  - Presentations (3):
      * prsnt_faction_troop_tree  (6 RTW kingdoms + Mercs / Farmers / Refugees / Zombies)
      * prsnt_troop_note          (3D portrait, stats incl. Firearms, scrollable equipment)
      * prsnt_all_items           (19 categories incl. Pistols/Muskets/Bullets, modifiers,
                                   3D preview, pagination, Get button gated by $cheat_mode)
  - Helper Scripts (10):
      * prsnt_lines, prsnt_lines_to, prsnt_upgrade_tree_troop_and_name,
        prsnt_upgrade_tree_troop_cost, get_troop_max_hp, prsnt_culture_troop_tree,
        cstm_get_items_array, cstm_setup_item_arrays, cstm_get_item_from_array,
        item_has_modifier
  - Menu entries added to `menu_reports` (before `mno_resume_travelling`):
      * mno_view_faction_troop_tree
      * mno_view_all_items_viewer
  - Localization updated for `languages/cn_s/game_menus.csv` & `languages/cns/game_menus.csv`.

Idempotent: safe to re-run without duplicating entries or corrupting indices.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.opcode_common import load_known_opcodes, resolve_header_operations_path
from tools.verify_checks import check_A

# ---------------------------------------------------------------------------
# Warband 1.174 Constants (verbatim from module_system_1174/header_*.py)
# ---------------------------------------------------------------------------
TAG_SHIFT = 56
TAG_REGISTER = 1
TAG_VARIABLE = 2
TAG_STRING = 3
TAG_ITEM = 4
TAG_TROOP = 5
TAG_FACTION = 6
TAG_SCRIPT = 13
TAG_LOCAL = 17
TAG_MESH = 20
TAG_PRESENTATION = 21
TAG_QUICK_STRING = 22
TAG_TABLEAU = 24

OP_THIS_OR_NEXT = 0x40000000  # 1073741824
OP_NEG = 0x80000000           # 2147483648

TI_ON_PRESENTATION_LOAD = -60.0
TI_ON_PRESENTATION_RUN = -61.0
TI_ON_PRESENTATION_EVENT_STATE_CHANGE = -62.0
TI_ON_PRESENTATION_MOUSE_ENTER_LEAVE = -63.0

KEY_ESCAPE = 0x01
KEY_RIGHT_MOUSE_BUTTON = 0xE1

# Text flags (header_presentations.py)
TF_LEFT_ALIGN = 0x00000004
TF_CENTER_JUSTIFY = 0x00000010
TF_DOUBLE_SPACE = 0x00000800
TF_VERTICAL_ALIGN_CENTER = 0x00001000
TF_SCROLLABLE = 0x00002000

# Attributes, skills, weapon proficiencies (header_troops.py, ID_skills.py)
CA_STRENGTH = 0
CA_AGILITY = 1
CA_INTELLIGENCE = 2
CA_CHARISMA = 3

SKL_HORSE_ARCHERY = 23
SKL_RIDING = 24
SKL_ATHLETICS = 25
SKL_SHIELD = 26
SKL_POWER_DRAW = 33
SKL_POWER_THROW = 34
SKL_POWER_STRIKE = 35
SKL_IRONFLESH = 36

WPT_ONE_HANDED = 0
WPT_TWO_HANDED = 1
WPT_POLEARM = 2
WPT_ARCHERY = 3
WPT_CROSSBOW = 4
WPT_THROWING = 5
WPT_FIREARM = 6

# Item types (header_items.py)
ITP_TYPES: list[tuple[str, int]] = [
    ("trp_cstm_items_horses", 0x01),
    ("trp_cstm_items_one_handed_weapons", 0x02),
    ("trp_cstm_items_two_handed_weapons", 0x03),
    ("trp_cstm_items_polearms", 0x04),
    ("trp_cstm_items_arrows", 0x05),
    ("trp_cstm_items_bolts", 0x06),
    ("trp_cstm_items_shields", 0x07),
    ("trp_cstm_items_bows", 0x08),
    ("trp_cstm_items_crossbows", 0x09),
    ("trp_cstm_items_throwing_weapons", 0x0A),
    ("trp_cstm_items_goods", 0x0B),
    ("trp_cstm_items_caps_and_helmets", 0x0C),
    ("trp_cstm_items_body_armour", 0x0D),
    ("trp_cstm_items_boots_and_greaves", 0x0E),
    ("trp_cstm_items_gloves_and_gauntlets", 0x0F),
    ("trp_cstm_items_pistols", 0x10),
    ("trp_cstm_items_muskets", 0x11),
    ("trp_cstm_items_bullets", 0x12),
    ("trp_cstm_items_books", 0x14),
]

IMOD_STUBBORN = 32
IMOD_SPIRITED = 35
IMOD_CHAMPION = 36

# Faction / slot constants (SnS_remake & Native 1.174 module_constants.py)
SLOT_FACTION_CULTURE = 10
SLOT_FACTION_STATE = 21
SLOT_FACTION_TIER_1_TROOP = 41
SFS_INACTIVE = 2

# Layout constants (SnS_remake module_constants.py)
TITLE_POS_X = 500
TITLE_POS_Y = 650
TITLE_SIZE = 2000
TITLE_BLACK = 0x000000
TITLE_RED = 0xFF0000
SMALLER_SIZE = 600
WORKING_POS_Y = 550
TROOP_TREE_LEFT = 60
TROOP_TREE_SPACE_X = 170
TROOP_TREE_SPACE_Y = 140
TROOP_TREE_SIZE_X = 375
TROOP_TREE_SIZE_Y = 500

# 43 item modifier display strings (exact order matching imod_plain=0 .. imod_large_bag=42)
IMOD_STRINGS: list[tuple[str, str]] = [
    ("str_cstm_imod_string_plain", "Plain"),
    ("str_cstm_imod_string_cracked", "Cracked"),
    ("str_cstm_imod_string_rusty", "Rusty"),
    ("str_cstm_imod_string_bent", "Bent"),
    ("str_cstm_imod_string_chipped", "Chipped"),
    ("str_cstm_imod_string_battered", "Battered"),
    ("str_cstm_imod_string_poor", "Poor"),
    ("str_cstm_imod_string_crude", "Crude"),
    ("str_cstm_imod_string_old", "Old"),
    ("str_cstm_imod_string_cheap", "Cheap"),
    ("str_cstm_imod_string_fine", "Fine"),
    ("str_cstm_imod_string_well_made", "Well_Made"),
    ("str_cstm_imod_string_sharp", "Sharp"),
    ("str_cstm_imod_string_balanced", "Balanced"),
    ("str_cstm_imod_string_tempered", "Tempered"),
    ("str_cstm_imod_string_deadly", "Deadly"),
    ("str_cstm_imod_string_exquisite", "Exquisite"),
    ("str_cstm_imod_string_masterwork", "Masterwork"),
    ("str_cstm_imod_string_heavy", "Heavy"),
    ("str_cstm_imod_string_strong", "Strong"),
    ("str_cstm_imod_string_powerful", "Powerful"),
    ("str_cstm_imod_string_tattered", "Tattered"),
    ("str_cstm_imod_string_ragged", "Ragged"),
    ("str_cstm_imod_string_rough", "Rough"),
    ("str_cstm_imod_string_sturdy", "Sturdy"),
    ("str_cstm_imod_string_thick", "Thick"),
    ("str_cstm_imod_string_hardened", "Hardened"),
    ("str_cstm_imod_string_reinforced", "Reinforced"),
    ("str_cstm_imod_string_superb", "Superb"),
    ("str_cstm_imod_string_lordly", "Lordly"),
    ("str_cstm_imod_string_lame", "Lame"),
    ("str_cstm_imod_string_swaybacked", "Swaybacked"),
    ("str_cstm_imod_string_stubborn", "Stubborn"),
    ("str_cstm_imod_string_timid", "Timid"),
    ("str_cstm_imod_string_meek", "Meek"),
    ("str_cstm_imod_string_spirited", "Spirited"),
    ("str_cstm_imod_string_champion", "Champion"),
    ("str_cstm_imod_string_fresh", "Fresh"),
    ("str_cstm_imod_string_day_old", "Day_Old"),
    ("str_cstm_imod_string_two_day_old", "Two_Day_Old"),
    ("str_cstm_imod_string_smelling", "Smelling"),
    ("str_cstm_imod_string_rotten", "Rotten"),
    ("str_cstm_imod_string_large_bag", "Large_Bag"),
]

# New global variables needed by the viewers (reuses existing names if already present)
NEW_GLOBALS = [
    "g_presentation_obj_1",
    "g_presentation_obj_2",
    "g_presentation_obj_21",
    "g_presentation_next_presentation",
    "g_current_opened_item_details",
    "faction_display",
    "g_lab_tree_sel",
    "temp",
    "cheat_mode",
    "all_items_container",
    "all_items_done_button",
    "all_items_item_details_overlay",
    "all_items_items_array",
    "all_items_page_no",
    "all_items_page_selector",
    "all_items_quality_selector",
    "all_items_type_selector",
    "g_all_items_get_button",
    "g_all_items_imod",
    "g_all_items_qty",
    "g_all_items_qty_input",
    "g_all_items_restart_item",
    "g_lab_items_count",
    "g_lab_items_inited",
    "g_last_sel_item",
    "g_modifier_count",
]

DEFAULT_LIVE_CANDIDATES = [
    Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/RTW_Unified"),
    Path("/home/wxm/GOG Games/Mount Blade Warband/game/Modules/RTW_Unified"),
]


def tag(tag_type: int, idx: int) -> int:
    return (tag_type << TAG_SHIFT) | idx


def reg(i: int) -> int:
    return tag(TAG_REGISTER, i)


def load_op_map() -> dict[str, int]:
    hp = resolve_header_operations_path(None)
    known = load_known_opcodes(hp)
    op_map: dict[str, int] = {}
    for k, v in known.items():
        if isinstance(k, str) and isinstance(v, tuple):
            op_map[k] = int(v[0])
        elif isinstance(k, str) and isinstance(v, int):
            op_map[k] = v
    return op_map


# ---------------------------------------------------------------------------
# Symbol table loaders (read exact indices from target compiled .txt files)
# ---------------------------------------------------------------------------
def load_simple_count_ids(path: Path, prefix: str, skip_header_lines: int = 2) -> list[str]:
    lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    ids: list[str] = []
    for l in lines[skip_header_lines:]:
        s = l.strip()
        if s.startswith(prefix):
            ids.append(s.split()[0])
    return ids


def load_item_ids(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    ids: list[str] = []
    for l in lines[2:]:
        s = l.strip()
        if s.startswith("itm_"):
            ids.append(s.split()[0])
    return ids


def load_troop_ids(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    ids: list[str] = []
    for l in lines[2:]:
        s = l.strip()
        if s.startswith("trp_"):
            ids.append(s.split()[0])
    return ids


def load_faction_ids(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    ids: list[str] = []
    for l in lines[2:]:
        s = l.strip()
        # factions.txt lines start with "fac_..." or "0 fac_..."
        toks = s.split()
        if toks and toks[0].startswith("fac_"):
            ids.append(toks[0])
        elif len(toks) >= 2 and toks[1].startswith("fac_"):
            ids.append(toks[1])
    return ids


def load_script_ids(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    ids: list[str] = []
    i = 2
    while i < len(lines):
        s = lines[i].strip()
        if not s:
            i += 1
            continue
        ids.append(s.split()[0])
        i += 2
    return ids


def load_presentation_ids(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    ids: list[str] = []
    for l in lines[2:]:
        s = l.strip()
        if s.startswith("prsnt_"):
            ids.append(s.split()[0])
    return ids


def load_quick_strings(path: Path) -> tuple[list[str], dict[str, int]]:
    lines = [l.strip() for l in path.read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.strip()]
    entries = lines[1:]
    idx_map = {e.split(None, 1)[0]: i for i, e in enumerate(entries)}
    return entries, idx_map


def load_variables(var_path: Path, uses_path: Path) -> tuple[list[str], list[str], dict[str, int]]:
    vars_list = [l.strip() for l in var_path.read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.strip()]
    uses_list = [l.strip() for l in uses_path.read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.strip()]
    while len(uses_list) < len(vars_list):
        uses_list.append("0")
    idx_map = {name: i for i, name in enumerate(vars_list)}
    return vars_list, uses_list, idx_map


# ---------------------------------------------------------------------------
# Lightweight Warband 1.174 Statement Block Assembler
# ---------------------------------------------------------------------------
class BlockBuilder:
    """Assembles readable Python tuples into Warband 1.174 bytecode statements."""

    def __init__(self, op_map: dict[str, int], syms: dict[str, Any]):
        self.op = op_map
        self.syms = syms
        self.locals: dict[str, int] = {}
        self.stmts: list[tuple[int, list[int]]] = []

    def loc(self, name: str) -> int:
        if name not in self.locals:
            self.locals[name] = len(self.locals)
        return tag(TAG_LOCAL, self.locals[name])

    def gvar(self, name: str) -> int:
        key = name.lstrip("$")
        if key not in self.syms["vars"]:
            raise KeyError(f"Unknown global variable: {key}")
        return tag(TAG_VARIABLE, self.syms["vars"][key])

    def qstr(self, text: str) -> int:
        return tag(TAG_QUICK_STRING, self.syms["ensure_qstr"](text))

    def s_id(self, name: str) -> int:
        return tag(TAG_STRING, self.syms["strings"][name])

    def trp(self, name: str) -> int:
        return tag(TAG_TROOP, self.syms["troops"][name])

    def itm(self, name: str) -> int:
        return tag(TAG_ITEM, self.syms["items"][name])

    def fac(self, name: str) -> int:
        return tag(TAG_FACTION, self.syms["factions"][name])

    def scr(self, name: str) -> int:
        return tag(TAG_SCRIPT, self.syms["scripts"][name])

    def mesh(self, name: str) -> int:
        return tag(TAG_MESH, self.syms["meshes"][name])

    def prsnt(self, name: str) -> int:
        return tag(TAG_PRESENTATION, self.syms["presentations"][name])

    def tab(self, name: str) -> int:
        return tag(TAG_TABLEAU, self.syms["tableaus"][name])

    def emit(self, opcode_expr: str | int, *args: int) -> None:
        if isinstance(opcode_expr, int):
            opc = opcode_expr
        elif "|" in opcode_expr:
            flags = 0
            parts = opcode_expr.split("|")
            base = parts[-1]
            for f in parts[:-1]:
                if f == "this_or_next":
                    flags |= OP_THIS_OR_NEXT
                elif f == "neg":
                    flags |= OP_NEG
                else:
                    raise ValueError(f"Unknown opcode prefix: {f}")
            opc = flags | self.op[base]
        else:
            opc = self.op[opcode_expr]
        self.stmts.append((opc, list(args)))

    def encode(self) -> str:
        toks = [str(len(self.stmts))]
        for opc, args in self.stmts:
            toks.append(str(opc))
            toks.append(str(len(args)))
            toks.extend(str(a) for a in args)
        return " " + " ".join(toks) + " "


# ---------------------------------------------------------------------------
# Phase 8 Step 1: Ensure dummy troops (`trp_temp_array_d`, `trp_cstm_items_*`)
# ---------------------------------------------------------------------------
def ensure_dummy_troops(troops_path: Path) -> tuple[list[str], int]:
    lines = troops_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    existing_ids = load_troop_ids(troops_path)
    existing_set = set(existing_ids)

    needed: list[str] = []
    if "trp_temp_array_d" not in existing_set:
        needed.append("trp_temp_array_d")
    for tid, _ in ITP_TYPES:
        if tid not in existing_set:
            needed.append(tid)
    if "trp_cstm_items_arrays_end" not in existing_set:
        needed.append("trp_cstm_items_arrays_end")

    # Self-repair any previously emitted 12-zero facekey line (Warband 1.174 expects 8 ints)
    repaired_fk = False
    for i, l in enumerate(lines):
        if l.strip() == "0 0 0 0 0 0 0 0 0 0 0 0":
            lines[i] = "  0 0 0 0 0 0 0 0 "
            repaired_fk = True
    if repaired_fk:
        troops_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if not needed:
        return existing_ids, 0

    decl = int(lines[1].strip())
    assert decl == len(existing_ids), f"troops.txt declared={decl} != parsed={len(existing_ids)}"

    # Exact 7-line Warband 1.174 dummy troop block matching trp_temp_array_c
    new_blocks: list[str] = []
    for tid in needed:
        label = tid[4:]
        new_blocks.extend([
            f"{tid} {{!}}{label} {{!}}{label} 0 48 0 0 3 0 0",
            "  -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 -1 0 ",
            "  0 0 0 0 0",
            " 0 0 0 0 0 0 0",
            "0 0 0 0 0 0 ",
            "  0 0 0 0 0 0 0 0 ",
            "",
        ])

    lines[1] = str(decl + len(needed))
    while lines and not lines[-1].strip():
        lines.pop()
    lines.append("")
    lines.extend(new_blocks)
    troops_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return load_troop_ids(troops_path), len(needed)


# ---------------------------------------------------------------------------
# Phase 8 Step 2: Ensure strings (`str_faction_troop_tree` + `str_cstm_imod_*`)
# ---------------------------------------------------------------------------
def ensure_strings(strings_path: Path) -> tuple[dict[str, int], int]:
    lines = strings_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    existing_ids: dict[str, int] = {}
    count = 0
    for l in lines[2:]:
        s = l.strip()
        if s.startswith("str_"):
            existing_ids.setdefault(s.split()[0], count)
            count += 1

    added = 0
    to_add: list[tuple[str, str]] = []
    if "str_faction_troop_tree" not in existing_ids:
        to_add.append(("str_faction_troop_tree", "Faction_Troop_Tree"))
    for sid, txt in IMOD_STRINGS:
        if sid not in existing_ids:
            to_add.append((sid, txt))

    if to_add:
        decl = int(lines[1].strip())
        assert decl == count, f"strings.txt declared={decl} != parsed={count}"
        lines[1] = str(decl + len(to_add))
        while lines and not lines[-1].strip():
            lines.pop()
        for sid, txt in to_add:
            lines.append(f"{sid} {txt}")
            existing_ids[sid] = count
            count += 1
            added += 1
        strings_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Verify contiguous ordering for imod strings (required by store_add str_id = plain + imod)
    plain_idx = existing_ids["str_cstm_imod_string_plain"]
    for offset, (sid, _) in enumerate(IMOD_STRINGS):
        assert existing_ids[sid] == plain_idx + offset, f"Non-contiguous imod string {sid}"
    return existing_ids, added


# ---------------------------------------------------------------------------
# Phase 8 Step 3: Build & append the 10 helper scripts
# ---------------------------------------------------------------------------
SCRIPT_NAMES = [
    "copy_inventory",
    "prsnt_lines",
    "prsnt_lines_to",
    "prsnt_upgrade_tree_troop_and_name",
    "prsnt_upgrade_tree_troop_cost",
    "get_troop_max_hp",
    "prsnt_culture_troop_tree",
    "cstm_get_items_array",
    "cstm_setup_item_arrays",
    "cstm_get_item_from_array",
    "item_has_modifier",
]

PRES_NAMES = [
    "prsnt_faction_troop_tree",
    "prsnt_troop_note",
    "prsnt_all_items",
]


def detect_neutral_roots(troop_map: dict[str, int]) -> dict[str, list[str]]:
    """Auto-detect RTW/BloodWB neutral troop tree roots that actually exist in troops.txt."""
    mercs = [t for t in ("trp_townsman", "trp_watchman", "trp_mercenary_scout") if t in troop_map][:1]
    farmers = [t for t in ("trp_manhunter", "trp_farmer") if t in troop_map]
    women = [t for t in ("trp_refugee", "trp_peasant_woman", "trp_slave_girl") if t in troop_map]
    # Undead / Zombies (prefer base tier-1 variants in BloodWB/RTW_Unified)
    undead_candidates = [
        "trp_undead1", "trp_zombie", "trp_zombie_1", "trp_ghoul",
        "trp_burned1", "trp_putrid1", "trp_preserved1",
    ]
    undead = [t for t in undead_candidates if t in troop_map][:4]
    if not undead:
        undead = sorted([t for t in troop_map if re.match(r"trp_(zombie|undead|ghoul)\w*1?$", t)])[:4]
    return {"mercs": mercs, "farmers": farmers, "women": women, "undead": undead}


def build_script_body(name: str, op_map: dict[str, int], syms: dict[str, Any]) -> str:
    b = BlockBuilder(op_map, syms)

    if name == "copy_inventory":
        source, target, inv_cap, i_slot, item, imod, amount = (
            b.loc("source"), b.loc("target"), b.loc("inv_cap"),
            b.loc("i_slot"), b.loc("item"), b.loc("imod"), b.loc("amount"),
        )
        b.emit("store_script_param_1", source)
        b.emit("store_script_param_2", target)
        b.emit("troop_clear_inventory", target)
        b.emit("troop_get_inventory_capacity", inv_cap, source)
        b.emit("try_for_range", i_slot, 0, inv_cap)
        b.emit("troop_get_inventory_slot", item, source, i_slot)
        b.emit("troop_set_inventory_slot", target, i_slot, item)
        b.emit("troop_get_inventory_slot_modifier", imod, source, i_slot)
        b.emit("troop_set_inventory_slot_modifier", target, i_slot, imod)
        b.emit("troop_inventory_slot_get_item_amount", amount, source, i_slot)
        b.emit("gt", amount, 0)
        b.emit("troop_inventory_slot_set_item_amount", target, i_slot, amount)
        b.emit("try_end")
    elif name == "prsnt_lines":
        sx, sy, px, py, col = b.loc("size_x"), b.loc("size_y"), b.loc("pos_x"), b.loc("pos_y"), b.loc("color")
        b.emit("store_script_param", sx, 1)
        b.emit("store_script_param", sy, 2)
        b.emit("store_script_param", px, 3)
        b.emit("store_script_param", py, 4)
        b.emit("store_script_param", col, 5)
        b.emit("create_mesh_overlay", reg(1), b.mesh("mesh_white_plane"))
        b.emit("val_mul", sx, 50)
        b.emit("val_mul", sy, 50)
        b.emit("position_set_x", 0, sx)
        b.emit("position_set_y", 0, sy)
        b.emit("overlay_set_size", reg(1), 0)
        b.emit("position_set_x", 0, px)
        b.emit("position_set_y", 0, py)
        b.emit("overlay_set_position", reg(1), 0)
        b.emit("overlay_set_color", reg(1), col)

    elif name == "prsnt_lines_to":
        x1, y1, x2, y2, col = b.loc("x1"), b.loc("y1"), b.loc("x2"), b.loc("y2"), b.loc("col")
        sz, xm = b.loc("sz"), b.loc("xm")
        b.emit("store_script_param", x1, 1)
        b.emit("store_script_param", y1, 2)
        b.emit("store_script_param", x2, 3)
        b.emit("store_script_param", y2, 4)
        b.emit("store_script_param", col, 5)
        b.emit("try_begin")
        b.emit("eq", x1, x2)
        b.emit("store_sub", sz, y1, y2)
        b.emit("val_abs", sz)
        b.emit("val_min", y1, y2)
        b.emit("call_script", b.scr("prsnt_lines"), 4, sz, x1, y1, col)
        b.emit("else_try")
        b.emit("eq", y1, y2)
        b.emit("store_sub", sz, x1, x2)
        b.emit("val_abs", sz)
        b.emit("val_min", x1, x2)
        b.emit("call_script", b.scr("prsnt_lines"), sz, 5, x1, y1, col)
        b.emit("else_try")
        b.emit("store_add", xm, x1, x2)
        b.emit("val_div", xm, 2)
        b.emit("val_sub", xm, 6)
        b.emit("call_script", b.scr("prsnt_lines_to"), x1, y1, xm, y1, col)
        b.emit("call_script", b.scr("prsnt_lines_to"), xm, y1, xm, y2, col)
        b.emit("call_script", b.scr("prsnt_lines_to"), xm, y2, x2, y2, col)
        b.emit("try_end")

    elif name == "prsnt_upgrade_tree_troop_and_name":
        trp_no, px, py, cur_t = b.loc("troop_no"), b.loc("pos_x"), b.loc("pos_y"), b.loc("cur_troop")
        b.emit("store_script_param", trp_no, 1)
        b.emit("store_script_param", px, 2)
        b.emit("store_script_param", py, 3)
        b.emit("str_store_troop_name", 1, trp_no)
        b.emit("create_text_overlay", reg(1), b.qstr("{s1}"), TF_CENTER_JUSTIFY | TF_VERTICAL_ALIGN_CENTER)
        b.emit("position_set_x", 1, SMALLER_SIZE)
        b.emit("position_set_y", 1, SMALLER_SIZE)
        b.emit("overlay_set_size", reg(1), 1)
        b.emit("position_set_x", 1, px)
        b.emit("position_set_y", 1, py)
        b.emit("overlay_set_position", reg(1), 1)
        b.emit("val_sub", px, 52)
        b.emit("store_mul", cur_t, trp_no, 2)
        b.emit("create_image_button_overlay_with_tableau_material", reg(1), -1, b.tab("tab_game_party_window"), cur_t)
        b.emit("position_set_x", 1, TROOP_TREE_SIZE_X)
        b.emit("position_set_y", 1, TROOP_TREE_SIZE_Y)
        b.emit("overlay_set_size", reg(1), 1)
        b.emit("position_set_x", 1, px)
        b.emit("position_set_y", 1, py)
        b.emit("overlay_set_position", reg(1), 1)

    elif name == "prsnt_upgrade_tree_troop_cost":
        trp_no, px, py = b.loc("troop_no"), b.loc("pos_x"), b.loc("pos_y")
        b.emit("store_script_param", trp_no, 1)
        b.emit("store_script_param", px, 2)
        b.emit("store_script_param", py, 3)
        if "game_get_upgrade_cost" in syms["scripts"]:
            b.emit("call_script", b.scr("game_get_upgrade_cost"), trp_no)
        else:
            # BloodWB / RTW_Unified lacks script_game_get_upgrade_cost; inline Native 1.174 formula
            t_lvl = b.loc("troop_level")
            b.emit("store_character_level", t_lvl, trp_no)
            b.emit("try_begin")
            b.emit("is_between", t_lvl, 0, 6)
            b.emit("assign", reg(0), 10)
            b.emit("else_try")
            b.emit("is_between", t_lvl, 6, 11)
            b.emit("assign", reg(0), 20)
            b.emit("else_try")
            b.emit("is_between", t_lvl, 11, 16)
            b.emit("assign", reg(0), 40)
            b.emit("else_try")
            b.emit("is_between", t_lvl, 16, 21)
            b.emit("assign", reg(0), 80)
            b.emit("else_try")
            b.emit("is_between", t_lvl, 21, 26)
            b.emit("assign", reg(0), 120)
            b.emit("else_try")
            b.emit("is_between", t_lvl, 26, 31)
            b.emit("assign", reg(0), 160)
            b.emit("else_try")
            b.emit("assign", reg(0), 200)
            b.emit("try_end")
        b.emit("create_text_overlay", reg(1), b.qstr("{reg0}"), TF_LEFT_ALIGN | TF_VERTICAL_ALIGN_CENTER)
        b.emit("position_set_x", 1, px)
        b.emit("position_set_y", 1, py)
        b.emit("overlay_set_position", reg(1), 1)
        b.emit("position_set_x", 1, SMALLER_SIZE)
        b.emit("position_set_y", 1, SMALLER_SIZE)
        b.emit("overlay_set_size", reg(1), 1)

    elif name == "get_troop_max_hp":
        trp, skl, att = b.loc("troop"), b.loc("skill"), b.loc("attrib")
        b.emit("store_script_param_1", trp)
        b.emit("store_skill_level", skl, SKL_IRONFLESH, trp)
        b.emit("store_attribute_level", att, trp, CA_STRENGTH)
        b.emit("val_mul", skl, 2)
        b.emit("val_add", skl, att)
        b.emit("val_add", skl, 35)
        b.emit("assign", reg(0), skl)

    elif name == "prsnt_culture_troop_tree":
        t_a = b.trp("trp_temp_array_a")
        t_b = b.trp("trp_temp_array_b")
        t_c = b.trp("trp_temp_array_c")
        culture = b.loc("culture")
        slot = b.loc("slot")
        num = b.loc("num")
        num2 = b.loc("num2")
        num3 = b.loc("num3")
        root_cnt = b.loc("root_count")
        trp_no = b.loc("troop_no")
        max_tier = b.loc("max_tier")
        no_tier = b.loc("no_tier")
        tier = b.loc("tier")
        prev_tier = b.loc("prev_tier")
        next_tier = b.loc("next_tier")
        s_prev = b.loc("slot_for_prev_num")
        s_num = b.loc("slot_for_num")
        prev_num = b.loc("prev_num")
        tree_no = b.loc("tree_no")
        prev_slot = b.loc("prev_slot")
        end = b.loc("end")
        i_v = b.loc("i")
        other_ps = b.loc("other_prev_slot")
        next_trp = b.loc("next_troop")
        max_num_tier = b.loc("max_num_tier")
        leaf_cnt = b.loc("leaf_cnt")
        subs = b.loc("subs")
        child_ls = b.loc("child_leaf_slot")
        child_lv = b.loc("child_leaves")
        leaf_s = b.loc("leaf_slot")
        r_cnt = b.loc("r_cnt")
        r_end = b.loc("r_end")
        acc_idx = b.loc("acc_leaf_idx")
        r_no = b.loc("r_no")
        r_is = b.loc("r_idx_slot")
        r_ls = b.loc("r_leaf_slot")
        r_lv = b.loc("r_leaves")
        idx_s = b.loc("idx_slot")
        cur_li = b.loc("cur_leaf_idx")
        has_ch = b.loc("has_child")
        ch_is = b.loc("child_idx_slot")
        pos = b.loc("pos")
        prev_pos = b.loc("prev_pos")
        posx = b.loc("posx")
        posy = b.loc("posy")
        cur_s = b.loc("cur_slot")
        cur_s1 = b.loc("cur_slot1")
        cur_s2 = b.loc("cur_slot2")
        slot2 = b.loc("slot2")
        posy_u = b.loc("posy_to_use")
        posx1 = b.loc("posx1")
        posx2 = b.loc("posx2")
        posx3 = b.loc("posx3")
        posy1 = b.loc("posy1")
        posy2 = b.loc("posy2")

        b.emit("store_script_param_1", culture)

        # Clear temp arrays 0..99 (and +100, +200, +300)
        b.emit("try_for_range", slot, 0, 100)
        b.emit("troop_set_slot", t_a, slot, 0)
        b.emit("troop_set_slot", t_b, slot, 0)
        b.emit("troop_set_slot", t_c, slot, 0)
        b.emit("store_add", num, slot, 100)
        b.emit("troop_set_slot", t_b, num, -1)
        b.emit("troop_set_slot", t_c, num, -1)
        b.emit("store_add", num2, slot, 200)
        b.emit("troop_set_slot", t_c, num2, 0)
        b.emit("store_add", num3, slot, 300)
        b.emit("troop_set_slot", t_c, num3, 0)
        b.emit("try_end")

        # Initialize lowest tier root troops (RTW_Unified neutral extras 108..111 + faction cultures)
        roots = syms["neutral_roots"]
        b.emit("assign", root_cnt, 0)
        b.emit("try_begin")
        b.emit("eq", culture, 108)
        for idx_r, tid in enumerate(roots["mercs"], start=1):
            b.emit("troop_set_slot", t_a, idx_r, idx_r)
            b.emit("troop_set_slot", t_b, idx_r, b.trp(tid))
        b.emit("assign", root_cnt, len(roots["mercs"]))
        b.emit("else_try")
        b.emit("eq", culture, 109)
        for idx_r, tid in enumerate(roots["farmers"], start=1):
            b.emit("troop_set_slot", t_a, idx_r, idx_r)
            b.emit("troop_set_slot", t_b, idx_r, b.trp(tid))
        b.emit("assign", root_cnt, len(roots["farmers"]))
        b.emit("else_try")
        b.emit("eq", culture, 110)
        for idx_r, tid in enumerate(roots["women"], start=1):
            b.emit("troop_set_slot", t_a, idx_r, idx_r)
            b.emit("troop_set_slot", t_b, idx_r, b.trp(tid))
        b.emit("assign", root_cnt, len(roots["women"]))
        b.emit("else_try")
        b.emit("eq", culture, 111)
        for idx_r, tid in enumerate(roots["undead"], start=1):
            b.emit("troop_set_slot", t_a, idx_r, idx_r)
            b.emit("troop_set_slot", t_b, idx_r, b.trp(tid))
        b.emit("assign", root_cnt, len(roots["undead"]))
        b.emit("else_try")
        b.emit("faction_get_slot", trp_no, culture, SLOT_FACTION_TIER_1_TROOP)
        b.emit("gt", trp_no, 0)
        b.emit("assign", root_cnt, 1)
        b.emit("troop_set_slot", t_a, 1, 1)
        b.emit("troop_set_slot", t_b, 1, trp_no)
        b.emit("try_end")
        b.emit("troop_set_slot", t_a, 0, root_cnt)

        # Tier expansion (up to 9 upgrade steps)
        b.emit("assign", max_tier, 0)
        b.emit("assign", no_tier, 0)
        b.emit("try_for_range", tier, 1, 10)
        b.emit("eq", no_tier, 0)
        b.emit("assign", no_tier, 1)
        b.emit("store_sub", prev_tier, tier, 1)
        b.emit("store_mul", s_prev, prev_tier, 10)
        b.emit("store_mul", s_num, tier, 10)
        b.emit("assign", num, 0)
        b.emit("troop_get_slot", prev_num, t_a, s_prev)
        b.emit("gt", prev_num, 0)
        b.emit("val_add", prev_num, 1)
        b.emit("try_for_range", tree_no, 1, prev_num)
        b.emit("store_add", prev_slot, tree_no, s_prev)
        b.emit("troop_get_slot", trp_no, t_b, prev_slot)
        b.emit("gt", trp_no, 0)
        b.emit("assign", end, tree_no)
        b.emit("try_for_range", i_v, 1, end)
        b.emit("store_add", other_ps, i_v, s_prev)
        b.emit("neq", prev_slot, other_ps)
        b.emit("troop_slot_eq", t_b, other_ps, trp_no)
        b.emit("assign", end, 0)
        b.emit("try_end")
        b.emit("neq", end, 0)
        b.emit("troop_get_upgrade_troop", next_trp, trp_no, 0)
        b.emit("gt", next_trp, 0)
        b.emit("assign", no_tier, 0)
        b.emit("val_add", num, 1)
        b.emit("troop_set_slot", t_a, s_num, num)
        b.emit("store_add", slot, s_num, num)
        b.emit("troop_set_slot", t_a, slot, tree_no)
        b.emit("troop_set_slot", t_b, slot, next_trp)
        b.emit("troop_get_upgrade_troop", next_trp, trp_no, 1)
        b.emit("gt", next_trp, 0)
        b.emit("val_add", num, 1)
        b.emit("troop_set_slot", t_a, s_num, num)
        b.emit("store_add", slot, s_num, num)
        b.emit("troop_set_slot", t_a, slot, tree_no)
        b.emit("troop_set_slot", t_b, slot, next_trp)
        b.emit("try_end")
        b.emit("eq", no_tier, 0)
        b.emit("val_add", max_tier, 1)
        b.emit("try_end")
        b.emit("store_mul", max_num_tier, max_tier, 10)
        b.emit("val_add", max_tier, 1)

        # Pass 1: Bottom-up subtree leaf count in t_c[slot + 200]
        b.emit("try_for_range_backwards", tier, 0, max_tier)
        b.emit("store_mul", s_prev, tier, 10)
        b.emit("store_add", next_tier, tier, 1)
        b.emit("store_mul", s_num, next_tier, 10)
        b.emit("troop_get_slot", prev_num, t_a, s_prev)
        b.emit("gt", prev_num, 0)
        b.emit("val_add", prev_num, 1)
        b.emit("try_for_range", tree_no, 1, prev_num)
        b.emit("store_add", prev_slot, tree_no, s_prev)
        b.emit("assign", leaf_cnt, 0)
        b.emit("try_begin")
        b.emit("lt", next_tier, max_tier)
        b.emit("try_for_range", subs, 1, 10)
        b.emit("store_add", slot, subs, s_num)
        b.emit("troop_slot_eq", t_a, slot, tree_no)
        b.emit("troop_get_slot", trp_no, t_b, slot)
        b.emit("gt", trp_no, 0)
        b.emit("assign", end, slot)
        b.emit("try_for_range", i_v, 0, end)
        b.emit("neq", i_v, slot)
        b.emit("troop_slot_eq", t_b, i_v, trp_no)
        b.emit("assign", end, 0)
        b.emit("try_end")
        b.emit("neq", end, 0)
        b.emit("store_add", child_ls, slot, 200)
        b.emit("troop_get_slot", child_lv, t_c, child_ls)
        b.emit("val_add", leaf_cnt, child_lv)
        b.emit("try_end")
        b.emit("try_end")
        b.emit("try_begin")
        b.emit("eq", leaf_cnt, 0)
        b.emit("assign", leaf_cnt, 1)
        b.emit("try_end")
        b.emit("store_add", leaf_s, prev_slot, 200)
        b.emit("troop_set_slot", t_c, leaf_s, leaf_cnt)
        b.emit("try_end")
        b.emit("try_end")

        # Pass 2: Top-down starting leaf index in t_c[slot + 300] & Y for leaf nodes
        b.emit("troop_get_slot", r_cnt, t_a, 0)
        b.emit("store_add", r_end, r_cnt, 1)
        b.emit("assign", acc_idx, 1)
        b.emit("try_for_range", r_no, 1, r_end)
        b.emit("store_add", r_is, 300, r_no)
        b.emit("troop_set_slot", t_c, r_is, acc_idx)
        b.emit("store_add", r_ls, 200, r_no)
        b.emit("troop_get_slot", r_lv, t_c, r_ls)
        b.emit("val_add", acc_idx, r_lv)
        b.emit("try_end")

        b.emit("try_for_range", tier, 0, max_tier)
        b.emit("store_mul", s_prev, tier, 10)
        b.emit("store_add", next_tier, tier, 1)
        b.emit("store_mul", s_num, next_tier, 10)
        b.emit("troop_get_slot", prev_num, t_a, s_prev)
        b.emit("gt", prev_num, 0)
        b.emit("val_add", prev_num, 1)
        b.emit("try_for_range", tree_no, 1, prev_num)
        b.emit("store_add", prev_slot, tree_no, s_prev)
        b.emit("store_add", idx_s, prev_slot, 300)
        b.emit("troop_get_slot", cur_li, t_c, idx_s)
        b.emit("assign", has_ch, 0)
        b.emit("try_begin")
        b.emit("lt", next_tier, max_tier)
        b.emit("try_for_range", subs, 1, 10)
        b.emit("store_add", slot, subs, s_num)
        b.emit("troop_slot_eq", t_a, slot, tree_no)
        b.emit("troop_get_slot", trp_no, t_b, slot)
        b.emit("gt", trp_no, 0)
        b.emit("assign", end, slot)
        b.emit("try_for_range", i_v, 0, end)
        b.emit("neq", i_v, slot)
        b.emit("troop_slot_eq", t_b, i_v, trp_no)
        b.emit("assign", end, 0)
        b.emit("try_end")
        b.emit("neq", end, 0)
        b.emit("assign", has_ch, 1)
        b.emit("store_add", ch_is, slot, 300)
        b.emit("troop_set_slot", t_c, ch_is, cur_li)
        b.emit("store_add", child_ls, slot, 200)
        b.emit("troop_get_slot", child_lv, t_c, child_ls)
        b.emit("val_add", cur_li, child_lv)
        b.emit("try_end")
        b.emit("try_end")
        b.emit("try_begin")
        b.emit("eq", has_ch, 0)
        b.emit("try_begin")
        b.emit("ge", acc_idx, 5)
        b.emit("store_mul", subs, cur_li, 126)
        b.emit("store_sub", pos, WORKING_POS_Y + 52, subs)
        b.emit("else_try")
        b.emit("store_mul", subs, cur_li, TROOP_TREE_SPACE_Y)
        b.emit("store_sub", pos, WORKING_POS_Y + 35, subs)
        b.emit("try_end")
        b.emit("troop_set_slot", t_c, prev_slot, pos)
        b.emit("try_end")
        b.emit("try_end")
        b.emit("try_end")

        # Pass 3: Bottom-up average children Y
        b.emit("try_for_range_backwards", tier, 1, max_tier)
        b.emit("store_mul", s_num, tier, 10)
        b.emit("store_sub", prev_tier, tier, 1)
        b.emit("store_mul", s_prev, prev_tier, 10)
        b.emit("troop_get_slot", prev_num, t_a, s_prev)
        b.emit("gt", prev_num, 0)
        b.emit("val_add", prev_num, 1)
        b.emit("try_for_range", tree_no, 1, prev_num)
        b.emit("store_add", prev_slot, tree_no, s_prev)
        b.emit("assign", prev_pos, 0)
        b.emit("assign", num, 0)
        b.emit("try_for_range", subs, 1, 10)
        b.emit("store_add", slot, subs, s_num)
        b.emit("troop_slot_eq", t_a, slot, tree_no)
        b.emit("troop_get_slot", trp_no, t_b, slot)
        b.emit("assign", end, slot)
        b.emit("try_for_range", i_v, 0, end)
        b.emit("neq", i_v, slot)
        b.emit("troop_slot_eq", t_b, i_v, trp_no)
        b.emit("assign", end, 0)
        b.emit("try_end")
        b.emit("neq", end, 0)
        b.emit("troop_get_slot", pos, t_c, slot)
        b.emit("val_add", prev_pos, pos)
        b.emit("val_add", num, 1)
        b.emit("try_end")
        b.emit("gt", num, 0)
        b.emit("val_div", prev_pos, num)
        b.emit("troop_set_slot", t_c, prev_slot, prev_pos)
        b.emit("try_end")
        b.emit("try_end")

        # Draw troops, names, connecting lines, and upgrade costs
        b.emit("val_add", max_num_tier, 11)
        b.emit("troop_set_slot", t_c, 100, 0)
        b.emit("assign", num, 100)
        b.emit("try_for_range", slot, 0, max_num_tier)
        b.emit("troop_get_slot", trp_no, t_b, slot)
        b.emit("gt", trp_no, 0)
        b.emit("assign", end, slot)
        b.emit("try_for_range", i_v, 0, end)
        b.emit("neq", i_v, slot)
        b.emit("troop_slot_eq", t_b, i_v, trp_no)
        b.emit("assign", end, 0)
        b.emit("try_end")
        b.emit("neq", end, 0)
        b.emit("store_div", posx, slot, 10)
        b.emit("val_mul", posx, TROOP_TREE_SPACE_X)
        b.emit("val_add", posx, TROOP_TREE_LEFT)
        b.emit("troop_get_slot", posy, t_c, slot)
        b.emit("val_add", num, 1)
        b.emit("call_script", b.scr("prsnt_upgrade_tree_troop_and_name"), trp_no, posx, posy)
        b.emit("troop_set_slot", t_c, num, reg(1))
        b.emit("troop_set_slot", t_b, num, trp_no)
        b.emit("store_mod", cur_s, slot, 10)
        b.emit("gt", cur_s, 0)
        b.emit("store_sub", cur_s1, slot, cur_s)
        b.emit("val_add", cur_s1, 10)
        b.emit("store_add", cur_s2, cur_s1, 10)
        b.emit("try_for_range", slot2, cur_s1, cur_s2)
        b.emit("troop_slot_ge", t_b, slot2, 1)
        b.emit("troop_slot_eq", t_a, slot2, cur_s)
        b.emit("troop_get_slot", trp_no, t_b, slot2)
        b.emit("assign", end, slot2)
        b.emit("try_for_range", i_v, cur_s1, end)
        b.emit("neq", i_v, cur_s1)
        b.emit("troop_slot_eq", t_b, i_v, trp_no)
        b.emit("assign", posy_u, i_v)
        b.emit("assign", end, 0)
        b.emit("try_end")
        b.emit("try_begin")
        b.emit("neq", end, 0)
        b.emit("assign", posy_u, slot2)
        b.emit("try_end")
        b.emit("store_add", posx2, posx, TROOP_TREE_SPACE_X)
        b.emit("store_add", posx1, posx, TROOP_TREE_SPACE_X // 2)
        b.emit("troop_get_slot", posy2, t_c, posy_u)
        b.emit("store_add", posy1, posy, TROOP_TREE_SPACE_Y // 2)
        b.emit("val_add", posy2, TROOP_TREE_SPACE_Y // 2)
        b.emit("try_begin")
        b.emit("neq", end, 0)
        b.emit("call_script", b.scr("prsnt_lines_to"), posx, posy1, posx2, posy2, TITLE_BLACK)
        b.emit("val_sub", posy2, 3)
        b.emit("call_script", b.scr("prsnt_upgrade_tree_troop_cost"), trp_no, posx1, posy2)
        b.emit("else_try")
        b.emit("val_sub", posy2, 20)
        b.emit("store_sub", posx3, posx2, 20)
        b.emit("call_script", b.scr("prsnt_lines_to"), posx, posy1, posx3, posy2, TITLE_BLACK)
        b.emit("call_script", b.scr("prsnt_lines_to"), posx3, posy2, posx2, posy2, TITLE_BLACK)
        b.emit("try_end")
        b.emit("try_end")
        b.emit("try_end")
        b.emit("troop_set_slot", t_c, 100, num)

    elif name == "cstm_get_items_array":
        itp = b.loc("item_type")
        b.emit("store_script_param", itp, 1)
        b.emit("assign", reg(0), -1)
        for i, (tid, tval) in enumerate(ITP_TYPES):
            b.emit("try_begin" if i == 0 else "else_try")
            b.emit("eq", itp, tval)
            b.emit("assign", reg(0), b.trp(tid))
        b.emit("try_end")

    elif name == "cstm_setup_item_arrays":
        arr, cur_itm, typ, cnt, slot = b.loc("arr"), b.loc("cur_item"), b.loc("type"), b.loc("cnt"), b.loc("slot")
        itm_end = syms["items_end_idx"]
        b.emit("try_for_range", arr, b.trp("trp_cstm_items_horses"), b.trp("trp_cstm_items_arrays_end"))
        b.emit("troop_set_slot", arr, 0, 0)
        b.emit("try_end")
        b.emit("try_for_range", cur_itm, 1, itm_end)
        b.emit("item_get_type", typ, cur_itm)
        b.emit("gt", typ, 0)
        b.emit("call_script", b.scr("cstm_get_items_array"), typ)
        b.emit("assign", arr, reg(0))
        b.emit("gt", arr, 0)
        b.emit("troop_get_slot", cnt, arr, 0)
        b.emit("store_add", slot, 2, cnt)
        b.emit("troop_set_slot", arr, slot, cur_itm)
        b.emit("val_add", cnt, 1)
        b.emit("troop_set_slot", arr, 0, cnt)
        b.emit("try_end")
        b.emit("assign", b.gvar("g_lab_items_inited"), 1)

    elif name == "cstm_get_item_from_array":
        arr, idx, cnt, slot = b.loc("arr"), b.loc("idx"), b.loc("cnt"), b.loc("slot")
        b.emit("store_script_param", arr, 1)
        b.emit("store_script_param", idx, 2)
        b.emit("troop_get_slot", cnt, arr, 0)
        b.emit("try_begin")
        b.emit("is_between", idx, 0, cnt)
        b.emit("store_add", slot, 2, idx)
        b.emit("troop_get_slot", reg(0), arr, slot)
        b.emit("else_try")
        b.emit("assign", reg(0), 0)
        b.emit("try_end")

    elif name == "item_has_modifier":
        ino, imod, has_m, typ = b.loc("item_no"), b.loc("imod"), b.loc("has_mod"), b.loc("type")
        b.emit("store_script_param", ino, 1)
        b.emit("store_script_param", imod, 2)
        b.emit("assign", has_m, 0)
        b.emit("try_begin")
        b.emit("item_has_modifier", ino, imod)
        b.emit("assign", has_m, 1)
        b.emit("else_try")
        b.emit("item_get_type", typ, ino)
        b.emit("eq", typ, 1)  # itp_type_horse
        b.emit("this_or_next|eq", imod, IMOD_STUBBORN)
        b.emit("this_or_next|eq", imod, IMOD_SPIRITED)
        b.emit("eq", imod, IMOD_CHAMPION)
        b.emit("assign", has_m, 1)
        b.emit("try_end")
        b.emit("assign", reg(0), has_m)
    else:
        raise ValueError(f"Unhandled script: {name}")

    return b.encode()


# ---------------------------------------------------------------------------
# Phase 8 Step 4: Build & append the 3 presentations
# ---------------------------------------------------------------------------
def build_presentation_entry(name: str, op_map: dict[str, int], syms: dict[str, Any], gate_get_cheat: bool) -> list[str]:
    triggers: list[tuple[float, BlockBuilder]] = []

    if name == "prsnt_faction_troop_tree":
        bg_mesh = syms["meshes"]["mesh_load_window"]
        roots = syms["neutral_roots"]
        extra_labels: list[tuple[str, int]] = []
        if roots["mercs"]:
            extra_labels.append(("Neutral:_Mercenaries", 108))
        if roots["farmers"]:
            extra_labels.append(("Neutral:_Farmers_&_Manhunters", 109))
        if roots["women"]:
            extra_labels.append(("Neutral:_Refugees_&_Women", 110))
        if roots["undead"]:
            extra_labels.append(("Neutral:_Zombies_&_Undead", 111))

        # Trigger 1: ti_on_presentation_load
        b = BlockBuilder(op_map, syms)
        hi_f, lo_f, fac_v, num_k, ex_i, cult = (
            b.loc("hi_f"), b.loc("lo_f"), b.loc("fac"), b.loc("num_k"), b.loc("extra_idx"), b.loc("culture")
        )
        b.emit("presentation_set_duration", 999999)
        b.emit("set_fixed_point_multiplier", 1000)
        b.emit("create_game_button_overlay", b.gvar("g_presentation_obj_21"), b.qstr("Done"))
        b.emit("position_set_x", 1, 885)
        b.emit("position_set_y", 1, 30)
        b.emit("overlay_set_position", b.gvar("g_presentation_obj_21"), 1)

        # Title shadow + red header
        b.emit("position_set_y", 1, TITLE_POS_Y)
        b.emit("position_set_x", 1, TITLE_POS_X)
        b.emit("position_set_x", 3, TITLE_SIZE)
        b.emit("position_set_y", 3, TITLE_SIZE)
        b.emit("create_text_overlay", reg(0), b.s_id("str_faction_troop_tree"), TF_CENTER_JUSTIFY)
        b.emit("overlay_set_color", reg(0), TITLE_BLACK)
        b.emit("overlay_set_position", reg(0), 1)
        b.emit("overlay_set_size", reg(0), 3)
        b.emit("position_set_y", 1, TITLE_POS_Y - 1)
        b.emit("position_set_x", 1, TITLE_POS_X - 1)
        b.emit("create_text_overlay", reg(0), b.s_id("str_faction_troop_tree"), TF_CENTER_JUSTIFY)
        b.emit("overlay_set_color", reg(0), TITLE_RED)
        b.emit("overlay_set_position", reg(0), 1)
        b.emit("overlay_set_size", reg(0), 3)

        # Faction dropdown
        b.emit("create_combo_label_overlay", b.gvar("g_presentation_obj_1"))
        b.emit("position_set_x", 1, TITLE_POS_X)
        b.emit("position_set_y", 1, TITLE_POS_Y - 50)
        b.emit("overlay_set_position", b.gvar("g_presentation_obj_1"), 1)
        b.emit("assign", hi_f, b.fac("fac_kingdoms_end"))
        b.emit("try_begin")
        b.emit("faction_slot_eq", b.fac("fac_player_supporters_faction"), SLOT_FACTION_STATE, SFS_INACTIVE)
        b.emit("assign", lo_f, b.fac("fac_kingdom_1"))
        b.emit("else_try")
        b.emit("assign", lo_f, b.fac("fac_player_supporters_faction"))
        b.emit("try_end")
        b.emit("try_for_range", fac_v, lo_f, hi_f)
        b.emit("str_store_faction_name", 1, fac_v)
        b.emit("overlay_add_item", b.gvar("g_presentation_obj_1"), 1)
        b.emit("try_end")
        for lbl, _ in extra_labels:
            b.emit("overlay_add_item", b.gvar("g_presentation_obj_1"), b.qstr(lbl))
        b.emit("store_sub", num_k, hi_f, lo_f)
        b.emit("store_add", reg(12), num_k, len(extra_labels))
        b.emit("val_clamp", b.gvar("g_lab_tree_sel"), 0, reg(12))
        b.emit("overlay_set_val", b.gvar("g_presentation_obj_1"), b.gvar("g_lab_tree_sel"))
        b.emit("try_begin")
        b.emit("lt", b.gvar("g_lab_tree_sel"), num_k)
        b.emit("store_add", b.gvar("faction_display"), lo_f, b.gvar("g_lab_tree_sel"))
        b.emit("faction_get_slot", cult, b.gvar("faction_display"), SLOT_FACTION_CULTURE)
        b.emit("try_begin")
        b.emit("le", cult, 0)
        b.emit("assign", cult, b.fac("fac_culture_1"))
        b.emit("try_end")
        b.emit("else_try")
        b.emit("store_sub", ex_i, b.gvar("g_lab_tree_sel"), num_k)
        if extra_labels:
            for idx_e, (_, ccode) in enumerate(extra_labels):
                b.emit("try_begin" if idx_e == 0 else "else_try")
                b.emit("eq", ex_i, idx_e)
                b.emit("assign", cult, ccode)
            b.emit("try_end")
        b.emit("try_end")
        b.emit("call_script", b.scr("prsnt_culture_troop_tree"), cult)
        triggers.append((TI_ON_PRESENTATION_LOAD, b))

        # Trigger 2: ti_on_presentation_event_state_change
        b2 = BlockBuilder(op_map, syms)
        obj, val, lim, trp_n, slot = b2.loc("object"), b2.loc("value"), b2.loc("limit"), b2.loc("troop_no"), b2.loc("slot")
        b2.emit("store_trigger_param_1", obj)
        b2.emit("store_trigger_param_2", val)
        b2.emit("set_fixed_point_multiplier", 1000)
        b2.emit("try_begin")
        b2.emit("eq", obj, b2.gvar("g_presentation_obj_21"))
        b2.emit("assign", b2.gvar("faction_display"), 0)
        b2.emit("presentation_set_duration", 0)
        b2.emit("else_try")
        b2.emit("eq", obj, b2.gvar("g_presentation_obj_1"))
        b2.emit("assign", b2.gvar("g_lab_tree_sel"), val)
        b2.emit("start_presentation", b2.prsnt("prsnt_faction_troop_tree"))
        b2.emit("else_try")
        b2.emit("troop_get_slot", lim, b2.trp("trp_temp_array_c"), 100)
        b2.emit("val_add", lim, 1)
        b2.emit("assign", trp_n, 0)
        b2.emit("try_for_range", slot, 101, lim)
        b2.emit("le", trp_n, 0)
        b2.emit("troop_slot_eq", b2.trp("trp_temp_array_c"), slot, obj)
        b2.emit("troop_get_slot", trp_n, b2.trp("trp_temp_array_b"), slot)
        b2.emit("try_end")
        b2.emit("gt", trp_n, 0)
        b2.emit("assign", b2.gvar("temp"), trp_n)
        b2.emit("assign", b2.gvar("g_presentation_next_presentation"), b2.prsnt("prsnt_faction_troop_tree"))
        b2.emit("start_presentation", b2.prsnt("prsnt_troop_note"))
        b2.emit("try_end")
        triggers.append((TI_ON_PRESENTATION_EVENT_STATE_CHANGE, b2))

        # Trigger 3: ti_on_presentation_run
        b3 = BlockBuilder(op_map, syms)
        b3.emit("try_begin")
        b3.emit("this_or_next|key_clicked", KEY_ESCAPE)
        b3.emit("key_clicked", KEY_RIGHT_MOUSE_BUTTON)
        b3.emit("assign", b3.gvar("faction_display"), 0)
        b3.emit("presentation_set_duration", 0)
        b3.emit("try_end")
        triggers.append((TI_ON_PRESENTATION_RUN, b3))

    elif name == "prsnt_troop_note":
        bg_mesh = syms["meshes"]["mesh_load_window"]
        # Trigger 1: ti_on_presentation_load
        b = BlockBuilder(op_map, syms)
        t_a, t_b = b.trp("trp_temp_array_a"), b.trp("trp_temp_array_b")
        i_slot, itm, cur_t, lvl = b.loc("i_slot"), b.loc("item"), b.loc("cur_troop"), b.loc("troop_level")
        px, py, s_no, uh, uw, ino, ix, iy = (
            b.loc("pos_x"), b.loc("pos_y"), b.loc("slot_no"),
            b.loc("uh"), b.loc("uw"), b.loc("item_no"), b.loc("item_x"), b.loc("item_y")
        )
        b.emit("presentation_set_duration", 999999)
        b.emit("set_fixed_point_multiplier", 1000)
        b.emit("assign", b.gvar("g_current_opened_item_details"), -1)
        b.emit("call_script", b.scr("copy_inventory"), b.gvar("temp"), t_a)
        b.emit("try_for_range", i_slot, 0, 10)
        b.emit("troop_get_inventory_slot", itm, t_a, i_slot)
        b.emit("gt", itm, -1)
        b.emit("troop_add_item", t_a, itm)
        b.emit("troop_set_inventory_slot", t_a, i_slot, -1)
        b.emit("try_end")
        b.emit("create_game_button_overlay", b.gvar("g_presentation_obj_1"), b.qstr("Done"))
        b.emit("position_set_x", 1, 900)
        b.emit("position_set_y", 1, 25)
        b.emit("overlay_set_position", b.gvar("g_presentation_obj_1"), 1)
        b.emit("store_mul", cur_t, b.gvar("temp"), 2)
        b.emit("create_mesh_overlay_with_tableau_material", reg(0), -1, b.tab("tab_game_party_window"), cur_t)
        b.emit("position_set_x", 1, 750)
        b.emit("position_set_y", 1, 1000)
        b.emit("overlay_set_size", reg(0), 1)
        b.emit("position_set_x", 1, 750)
        b.emit("position_set_y", 1, 350)
        b.emit("overlay_set_position", reg(0), 1)
        b.emit("str_store_troop_name", 1, b.gvar("temp"))
        b.emit("store_character_level", lvl, b.gvar("temp"))
        b.emit("assign", reg(1), lvl)
        b.emit("str_store_string", 1, b.qstr("Name:_{s1}^Level:_{reg1}"))
        b.emit("call_script", b.scr("get_troop_max_hp"), b.gvar("temp"))
        b.emit("str_store_string", 1, b.qstr("{s1}^HP:_{reg0}"))
        b.emit("create_text_overlay", reg(0), b.qstr("{s1}"), TF_DOUBLE_SPACE)
        b.emit("position_set_x", 1, 500)
        b.emit("position_set_y", 1, 500)
        b.emit("overlay_set_position", reg(0), 1)
        # Left column stats
        b.emit("str_store_string", 3, b.qstr("Attributes:"))
        b.emit("store_attribute_level", reg(1), b.gvar("temp"), CA_STRENGTH)
        b.emit("store_attribute_level", reg(2), b.gvar("temp"), CA_INTELLIGENCE)
        b.emit("str_store_string", 3, b.qstr("{s3}^STR:_{reg1}^INT:_{reg2}^^Skills:"))
        b.emit("store_skill_level", reg(1), SKL_POWER_STRIKE, b.gvar("temp"))
        b.emit("store_skill_level", reg(2), SKL_POWER_DRAW, b.gvar("temp"))
        b.emit("store_skill_level", reg(3), SKL_POWER_THROW, b.gvar("temp"))
        b.emit("store_skill_level", reg(4), SKL_HORSE_ARCHERY, b.gvar("temp"))
        b.emit("str_store_string", 3, b.qstr("{s3}^Power_Strike:_{reg1}^Power_Draw:_{reg2}^Power_Throw:_{reg3}^Horse_Archery:_{reg4}^^Weapon_Proficiencies:"))
        b.emit("store_proficiency_level", reg(1), b.gvar("temp"), WPT_ONE_HANDED)
        b.emit("store_proficiency_level", reg(2), b.gvar("temp"), WPT_TWO_HANDED)
        b.emit("store_proficiency_level", reg(3), b.gvar("temp"), WPT_POLEARM)
        b.emit("str_store_string", 3, b.qstr("{s3}^1_Hand_Wpns:_{reg1}^2_Hand_Wpns:_{reg2}^Polearms:_{reg3}"))
        b.emit("create_text_overlay", reg(0), b.qstr("{s3}"), TF_DOUBLE_SPACE)
        b.emit("position_set_x", 1, 500)
        b.emit("position_set_y", 1, 100)
        b.emit("overlay_set_position", reg(0), 1)
        # Right column stats (incl. Firearms!)
        b.emit("str_store_string", 4, b.s_id("str_empty_string"))
        b.emit("store_attribute_level", reg(1), b.gvar("temp"), CA_AGILITY)
        b.emit("store_attribute_level", reg(2), b.gvar("temp"), CA_CHARISMA)
        b.emit("str_store_string", 4, b.qstr("{s4}^AGI:_{reg1}^CHA:_{reg2}^^"))
        b.emit("store_skill_level", reg(1), SKL_IRONFLESH, b.gvar("temp"))
        b.emit("store_skill_level", reg(2), SKL_ATHLETICS, b.gvar("temp"))
        b.emit("store_skill_level", reg(3), SKL_SHIELD, b.gvar("temp"))
        b.emit("store_skill_level", reg(4), SKL_RIDING, b.gvar("temp"))
        b.emit("str_store_string", 4, b.qstr("{s4}^Ironflesh:_{reg1}^Athletics:_{reg2}^Shield:_{reg3}^Riding:_{reg4}^^"))
        b.emit("store_proficiency_level", reg(1), b.gvar("temp"), WPT_ARCHERY)
        b.emit("store_proficiency_level", reg(2), b.gvar("temp"), WPT_CROSSBOW)
        b.emit("store_proficiency_level", reg(3), b.gvar("temp"), WPT_THROWING)
        b.emit("store_proficiency_level", reg(4), b.gvar("temp"), WPT_FIREARM)
        b.emit("str_store_string", 4, b.qstr("{s4}^Archery:_{reg1}^Crossbows:_{reg2}^Throwing:_{reg3}^Firearms:_{reg4}"))
        b.emit("create_text_overlay", reg(0), b.qstr("{s4}"), TF_DOUBLE_SPACE)
        b.emit("position_set_x", 1, 710)
        b.emit("position_set_y", 1, 100)
        b.emit("overlay_set_position", reg(0), 1)
        # Scrollable equipment container
        b.emit("str_clear", 0)
        b.emit("create_text_overlay", b.gvar("g_presentation_obj_2"), 0, TF_SCROLLABLE)
        b.emit("position_set_x", 1, 50)
        b.emit("position_set_y", 1, 50)
        b.emit("overlay_set_position", b.gvar("g_presentation_obj_2"), 1)
        b.emit("position_set_x", 1, 350)
        b.emit("position_set_y", 1, 560)
        b.emit("overlay_set_area_size", b.gvar("g_presentation_obj_2"), 1)
        b.emit("set_container_overlay", b.gvar("g_presentation_obj_2"))
        b.emit("assign", px, 0)
        b.emit("assign", py, 1840)
        b.emit("assign", s_no, 10)
        b.emit("try_for_range", uh, 0, 24)
        b.emit("try_for_range", uw, 0, 4)
        b.emit("create_mesh_overlay", reg(1), b.mesh("mesh_inv_slot"))
        b.emit("position_set_x", 1, 800)
        b.emit("position_set_y", 1, 800)
        b.emit("overlay_set_size", reg(1), 1)
        b.emit("position_set_x", 1, px)
        b.emit("position_set_y", 1, py)
        b.emit("overlay_set_position", reg(1), 1)
        b.emit("create_mesh_overlay", reg(1), b.mesh("mesh_mp_inventory_choose"))
        b.emit("position_set_x", 1, 640)
        b.emit("position_set_y", 1, 640)
        b.emit("overlay_set_size", reg(1), 1)
        b.emit("position_set_x", 1, px)
        b.emit("position_set_y", 1, py)
        b.emit("overlay_set_position", reg(1), 1)
        b.emit("troop_set_slot", t_a, s_no, reg(1))
        b.emit("troop_get_inventory_slot", ino, t_a, s_no)
        b.emit("try_begin")
        b.emit("gt", ino, -1)
        b.emit("create_mesh_overlay_with_item_id", reg(1), ino)
        b.emit("position_set_x", 1, 800)
        b.emit("position_set_y", 1, 800)
        b.emit("overlay_set_size", reg(1), 1)
        b.emit("store_add", ix, px, 40)
        b.emit("store_add", iy, py, 40)
        b.emit("position_set_x", 1, ix)
        b.emit("position_set_y", 1, iy)
        b.emit("overlay_set_position", reg(1), 1)
        b.emit("troop_set_slot", t_b, s_no, reg(1))
        b.emit("try_end")
        b.emit("val_add", px, 80)
        b.emit("val_add", s_no, 1)
        b.emit("try_end")
        b.emit("assign", px, 0)
        b.emit("val_sub", py, 80)
        b.emit("try_end")
        b.emit("set_container_overlay", -1)
        b.emit("create_text_overlay", reg(1), b.qstr("Equipments:_"), TF_VERTICAL_ALIGN_CENTER)
        b.emit("position_set_x", 1, 60)
        b.emit("position_set_y", 1, 635)
        b.emit("overlay_set_position", reg(1), 1)
        triggers.append((TI_ON_PRESENTATION_LOAD, b))

        # Trigger 2: ti_on_presentation_mouse_enter_leave
        bm = BlockBuilder(op_map, syms)
        obj, el, sn, ino, tobj = bm.loc("object"), bm.loc("enter_leave"), bm.loc("slot_no"), bm.loc("item_no"), bm.loc("target_obj")
        bm.emit("store_trigger_param_1", obj)
        bm.emit("store_trigger_param_2", el)
        bm.emit("try_begin")
        bm.emit("eq", el, 0)
        bm.emit("try_for_range", sn, 10, 106)
        bm.emit("troop_slot_eq", bm.trp("trp_temp_array_a"), sn, obj)
        bm.emit("troop_get_inventory_slot", ino, bm.trp("trp_temp_array_a"), sn)
        bm.emit("try_begin")
        bm.emit("gt", ino, -1)
        bm.emit("troop_get_slot", tobj, bm.trp("trp_temp_array_b"), sn)
        bm.emit("overlay_get_position", 0, tobj)
        bm.emit("show_item_details", ino, 0, 100)
        bm.emit("assign", bm.gvar("g_current_opened_item_details"), sn)
        bm.emit("try_end")
        bm.emit("try_end")
        bm.emit("else_try")
        bm.emit("try_for_range", sn, 10, 106)
        bm.emit("troop_slot_eq", bm.trp("trp_temp_array_a"), sn, obj)
        bm.emit("try_begin")
        bm.emit("eq", bm.gvar("g_current_opened_item_details"), sn)
        bm.emit("close_item_details")
        bm.emit("assign", bm.gvar("g_current_opened_item_details"), -1)
        bm.emit("try_end")
        bm.emit("try_end")
        bm.emit("try_end")
        triggers.append((TI_ON_PRESENTATION_MOUSE_ENTER_LEAVE, bm))

        # Trigger 3: ti_on_presentation_event_state_change
        be = BlockBuilder(op_map, syms)
        obj = be.loc("object")
        be.emit("store_trigger_param_1", obj)
        be.emit("try_begin")
        be.emit("eq", obj, be.gvar("g_presentation_obj_1"))
        be.emit("close_item_details")
        be.emit("try_begin")
        be.emit("eq", be.gvar("g_presentation_next_presentation"), be.prsnt("prsnt_faction_troop_tree"))
        be.emit("assign", be.gvar("g_presentation_next_presentation"), -1)
        be.emit("start_presentation", be.prsnt("prsnt_faction_troop_tree"))
        be.emit("else_try")
        be.emit("presentation_set_duration", 0)
        be.emit("try_end")
        be.emit("try_end")
        triggers.append((TI_ON_PRESENTATION_EVENT_STATE_CHANGE, be))

        # Trigger 4: ti_on_presentation_run
        br = BlockBuilder(op_map, syms)
        br.emit("try_begin")
        br.emit("this_or_next|key_clicked", KEY_ESCAPE)
        br.emit("key_clicked", KEY_RIGHT_MOUSE_BUTTON)
        br.emit("close_item_details")
        br.emit("try_begin")
        br.emit("eq", br.gvar("g_presentation_next_presentation"), br.prsnt("prsnt_faction_troop_tree"))
        br.emit("assign", br.gvar("g_presentation_next_presentation"), -1)
        br.emit("start_presentation", br.prsnt("prsnt_faction_troop_tree"))
        br.emit("else_try")
        br.emit("presentation_set_duration", 0)
        br.emit("try_end")
        br.emit("try_end")
        triggers.append((TI_ON_PRESENTATION_RUN, br))

    elif name == "prsnt_all_items":
        bg_mesh = 0
        itm_end = syms["items_end_idx"]

        # Trigger 1: ti_on_presentation_mouse_enter_leave
        bm = BlockBuilder(op_map, syms)
        obj, el, itm, tobj, sn = bm.loc("object"), bm.loc("enter_leave"), bm.loc("itm"), bm.loc("target_obj"), bm.loc("slot_no")
        t_a, t_b, t_c = bm.trp("trp_temp_array_a"), bm.trp("trp_temp_array_b"), bm.trp("trp_temp_array_c")
        bm.emit("store_trigger_param_1", obj)
        bm.emit("store_trigger_param_2", el)
        bm.emit("try_begin")
        bm.emit("eq", el, 0)
        bm.emit("try_begin")
        bm.emit("troop_slot_eq", t_a, 0, obj)
        bm.emit("troop_get_slot", itm, t_c, 0)
        bm.emit("gt", itm, 0)
        bm.emit("close_item_details")
        bm.emit("troop_get_slot", tobj, t_b, 0)
        bm.emit("overlay_get_position", 0, tobj)
        bm.emit("show_item_details_with_modifier", itm, bm.gvar("g_all_items_imod"), 0, 100)
        bm.emit("assign", bm.gvar("all_items_item_details_overlay"), 0)
        bm.emit("try_end")
        bm.emit("try_for_range", sn, 1, 57)
        bm.emit("troop_slot_eq", t_a, sn, obj)
        bm.emit("troop_get_slot", itm, t_c, sn)
        bm.emit("gt", itm, 0)
        bm.emit("close_item_details")
        bm.emit("troop_get_slot", tobj, t_b, sn)
        bm.emit("overlay_get_position", 0, tobj)
        bm.emit("show_item_details_with_modifier", itm, bm.gvar("g_all_items_imod"), 0, 100)
        bm.emit("assign", bm.gvar("all_items_item_details_overlay"), sn)
        bm.emit("try_end")
        bm.emit("else_try")
        bm.emit("try_begin")
        bm.emit("troop_slot_eq", t_a, 0, obj)
        bm.emit("eq", bm.gvar("all_items_item_details_overlay"), 0)
        bm.emit("close_item_details")
        bm.emit("assign", bm.gvar("all_items_item_details_overlay"), -1)
        bm.emit("try_end")
        bm.emit("try_for_range", sn, 1, 57)
        bm.emit("troop_slot_eq", t_a, sn, obj)
        bm.emit("eq", bm.gvar("all_items_item_details_overlay"), sn)
        bm.emit("close_item_details")
        bm.emit("assign", bm.gvar("all_items_item_details_overlay"), -1)
        bm.emit("try_end")
        bm.emit("try_end")
        triggers.append((TI_ON_PRESENTATION_MOUSE_ENTER_LEAVE, bm))

        # Trigger 2: ti_on_presentation_event_state_change
        be = BlockBuilder(op_map, syms)
        obj, val, unused, cslot, citm = be.loc("object"), be.loc("value"), be.loc("unused"), be.loc("clicked_slot"), be.loc("clicked_item")
        t_a, t_c, t_d = be.trp("trp_temp_array_a"), be.trp("trp_temp_array_c"), be.trp("trp_temp_array_d")
        be.emit("store_trigger_param_1", obj)
        be.emit("store_trigger_param_2", val)
        be.emit("set_fixed_point_multiplier", 1000)
        be.emit("try_begin")
        be.emit("eq", obj, be.gvar("all_items_type_selector"))
        be.emit("store_add", be.gvar("all_items_items_array"), be.trp("trp_cstm_items_horses"), val)
        be.emit("assign", be.gvar("g_all_items_imod"), 0)
        be.emit("assign", be.gvar("all_items_page_no"), 0)
        be.emit("assign", be.gvar("g_all_items_restart_item"), 0)
        be.emit("assign", be.gvar("g_last_sel_item"), -1)
        be.emit("close_item_details")
        be.emit("start_presentation", be.prsnt("prsnt_all_items"))
        be.emit("else_try")
        be.emit("eq", obj, be.gvar("all_items_page_selector"))
        be.emit("assign", be.gvar("all_items_page_no"), val)
        be.emit("assign", be.gvar("g_all_items_restart_item"), 0)
        be.emit("assign", be.gvar("g_last_sel_item"), -1)
        be.emit("close_item_details")
        be.emit("start_presentation", be.prsnt("prsnt_all_items"))
        be.emit("else_try")
        be.emit("eq", obj, be.gvar("all_items_quality_selector"))
        be.emit("try_begin")
        be.emit("lt", val, be.gvar("g_modifier_count"))
        be.emit("troop_get_slot", be.gvar("g_all_items_imod"), t_d, val)
        be.emit("try_end")
        be.emit("else_try")
        be.emit("eq", obj, be.gvar("g_all_items_qty_input"))
        be.emit("val_max", val, 1)
        be.emit("assign", be.gvar("g_all_items_qty"), val)
        be.emit("else_try")
        be.emit("eq", obj, be.gvar("g_all_items_get_button"))
        if gate_get_cheat:
            be.emit("ge", be.gvar("cheat_mode"), 1)
        be.emit("gt", be.gvar("g_last_sel_item"), 0)
        be.emit("val_max", be.gvar("g_all_items_qty"), 1)
        be.emit("try_for_range", unused, 0, be.gvar("g_all_items_qty"))
        be.emit("troop_add_item", be.trp("trp_player"), be.gvar("g_last_sel_item"), be.gvar("g_all_items_imod"))
        be.emit("try_end")
        be.emit("assign", reg(0), be.gvar("g_all_items_qty"))
        be.emit("str_store_item_name", 1, be.gvar("g_last_sel_item"))
        be.emit("display_message", be.qstr("Added_{reg0}x_{s1}_to_inventory."))
        be.emit("else_try")
        be.emit("eq", obj, be.gvar("all_items_done_button"))
        be.emit("assign", be.gvar("g_all_items_restart_item"), 0)
        be.emit("close_item_details")
        be.emit("presentation_set_duration", 0)
        be.emit("else_try")
        be.emit("assign", cslot, 0)
        be.emit("try_for_range", unused, 1, 57)
        be.emit("troop_slot_eq", t_a, unused, obj)
        be.emit("assign", cslot, unused)
        be.emit("try_end")
        be.emit("gt", cslot, 0)
        be.emit("troop_get_slot", citm, t_c, cslot)
        be.emit("gt", citm, 0)
        be.emit("assign", be.gvar("g_last_sel_item"), citm)
        be.emit("assign", be.gvar("g_all_items_restart_item"), citm)
        be.emit("close_item_details")
        be.emit("start_presentation", be.prsnt("prsnt_all_items"))
        be.emit("try_end")
        triggers.append((TI_ON_PRESENTATION_EVENT_STATE_CHANGE, be))

        # Trigger 3: ti_on_presentation_load
        bl = BlockBuilder(op_map, syms)
        t_a, t_b, t_c, t_d = bl.trp("trp_temp_array_a"), bl.trp("trp_temp_array_b"), bl.trp("trp_temp_array_c"), bl.trp("trp_temp_array_d")
        sel_i, clr, num_i, num_p, pg = bl.loc("sel_item"), bl.loc("clr"), bl.loc("num_items"), bl.loc("num_pages"), bl.loc("pg")
        pcnt, i_v, off, idx, rows, rem, sp, first_i, top_y, cx, cy, itm, px, py = (
            bl.loc("page_count"), bl.loc("i"), bl.loc("offset"), bl.loc("idx"),
            bl.loc("rows"), bl.loc("rem"), bl.loc("slot_ptr"), bl.loc("first_item"),
            bl.loc("top_y"), bl.loc("cur_x"), bl.loc("cur_y"), bl.loc("itm"),
            bl.loc("cx"), bl.loc("cy"),
        )
        p_itm, m_cnt, m_itm, imod, str_id = bl.loc("preview_item"), bl.loc("mod_cnt"), bl.loc("mod_item"), bl.loc("imod"), bl.loc("str_id")

        bl.emit("presentation_set_duration", 999999)
        bl.emit("set_fixed_point_multiplier", 1000)
        bl.emit("try_begin")
        bl.emit("this_or_next|eq", bl.gvar("g_lab_items_inited"), 0)
        bl.emit("this_or_next|neq", bl.gvar("g_lab_items_count"), itm_end)
        bl.emit("troop_slot_eq", bl.trp("trp_cstm_items_horses"), 0, 0)
        bl.emit("call_script", bl.scr("cstm_setup_item_arrays"))
        bl.emit("assign", bl.gvar("g_lab_items_count"), itm_end)
        bl.emit("try_end")
        bl.emit("try_begin")
        bl.emit("neg|is_between", bl.gvar("all_items_items_array"), bl.trp("trp_cstm_items_horses"), bl.trp("trp_cstm_items_arrays_end"))
        bl.emit("assign", bl.gvar("all_items_items_array"), bl.trp("trp_cstm_items_horses"))
        bl.emit("assign", bl.gvar("all_items_page_no"), 0)
        bl.emit("try_end")
        bl.emit("assign", bl.gvar("all_items_item_details_overlay"), -1)
        bl.emit("assign", bl.gvar("all_items_quality_selector"), -1)
        bl.emit("val_max", bl.gvar("g_all_items_qty"), 1)
        bl.emit("try_begin")
        bl.emit("gt", bl.gvar("g_all_items_restart_item"), 0)
        bl.emit("assign", sel_i, bl.gvar("g_all_items_restart_item"))
        bl.emit("assign", bl.gvar("g_last_sel_item"), sel_i)
        bl.emit("else_try")
        bl.emit("assign", bl.gvar("g_last_sel_item"), -1)
        bl.emit("assign", sel_i, 0)
        bl.emit("try_end")
        bl.emit("try_for_range", clr, 0, 64)
        bl.emit("troop_set_slot", t_a, clr, -1)
        bl.emit("troop_set_slot", t_b, clr, 0)
        bl.emit("troop_set_slot", t_c, clr, 0)
        bl.emit("try_end")
        note_bg_mesh = "mesh_note_window" if "mesh_note_window" in syms["meshes"] else "mesh_load_window"
        bl.emit("create_mesh_overlay", reg(1), bl.mesh(note_bg_mesh))
        bl.emit("position_set_x", 1, 0)
        bl.emit("position_set_y", 1, 0)
        bl.emit("overlay_set_position", reg(1), 1)

        # Page selector
        bl.emit("create_combo_label_overlay", bl.gvar("all_items_page_selector"))
        bl.emit("position_set_x", 1, 500)
        bl.emit("position_set_y", 1, 670)
        bl.emit("overlay_set_position", bl.gvar("all_items_page_selector"), 1)
        bl.emit("troop_get_slot", num_i, bl.gvar("all_items_items_array"), 0)
        bl.emit("store_add", num_p, num_i, 55)
        bl.emit("val_div", num_p, 56)
        bl.emit("val_max", num_p, 1)
        bl.emit("val_clamp", bl.gvar("all_items_page_no"), 0, num_p)
        bl.emit("try_for_range", pg, 0, num_p)
        bl.emit("store_add", reg(0), pg, 1)
        bl.emit("assign", reg(1), num_p)
        bl.emit("str_store_string", 0, bl.qstr("Page_{reg0}_/_{reg1}"))
        bl.emit("overlay_add_item", bl.gvar("all_items_page_selector"), 0)
        bl.emit("try_end")
        bl.emit("overlay_set_val", bl.gvar("all_items_page_selector"), bl.gvar("all_items_page_no"))

        # Scrollable 8x7 item grid
        bl.emit("str_clear", 0)
        bl.emit("create_text_overlay", bl.gvar("all_items_container"), 0, TF_SCROLLABLE)
        bl.emit("position_set_x", 1, 20)
        bl.emit("position_set_y", 1, 100)
        bl.emit("overlay_set_position", bl.gvar("all_items_container"), 1)
        bl.emit("position_set_x", 1, 640)
        bl.emit("position_set_y", 1, 560)
        bl.emit("overlay_set_area_size", bl.gvar("all_items_container"), 1)
        bl.emit("set_container_overlay", bl.gvar("all_items_container"))
        bl.emit("assign", pcnt, 0)
        bl.emit("try_for_range", i_v, 0, 56)
        bl.emit("store_mul", off, bl.gvar("all_items_page_no"), 56)
        bl.emit("store_add", idx, i_v, off)
        bl.emit("call_script", bl.scr("cstm_get_item_from_array"), bl.gvar("all_items_items_array"), idx)
        bl.emit("gt", reg(0), 0)
        bl.emit("val_add", pcnt, 1)
        bl.emit("try_end")
        bl.emit("val_max", pcnt, 1)
        bl.emit("store_div", rows, pcnt, 8)
        bl.emit("store_mod", rem, pcnt, 8)
        bl.emit("val_min", rem, 1)
        bl.emit("val_add", rows, rem)
        bl.emit("assign", sp, 1)
        bl.emit("assign", first_i, 0)
        bl.emit("store_mul", top_y, rows, 80)
        bl.emit("val_sub", top_y, 80)
        bl.emit("assign", cx, 0)
        bl.emit("assign", cy, top_y)
        bl.emit("try_for_range", i_v, 0, 56)
        bl.emit("store_mul", off, bl.gvar("all_items_page_no"), 56)
        bl.emit("store_add", idx, i_v, off)
        bl.emit("call_script", bl.scr("cstm_get_item_from_array"), bl.gvar("all_items_items_array"), idx)
        bl.emit("assign", itm, reg(0))
        bl.emit("try_begin")
        bl.emit("eq", first_i, 0)
        bl.emit("assign", first_i, itm)
        bl.emit("try_end")
        bl.emit("create_image_button_overlay", reg(1), bl.mesh("mesh_mp_inventory_choose"), bl.mesh("mesh_mp_inventory_choose"))
        bl.emit("position_set_x", 1, 640)
        bl.emit("position_set_y", 1, 640)
        bl.emit("overlay_set_size", reg(1), 1)
        bl.emit("position_set_x", 1, cx)
        bl.emit("position_set_y", 1, cy)
        bl.emit("overlay_set_position", reg(1), 1)
        bl.emit("troop_set_slot", t_a, sp, reg(1))
        bl.emit("try_begin")
        bl.emit("gt", itm, 0)
        bl.emit("create_mesh_overlay_with_item_id", reg(1), itm)
        bl.emit("position_set_x", 1, 800)
        bl.emit("position_set_y", 1, 800)
        bl.emit("overlay_set_size", reg(1), 1)
        bl.emit("store_add", px, cx, 40)
        bl.emit("store_add", py, cy, 40)
        bl.emit("position_set_x", 1, px)
        bl.emit("position_set_y", 1, py)
        bl.emit("overlay_set_position", reg(1), 1)
        bl.emit("try_end")
        bl.emit("troop_set_slot", t_b, sp, reg(1))
        bl.emit("troop_set_slot", t_c, sp, itm)
        bl.emit("val_add", cx, 80)
        bl.emit("val_add", sp, 1)
        bl.emit("try_begin")
        bl.emit("ge", cx, 640)
        bl.emit("assign", cx, 0)
        bl.emit("val_sub", cy, 80)
        bl.emit("try_end")
        bl.emit("try_end")
        bl.emit("set_container_overlay", -1)

        # Type selector
        bl.emit("create_combo_button_overlay", bl.gvar("all_items_type_selector"))
        bl.emit("position_set_x", 1, 850)
        bl.emit("position_set_y", 1, 820)
        bl.emit("overlay_set_size", bl.gvar("all_items_type_selector"), 1)
        bl.emit("position_set_x", 1, 190)
        bl.emit("position_set_y", 1, 670)
        bl.emit("overlay_set_position", bl.gvar("all_items_type_selector"), 1)

        # Preview box
        bl.emit("create_text_overlay", reg(1), bl.qstr("Preview:_"), TF_VERTICAL_ALIGN_CENTER)
        bl.emit("position_set_x", 1, 720)
        bl.emit("position_set_y", 1, 600)
        bl.emit("overlay_set_position", reg(1), 1)
        bl.emit("create_image_button_overlay", reg(1), bl.mesh("mesh_mp_inventory_choose"), bl.mesh("mesh_mp_inventory_choose"))
        bl.emit("position_set_x", 1, 2240)
        bl.emit("position_set_y", 1, 2240)
        bl.emit("overlay_set_size", reg(1), 1)
        bl.emit("position_set_x", 1, 690)
        bl.emit("position_set_y", 1, 305)
        bl.emit("overlay_set_position", reg(1), 1)
        bl.emit("try_begin")
        bl.emit("gt", sel_i, 0)
        bl.emit("assign", p_itm, sel_i)
        bl.emit("else_try")
        bl.emit("assign", p_itm, 0)
        bl.emit("try_end")
        bl.emit("create_mesh_overlay_with_item_id", reg(1), p_itm)
        bl.emit("position_set_x", 1, 2800)
        bl.emit("position_set_y", 1, 2800)
        bl.emit("overlay_set_size", reg(1), 1)
        bl.emit("position_set_x", 1, 830)
        bl.emit("position_set_y", 1, 445)
        bl.emit("overlay_set_position", reg(1), 1)
        bl.emit("troop_set_slot", t_a, 0, reg(1))
        bl.emit("troop_set_slot", t_b, 0, reg(1))
        bl.emit("troop_set_slot", t_c, 0, p_itm)

        # Quality / Modifier selector
        bl.emit("create_combo_button_overlay", bl.gvar("all_items_quality_selector"))
        bl.emit("position_set_x", 1, 830)
        bl.emit("position_set_y", 1, 260)
        bl.emit("overlay_set_position", bl.gvar("all_items_quality_selector"), 1)
        bl.emit("overlay_add_item", bl.gvar("all_items_quality_selector"), bl.qstr("Plain"))
        bl.emit("troop_set_slot", t_d, 0, 0)
        bl.emit("assign", m_cnt, 1)
        bl.emit("try_begin")
        bl.emit("gt", sel_i, 0)
        bl.emit("assign", m_itm, sel_i)
        bl.emit("else_try")
        bl.emit("assign", m_itm, first_i)
        bl.emit("try_end")
        bl.emit("try_for_range", imod, 1, 43)
        bl.emit("gt", m_itm, 0)
        bl.emit("call_script", bl.scr("item_has_modifier"), m_itm, imod)
        bl.emit("eq", reg(0), 1)
        bl.emit("store_add", str_id, bl.s_id("str_cstm_imod_string_plain"), imod)
        bl.emit("overlay_add_item", bl.gvar("all_items_quality_selector"), str_id)
        bl.emit("troop_set_slot", t_d, m_cnt, imod)
        bl.emit("val_add", m_cnt, 1)
        bl.emit("try_end")
        bl.emit("assign", bl.gvar("g_modifier_count"), m_cnt)
        bl.emit("assign", bl.gvar("g_all_items_imod"), 0)
        bl.emit("assign", bl.gvar("g_all_items_restart_item"), 0)

        # Quantity + Get button (cheat-mode gated by default)
        if gate_get_cheat:
            bl.emit("try_begin")
            bl.emit("ge", bl.gvar("cheat_mode"), 1)
        bl.emit("create_text_overlay", reg(1), bl.qstr("Quantity:"), TF_VERTICAL_ALIGN_CENTER)
        bl.emit("position_set_x", 1, 720)
        bl.emit("position_set_y", 1, 210)
        bl.emit("overlay_set_position", reg(1), 1)
        bl.emit("create_number_box_overlay", bl.gvar("g_all_items_qty_input"), 1, 99)
        bl.emit("position_set_x", 1, 830)
        bl.emit("position_set_y", 1, 210)
        bl.emit("overlay_set_position", bl.gvar("g_all_items_qty_input"), 1)
        bl.emit("position_set_x", 1, 200)
        bl.emit("position_set_y", 1, 50)
        bl.emit("overlay_set_area_size", bl.gvar("g_all_items_qty_input"), 1)
        bl.emit("overlay_set_val", bl.gvar("g_all_items_qty_input"), bl.gvar("g_all_items_qty"))
        bl.emit("create_game_button_overlay", bl.gvar("g_all_items_get_button"), b_get := bl.qstr("Get"))
        bl.emit("position_set_x", 1, 830)
        bl.emit("position_set_y", 1, 140)
        bl.emit("overlay_set_position", bl.gvar("g_all_items_get_button"), 1)
        if gate_get_cheat:
            bl.emit("try_end")

        # Done button
        bl.emit("create_game_button_overlay", bl.gvar("all_items_done_button"), bl.qstr("Done"))
        bl.emit("position_set_x", 1, 830)
        bl.emit("position_set_y", 1, 80)
        bl.emit("overlay_set_position", bl.gvar("all_items_done_button"), 1)

        # 19 category labels (exact order matching ITP_TYPES)
        cat_labels = [
            "Horses", "One_Handed_Weapons", "Two_Handed_Weapons", "Polearms",
            "Arrows", "Bolts", "Shields", "Bows", "Crossbows", "Throwing_Weapons",
            "Trade_Goods", "Caps_and_Helmets", "Body_Armour", "Boots_and_Greaves",
            "Gloves_and_Gauntlets", "Pistols", "Muskets_/_Rifles",
            "Bullets_&_Cartridges", "Books_&_Tomes",
        ]
        for cl in cat_labels:
            bl.emit("str_store_string", 0, bl.qstr(cl))
            bl.emit("overlay_add_item", bl.gvar("all_items_type_selector"), 0)
        bl.emit("store_sub", reg(0), bl.gvar("all_items_items_array"), bl.trp("trp_cstm_items_horses"))
        bl.emit("overlay_set_val", bl.gvar("all_items_type_selector"), reg(0))
        triggers.append((TI_ON_PRESENTATION_LOAD, bl))

        # Trigger 4: ti_on_presentation_run
        br = BlockBuilder(op_map, syms)
        br.emit("try_begin")
        br.emit("this_or_next|key_clicked", KEY_ESCAPE)
        br.emit("key_clicked", KEY_RIGHT_MOUSE_BUTTON)
        br.emit("assign", br.gvar("g_all_items_restart_item"), 0)
        br.emit("close_item_details")
        br.emit("presentation_set_duration", 0)
        br.emit("try_end")
        triggers.append((TI_ON_PRESENTATION_RUN, br))
    else:
        raise ValueError(f"Unhandled presentation: {name}")

    out = [f"{name} 0 {bg_mesh} {len(triggers)}"]
    for t_val, blk in triggers:
        out.append(f"{t_val:.6f} {blk.encode().strip()}")
    out.append("")
    return out


# ---------------------------------------------------------------------------
# Phase 8 Step 5: Inject menu options into `menu_reports`
# ---------------------------------------------------------------------------
def inject_report_menu_options(menus_path: Path, op_map: dict[str, int], pres_map: dict[str, int]) -> int:
    lines = menus_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    start_op = op_map["start_presentation"]

    # Locate menu_reports line
    rep_i = next((i for i, l in enumerate(lines) if l.startswith("menu_reports ")), -1)
    if rep_i < 0:
        raise RuntimeError("menu_reports not found in menus.txt")

    # Standard Warband menus.txt: line rep_i is header ending with opt_cnt, line rep_i+1 is mno_ list
    toks = lines[rep_i].split()
    mno_pos = next((k for k, t in enumerate(toks) if t.startswith("mno_")), -1)
    if mno_pos >= 1:
        # Single-line fallback
        opt_cnt = int(toks[mno_pos - 1])
        opt_line_i = rep_i
        joined = lines[rep_i]
    elif rep_i + 1 < len(lines) and lines[rep_i + 1].lstrip().startswith("mno_"):
        opt_cnt = int(toks[-1])
        opt_line_i = rep_i + 1
        joined = lines[opt_line_i]
    else:
        raise RuntimeError("Could not locate mno_ list inside menu_reports")

    # Idempotency + self-repair of stale presentation indices (e.g. off-by-1 bug)
    want_tree_tag = str(tag(TAG_PRESENTATION, pres_map["prsnt_faction_troop_tree"]))
    want_items_tag = str(tag(TAG_PRESENTATION, pres_map["prsnt_all_items"]))
    repaired = False
    for mno_name, want_tag in (
        ("mno_view_faction_troop_tree", want_tree_tag),
        ("mno_view_all_items_viewer", want_items_tag),
    ):
        pat_fix = re.compile(rf"({re.escape(mno_name)}\s+0\s+\S+\s+1\s+{start_op}\s+1\s+)(\d+)")
        new_joined, nsub = pat_fix.subn(
            lambda m: m.group(1) + want_tag if m.group(2) != want_tag else m.group(0),
            joined,
        )
        if new_joined != joined:
            joined = new_joined
            repaired = True

    to_insert: list[str] = []
    if "mno_view_faction_troop_tree " not in joined:
        to_insert.append(
            f" mno_view_faction_troop_tree  0  View_Faction_Troop_Tree.  1 {start_op} 1 {want_tree_tag}  . "
        )
    if "mno_view_all_items_viewer " not in joined:
        to_insert.append(
            f" mno_view_all_items_viewer  0  View_All_Items.  1 {start_op} 1 {want_items_tag}  . "
        )
    if not to_insert:
        if repaired:
            lines[opt_line_i] = joined
            menus_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return 0

    new_cnt = opt_cnt + len(to_insert)
    if opt_line_i == rep_i:
        pat = re.compile(r"\b(\d+)(\s+mno_)")
        m = pat.search(lines[rep_i])
        assert m, "Could not match option count before mno_"
        lines[rep_i] = lines[rep_i][:m.start(1)] + str(new_cnt) + lines[rep_i][m.end(1):]
    else:
        lines[rep_i] = re.sub(r"\d+\s*$", str(new_cnt), lines[rep_i])

    opt_line = lines[opt_line_i]
    if "mno_resume_travelling" in opt_line:
        idx_res = opt_line.find(" mno_resume_travelling ")
        if idx_res < 0:
            idx_res = opt_line.find("mno_resume_travelling ")
        lines[opt_line_i] = opt_line[:idx_res] + "".join(to_insert) + opt_line[idx_res:]
    else:
        lines[opt_line_i] = opt_line.rstrip() + "".join(to_insert)

    menus_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(to_insert)


def update_game_menus_csv(csv_path: Path) -> int:
    if not csv_path.is_file():
        return 0
    lines = csv_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    entries = {
        "mno_view_faction_troop_tree": "查 看 阵 营 兵 种 树 ",
        "mno_view_all_items_viewer": "查 看 全 装 备 图 鉴 ",
    }
    existing = {l.split("|", 1)[0].strip() for l in lines if "|" in l}
    added = 0
    for k, v in entries.items():
        if k not in existing:
            lines.append(f"{k}|{v}")
            added += 1
    if added:
        csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return added


# ---------------------------------------------------------------------------
# Strict post-patch validator
# ---------------------------------------------------------------------------
def verify_presentations_stream(path: Path) -> tuple[int, int]:
    toks = path.read_text(encoding="utf-8-sig", errors="replace").split()
    idx = 0
    assert toks[idx:idx + 3] == ["presentationsfile", "version", "1"], "Bad presentations header"
    idx += 3
    n_p = int(toks[idx]); idx += 1
    for pi in range(n_p):
        name = toks[idx]; idx += 1
        int(toks[idx]); idx += 1
        int(toks[idx]); idx += 1
        n_t = int(toks[idx]); idx += 1
        for ti in range(n_t):
            float(toks[idx]); idx += 1
            n_s = int(toks[idx]); idx += 1
            for si in range(n_s):
                int(toks[idx]); idx += 1
                nop = int(toks[idx]); idx += 1
                assert 0 <= nop <= 16, f"Bad nop={nop} at prsnt[{pi}]={name} trig={ti} stmt={si}"
                idx += nop
    assert idx == len(toks), f"presentations.txt consumed {idx}/{len(toks)} tokens"
    return n_p, idx


def apply_phase8(target_dir: Path, gate_get_cheat: bool = True, backup_dir: Path | None = None) -> dict[str, Any]:
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Target module dir not found: {target_dir}")

    if backup_dir is not None:
        backup_dir.mkdir(parents=True, exist_ok=True)
        for fn in (
            "troops.txt", "strings.txt", "quick_strings.txt", "variables.txt",
            "variable_uses.txt", "scripts.txt", "presentations.txt", "menus.txt",
        ):
            src = target_dir / fn
            dst = backup_dir / fn
            if src.is_file() and not dst.exists():
                shutil.copy2(src, dst)

    op_map = load_op_map()

    # 1. Dummy troops
    troop_ids, added_troops = ensure_dummy_troops(target_dir / "troops.txt")
    troop_map = {t: i for i, t in enumerate(troop_ids)}

    # 2. Strings
    str_map, added_strings = ensure_strings(target_dir / "strings.txt")

    # 3. Variables
    var_p, uses_p = target_dir / "variables.txt", target_dir / "variable_uses.txt"
    vars_list, uses_list, var_map = load_variables(var_p, uses_p)
    added_vars = 0
    for gv in NEW_GLOBALS:
        if gv not in var_map:
            var_map[gv] = len(vars_list)
            vars_list.append(gv)
            uses_list.append("0")
            added_vars += 1
    if added_vars:
        var_p.write_text("\n".join(vars_list) + "\n", encoding="utf-8")
        uses_p.write_text("\n".join(uses_list) + "\n", encoding="utf-8")

    # 4. Quick strings (on-demand registrar preserving existing BloodWB indices 0..574)
    qs_p = target_dir / "quick_strings.txt"
    qs_entries, qs_map = load_quick_strings(qs_p)
    added_qstrs = 0

    def ensure_qstr(text: str) -> int:
        nonlocal added_qstrs
        norm = text.replace(" ", "_")
        slug = re.sub(r"[^A-Za-z0-9_{}:/?&._-]+", "_", norm)[:28].strip("_") or "str"
        base_key = f"qstr_p8_{slug}"
        # Check if exact text already registered under p8 key
        for k, idx in qs_map.items():
            if k.startswith("qstr_p8_") and qs_entries[idx].split(None, 1)[1] == norm:
                return idx
        key = base_key
        n = 1
        while key in qs_map:
            n += 1
            key = f"{base_key}_{n}"
        idx = len(qs_entries)
        qs_entries.append(f"{key} {norm}")
        qs_map[key] = idx
        added_qstrs += 1
        return idx

    # 5. Load remaining symbol tables
    item_ids = load_item_ids(target_dir / "item_kinds1.txt")
    item_map = {it: i for i, it in enumerate(item_ids)}
    items_end_idx = item_map.get("itm_items_end", len(item_ids) - 1)
    fac_ids = load_faction_ids(target_dir / "factions.txt")
    fac_map = {f: i for i, f in enumerate(fac_ids)}
    mesh_ids = load_simple_count_ids(target_dir / "meshes.txt", "mesh_", 1)
    mesh_map = {m: i for i, m in enumerate(mesh_ids)}
    tab_ids = load_simple_count_ids(target_dir / "tableau_materials.txt", "tab_", 2)
    tab_map = {t: i for i, t in enumerate(tab_ids)}

    # Ensure script & presentation IDs exist in map before emitting cross-calls
    # IMPORTANT: always advance from len(list), NEVER len(dict), because upstream
    # BloodWB tables may contain duplicate keys (e.g. prsnt_game_multiplayer_admin_panel).
    scr_p = target_dir / "scripts.txt"
    scr_ids = load_script_ids(scr_p)
    scr_map = {s: i for i, s in enumerate(scr_ids)}
    scripts_to_add = [s for s in SCRIPT_NAMES if s not in scr_map]
    next_scr_idx = len(scr_ids)
    for s in scripts_to_add:
        scr_map[s] = next_scr_idx
        next_scr_idx += 1

    pres_p = target_dir / "presentations.txt"
    pres_ids = load_presentation_ids(pres_p)
    pres_map = {p: i for i, p in enumerate(pres_ids)}
    pres_to_add = [p for p in PRES_NAMES if p not in pres_map]
    next_pres_idx = len(pres_ids)
    for p in pres_to_add:
        pres_map[p] = next_pres_idx
        next_pres_idx += 1

    syms = {
        "vars": var_map,
        "strings": str_map,
        "items": item_map,
        "items_end_idx": items_end_idx,
        "troops": troop_map,
        "factions": fac_map,
        "meshes": mesh_map,
        "tableaus": tab_map,
        "scripts": scr_map,
        "presentations": pres_map,
        "ensure_qstr": ensure_qstr,
        "neutral_roots": detect_neutral_roots(troop_map),
    }

    # 6. Append scripts
    if scripts_to_add:
        s_lines = scr_p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        while s_lines and not s_lines[-1].strip():
            s_lines.pop()
        decl_s = int(s_lines[1].strip())
        assert decl_s == len(scr_ids), f"scripts.txt declared={decl_s} != parsed={len(scr_ids)}"
        s_lines[1] = str(decl_s + len(scripts_to_add))
        for sname in scripts_to_add:
            body = build_script_body(sname, op_map, syms)
            s_lines.append(f"{sname} -1")
            s_lines.append(body)
        scr_p.write_text("\n".join(s_lines) + "\n", encoding="utf-8")

    # 7. Append or rebuild the 3 Phase 8 presentations in-place (keeps indices exact & self-heals)
    p_lines = pres_p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    while p_lines and not p_lines[-1].strip():
        p_lines.pop()
    decl_p = int(p_lines[1].strip())
    assert decl_p == len(pres_ids), f"presentations.txt declared={decl_p} != parsed={len(pres_ids)}"
    if pres_to_add:
        p_lines[1] = str(decl_p + len(pres_to_add))
        p_lines.append("")
        for pname in pres_to_add:
            p_lines.extend(build_presentation_entry(pname, op_map, syms, gate_get_cheat))
        pres_p.write_text("\n".join(p_lines) + "\n", encoding="utf-8")
    else:
        # Strip existing Phase 8 tail presentations and re-emit with verified pres_map indices
        first_p8_line = next(
            (i for i, l in enumerate(p_lines) if l.strip().startswith(f"{PRES_NAMES[0]} ")),
            -1,
        )
        if first_p8_line > 2 and pres_ids[-len(PRES_NAMES):] == PRES_NAMES:
            base_lines = p_lines[:first_p8_line]
            while base_lines and not base_lines[-1].strip():
                base_lines.pop()
            base_lines.append("")
            for pname in PRES_NAMES:
                base_lines.extend(build_presentation_entry(pname, op_map, syms, gate_get_cheat))
            pres_p.write_text("\n".join(base_lines) + "\n", encoding="utf-8")

    # 8. Flush quick_strings.txt
    if added_qstrs:
        qs_p.write_text(f"{len(qs_entries)}\n" + "\n".join(qs_entries) + "\n", encoding="utf-8")

    # 9. Patch menu_reports + Chinese game_menus.csv
    added_menu_opts = inject_report_menu_options(target_dir / "menus.txt", op_map, pres_map)
    zh_cns = update_game_menus_csv(target_dir / "languages" / "cn_s" / "game_menus.csv")
    zh_ctw = update_game_menus_csv(target_dir / "languages" / "cns" / "game_menus.csv")

    # 10. Verify outputs strictly
    n_p, n_ptoks = verify_presentations_stream(pres_p)
    status_a, res_a = check_A(candidate_path=str(scr_p), output_dir=str(PROJECT_ROOT / "verification_results"))
    assert status_a == "PASS", f"check_A FAILED: {res_a}"

    return {
        "status": "PASS",
        "target_dir": str(target_dir),
        "gate_get_cheat": gate_get_cheat,
        "added": {
            "troops": added_troops,
            "strings": added_strings,
            "variables": added_vars,
            "quick_strings": added_qstrs,
            "scripts": len(scripts_to_add),
            "presentations": len(pres_to_add),
            "menu_options": added_menu_opts,
            "zh_cn_s": zh_cns,
            "zh_cns": zh_ctw,
        },
        "totals": {
            "troops": len(troop_ids),
            "items_end_idx": items_end_idx,
            "scripts": len(scr_map),
            "presentations": n_p,
            "presentation_tokens": n_ptoks,
            "quick_strings": len(qs_entries),
            "variables": len(vars_list),
        },
        "neutral_roots": syms["neutral_roots"],
        "check_A": status_a,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Port SnS_remake troop tree & all-items viewers into RTW_Unified")
    ap.add_argument("--target-dir", type=Path, default=PROJECT_ROOT / "build" / "RTW_Unified")
    ap.add_argument("--sync-live", type=Path, default=None, help="Optional live Modules/RTW_Unified dir to copy updated files to")
    ap.add_argument("--unlocked-get", action="store_true", help="Allow Get button in All Items viewer even without $cheat_mode")
    ap.add_argument("--no-backup", action="store_true", help="Skip creating build/_phase8_backup")
    args = ap.parse_args()

    backup_dir = None if args.no_backup else PROJECT_ROOT / "build" / "_phase8_backup"
    rep = apply_phase8(args.target_dir, gate_get_cheat=not args.unlocked_get, backup_dir=backup_dir)

    report_path = PROJECT_ROOT / "docs" / "phase8_sns_viewers_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Sync to live module directory if specified or auto-detected
    sync_targets = [args.sync_live] if args.sync_live else DEFAULT_LIVE_CANDIDATES
    synced_files = (
        "troops.txt", "strings.txt", "quick_strings.txt", "variables.txt",
        "variable_uses.txt", "scripts.txt", "presentations.txt", "menus.txt",
        "languages/cn_s/game_menus.csv", "languages/cns/game_menus.csv",
    )
    for st in sync_targets:
        if st and st.is_dir() and st.resolve() != args.target_dir.resolve():
            for rel in synced_files:
                src = args.target_dir / rel
                dst = st / rel
                if src.is_file():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
            print(f"SYNCED -> {st}")
            break

    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
