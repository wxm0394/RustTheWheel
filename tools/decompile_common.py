#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shared symbol-table loader and statement-block decompiler for Route B
(RustTheWheel 1.011 TXT -> Warband 1.174 Module System Python source).

Key guarantees:
  * Builds exact index -> identifier tables from RTW original TXT files.
  * Guards against duplicate identifiers (falls back to tagged integer so
    Warband's case-insensitive find_object never resolves to the wrong index).
  * Translates 1.011 -> 1.174 shifted opcodes (713->714, 715->716, 716->717)
    in a single non-chained pass while preserving neg / this_or_next modifiers.
  * Decodes 64-bit tagged operands (regN, $global, :local, str_*, itm_*, trp_*,
    fac_*, qst_*, pt_*, p_*, scn_*, mt_*, mnu_*, script_*, psys_*, spr_*, snd_*,
    icon_*, skl_*, mesh_*, prsnt_*, @quick_string, track_*, tableau_*, anim_*).
  * Verifies local-variable LHS registration order per statement block so
    process_operations.py never shifts local variable indices.
"""

import ast
import os
import re
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

try:
    from tools.opcode_common import (
        ExpressionEvaluator,
        MODIFIER_MASK,
        NEG_FLAG,
        THIS_OR_NEXT_FLAG,
        extract_base_opcode,
        load_changed_mappings,
        load_known_opcodes,
        parse_statement_block,
        resolve_header_operations_path,
    )
except ImportError:
    from opcode_common import (
        ExpressionEvaluator,
        MODIFIER_MASK,
        NEG_FLAG,
        THIS_OR_NEXT_FLAG,
        extract_base_opcode,
        load_changed_mappings,
        load_known_opcodes,
        parse_statement_block,
        resolve_header_operations_path,
    )

# Exact Warband 1.174 header_common.py tag constants
OP_NUM_VALUE_BITS = 56
OP_VALUE_MASK = (1 << OP_NUM_VALUE_BITS) - 1

TAG_REGISTER = 1
TAG_VARIABLE = 2
TAG_STRING = 3
TAG_ITEM = 4
TAG_TROOP = 5
TAG_FACTION = 6
TAG_QUEST = 7
TAG_PARTY_TPL = 8
TAG_PARTY = 9
TAG_SCENE = 10
TAG_MISSION_TPL = 11
TAG_MENU = 12
TAG_SCRIPT = 13
TAG_PARTICLE_SYS = 14
TAG_SCENE_PROP = 15
TAG_SOUND = 16
TAG_LOCAL_VARIABLE = 17
TAG_MAP_ICON = 18
TAG_SKILL = 19
TAG_MESH = 20
TAG_PRESENTATION = 21
TAG_QUICK_STRING = 22
TAG_TRACK = 23
TAG_TABLEAU = 24
TAG_ANIMATION = 25

TAG_TO_TABLE_AND_PREFIX = {
    TAG_STRING: ("strings", "str_"),
    TAG_ITEM: ("items", "itm_"),
    TAG_TROOP: ("troops", "trp_"),
    TAG_FACTION: ("factions", "fac_"),
    TAG_QUEST: ("quests", "qst_"),
    TAG_PARTY_TPL: ("party_templates", "pt_"),
    TAG_PARTY: ("parties", "p_"),
    TAG_SCENE: ("scenes", "scn_"),
    TAG_MISSION_TPL: ("mission_templates", "mt_"),
    TAG_MENU: ("menus", "mnu_"),
    TAG_SCRIPT: ("scripts", "script_"),
    TAG_PARTICLE_SYS: ("particle_systems", "psys_"),
    TAG_SCENE_PROP: ("scene_props", "spr_"),
    TAG_SOUND: ("sounds", "snd_"),
    TAG_MAP_ICON: ("map_icons", "icon_"),
    TAG_SKILL: ("skills", "skl_"),
    TAG_MESH: ("meshes", "mesh_"),
    TAG_PRESENTATION: ("presentations", "prsnt_"),
    TAG_TRACK: ("music", "track_"),
    TAG_TABLEAU: ("tableau_materials", "tableau_"),
    TAG_ANIMATION: ("animations", "anim_"),
}

# Preferred canonical names when multiple aliases share the same numeric value
PREFERRED_OPCODE_NAMES = {
    3: "try_end",
    5: "else_try",
    1120: "tutorial_box",
    2173: "store_troop_faction",
    NEG_FLAG | 30: "lt",
    NEG_FLAG | 31: "neq",
    NEG_FLAG | 32: "le",
}

# Block indentation control opcodes (base values)
_INDENT_INC_OPS = {4, 6, 7, 11, 12, 17, 18}  # try_begin, try_for_*
_INDENT_MID_OPS = {5}                         # else_try
_INDENT_DEC_OPS = {3}                         # try_end


def read_nonempty_lines(filepath):
    """Read UTF-8 text file (with latin-1 fallback) and return list of raw lines."""
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        return f.readlines()


def next_nonempty(lines, idx):
    """Advance to next non-empty stripped line, returning (idx, text) or (len, None)."""
    n = len(lines)
    while idx < n:
        s = lines[idx].strip()
        if s:
            return idx, s
        idx += 1
    return n, None


def strip_prefix(token, prefix):
    """Strip prefix from token if present."""
    if token.startswith(prefix):
        return token[len(prefix):]
    return token


def unspace(text):
    """Reverse Warband's replace_spaces (turns '_' back into ' ')."""
    return text.replace("_", " ")


def sanitize_music_id(filename, used_ids):
    """Derive a stable, unique Python identifier from a music filename."""
    stem = os.path.splitext(filename)[0].lower()
    ident = re.sub(r"[^a-z0-9_]+", "_", stem).strip("_") or "track"
    if ident[0].isdigit():
        ident = "t_" + ident
    base = ident
    suffix = 2
    while ident in used_ids:
        ident = f"{base}_{suffix}"
        suffix += 1
    used_ids.add(ident)
    return ident


def _load_warband_animation_names(warband_ms_dir):
    """Extract animation IDs defined in Warband 1.174 module_animations.py."""
    anim_path = os.path.join(warband_ms_dir, "module_animations.py")
    if not os.path.exists(anim_path):
        return None
    names = set()
    with open(anim_path, "r", encoding="utf-8", errors="replace") as f:
        tree = ast.parse(f.read(), filename=anim_path)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "animations":
                    if isinstance(node.value, ast.List):
                        for elt in node.value.elts:
                            if isinstance(elt, (ast.List, ast.Tuple)) and elt.elts:
                                first = elt.elts[0]
                                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                                    names.add(first.value.lower())
    return names or None


class RTWSymbolTable:
    """
    Holds ordered ID lists for all RTW 1.011 TXT tables so decompilers can
    resolve integer indices back into symbolic Module System identifiers.
    """

    def __init__(self, mod_dir, warband_ms_dir=None):
        self.mod_dir = mod_dir
        self.tables = {}
        self.first_index = {}
        self.variables = []
        self.quick_strings = []
        self.dialog_states = []
        self.warband_animations = (
            _load_warband_animation_names(warband_ms_dir)
            if warband_ms_dir
            else None
        )
        self._load_all()

    def _register_table(self, name, ids):
        self.tables[name] = ids
        first = {}
        for idx, ident in enumerate(ids):
            low = ident.lower()
            if low not in first:
                first[low] = idx
        self.first_index[name] = first

    def _path(self, filename):
        return os.path.join(self.mod_dir, filename)

    def _load_all(self):
        self._load_strings()
        self._load_skills()
        self._load_music()
        self._load_meshes()
        self._load_sounds()
        self._load_factions()
        self._load_quests()
        self._load_particle_systems()
        self._load_scenes()
        self._load_map_icons()
        self._load_items()
        self._load_troops()
        self._load_party_templates()
        self._load_parties()
        self._load_scene_props()
        self._load_tableau_materials()
        self._load_presentations()
        self._load_scripts()
        self._load_mission_templates()
        self._load_menus()
        self._load_animations()
        self._load_variables()
        self._load_quick_strings()
        self._load_dialog_states()

    def _load_strings(self):
        path = self._path("strings.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            ids.append(strip_prefix(line.split(maxsplit=1)[0], "str_"))
            idx += 1
        self._register_table("strings", ids)

    def _load_skills(self):
        path = self._path("skills.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 1
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            ids.append(strip_prefix(line.split(maxsplit=1)[0], "skl_"))
            idx += 1
        self._register_table("skills", ids)

    def _load_music(self):
        path = self._path("music.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        used = set()
        idx = 1
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            fname = line.split(maxsplit=1)[0]
            ids.append(sanitize_music_id(fname, used))
            idx += 1
        self._register_table("music", ids)

    def _load_meshes(self):
        path = self._path("meshes.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 1
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            ids.append(strip_prefix(line.split(maxsplit=1)[0], "mesh_"))
            idx += 1
        self._register_table("meshes", ids)

    def _load_sounds(self):
        path = self._path("sounds.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        idx, _ = next_nonempty(lines, 0)  # soundsfile version N
        idx, cnt_line = next_nonempty(lines, idx + 1)
        num_samples = int(cnt_line)
        idx += 1
        for _ in range(num_samples):
            idx, _ = next_nonempty(lines, idx)
            idx += 1
        idx, snd_cnt_line = next_nonempty(lines, idx)
        num_sounds = int(snd_cnt_line)
        idx += 1
        ids = []
        for _ in range(num_sounds):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            ids.append(strip_prefix(line.split(maxsplit=1)[0], "snd_"))
            idx += 1
        self._register_table("sounds", ids)

    def _load_factions(self):
        path = self._path("factions.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            parts = line.split()
            if parts[0].startswith("fac_"):
                fac_id = parts[0]
            elif len(parts) > 1 and parts[1].startswith("fac_"):
                fac_id = parts[1]
            else:
                idx += 1
                continue
            ids.append(strip_prefix(fac_id, "fac_"))
            # Skip relation row
            idx += 1
            idx, _ = next_nonempty(lines, idx)
            idx += 1
        self._register_table("factions", ids)

    def _load_quests(self):
        path = self._path("quests.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            ids.append(strip_prefix(line.split(maxsplit=1)[0], "qst_"))
            idx += 1
        self._register_table("quests", ids)

    def _load_particle_systems(self):
        path = self._path("particle_systems.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            if line.startswith("psys_"):
                ids.append(strip_prefix(line.split(maxsplit=1)[0], "psys_"))
                # 7 more lines per particle system (5 keys + emit + angular)
                idx += 1
                for _ in range(7):
                    idx, _ = next_nonempty(lines, idx)
                    idx += 1
            else:
                idx += 1
        self._register_table("particle_systems", ids)

    def _load_scenes(self):
        path = self._path("scenes.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            if line.startswith("scn_"):
                ids.append(strip_prefix(line.split(maxsplit=1)[0], "scn_"))
                # Skip passages, chest_troops, outer_terrain (3 non-empty lines)
                idx += 1
                for _ in range(3):
                    idx, _ = next_nonempty(lines, idx)
                    idx += 1
            else:
                idx += 1
        self._register_table("scenes", ids)

    def _load_map_icons(self):
        path = self._path("map_icons.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            parts = line.split()
            ids.append(parts[0])
            num_trigs = int(parts[8])
            idx += 1
            for _ in range(num_trigs):
                idx, _ = next_nonempty(lines, idx)
                idx += 1
        self._register_table("map_icons", ids)

    def _load_items(self):
        path = self._path("item_kinds1.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        idx, ver_line = next_nonempty(lines, 0)
        version = int(ver_line.split()[-1])
        idx, _ = next_nonempty(lines, idx + 1)
        idx += 1
        ids = []
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            ids.append(strip_prefix(line.split(maxsplit=1)[0], "itm_"))
            idx += 1
            if version >= 3:
                idx, fac_line = next_nonempty(lines, idx)
                num_facs = int(fac_line.split()[0])
                idx += 1
                if num_facs > 0:
                    idx, _ = next_nonempty(lines, idx)
                    idx += 1
            idx, trig_line = next_nonempty(lines, idx)
            num_trigs = int(trig_line.split()[0])
            idx += 1
            for _ in range(num_trigs):
                idx, _ = next_nonempty(lines, idx)
                idx += 1
        self._register_table("items", ids)

    def _load_troops(self):
        path = self._path("troops.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            if line.startswith("trp_"):
                ids.append(strip_prefix(line.split(maxsplit=1)[0], "trp_"))
                # 5 data lines: inventory, attribs, wps, skills, face_keys
                idx += 1
                for _ in range(5):
                    idx, _ = next_nonempty(lines, idx)
                    idx += 1
            else:
                idx += 1
        self._register_table("troops", ids)

    def _load_party_templates(self):
        path = self._path("party_templates.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            ids.append(strip_prefix(line.split(maxsplit=1)[0], "pt_"))
            idx += 1
        self._register_table("party_templates", ids)

    def _load_parties(self):
        path = self._path("parties.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            parts = line.split()
            if len(parts) >= 4 and parts[3].startswith("p_"):
                ids.append(strip_prefix(parts[3], "p_"))
                # Skip bearing line
                idx += 1
                idx, _ = next_nonempty(lines, idx)
                idx += 1
            else:
                idx += 1
        self._register_table("parties", ids)

    def _load_scene_props(self):
        path = self._path("scene_props.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            parts = line.split()
            ids.append(strip_prefix(parts[0], "spr_"))
            num_trigs = int(parts[5])
            idx += 1
            for _ in range(num_trigs):
                idx, _ = next_nonempty(lines, idx)
                idx += 1
        self._register_table("scene_props", ids)

    def _load_tableau_materials(self):
        path = self._path("tableau_materials.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 1
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            ids.append(strip_prefix(line.split(maxsplit=1)[0], "tab_"))
            idx += 1
        self._register_table("tableau_materials", ids)

    def _load_presentations(self):
        path = self._path("presentations.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            parts = line.split()
            ids.append(strip_prefix(parts[0], "prsnt_"))
            num_trigs = int(parts[3])
            idx += 1
            for _ in range(num_trigs):
                idx, _ = next_nonempty(lines, idx)
                idx += 1
        self._register_table("presentations", ids)

    def _load_scripts(self):
        path = self._path("scripts.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            ids.append(line.split(maxsplit=1)[0])
            idx += 1
            idx, _ = next_nonempty(lines, idx)  # body line
            idx += 1
        self._register_table("scripts", ids)

    def _load_mission_templates(self):
        path = self._path("mission_templates.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            ids.append(strip_prefix(line.split(maxsplit=1)[0], "mst_"))
            idx += 2  # header + desc
            idx, grp_line = next_nonempty(lines, idx)
            grp_tokens = grp_line.split()
            num_groups = int(grp_tokens[0])
            if num_groups == 0:
                if len(grp_tokens) >= 2:
                    num_triggers = int(grp_tokens[1])
                    idx += 1
                else:
                    idx += 1
                    idx, tc = next_nonempty(lines, idx)
                    num_triggers = int(tc.split()[0])
                    idx += 1
            else:
                idx += 1
                for _ in range(num_groups - 1):
                    idx, _ = next_nonempty(lines, idx)
                    idx += 1
                idx, tc = next_nonempty(lines, idx)
                num_triggers = int(tc.split()[0])
                idx += 1
            for _ in range(num_triggers):
                idx, _ = next_nonempty(lines, idx)
                idx += 1
        self._register_table("mission_templates", ids)

    def _load_menus(self):
        path = self._path("menus.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 2
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            tokens = line.split()
            ids.append(strip_prefix(tokens[0], "menu_"))
            cond = parse_statement_block(tokens, start_idx=4, consume_all_remaining=False)
            num_items = int(tokens[cond["next_idx"]])
            idx += 1
            if num_items > 0:
                idx, _ = next_nonempty(lines, idx)
                idx += 1
        self._register_table("menus", ids)

    def _load_animations(self):
        path = self._path("actions.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        ids = []
        idx = 1
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            parts = line.split()
            ids.append(parts[0])
            num_seqs = int(parts[-1])
            idx += 1
            for _ in range(num_seqs):
                idx, _ = next_nonempty(lines, idx)
                idx += 1
        self._register_table("animations", ids)

    def _load_variables(self):
        path = self._path("variables.txt")
        if not os.path.exists(path):
            return
        self.variables = [l.strip() for l in read_nonempty_lines(path) if l.strip()]

    def _load_quick_strings(self):
        path = self._path("quick_strings.txt")
        if not os.path.exists(path):
            return
        lines = read_nonempty_lines(path)
        qstrs = []
        idx = 1
        while idx < len(lines):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            parts = line.split(maxsplit=1)
            if len(parts) == 2:
                qstrs.append((parts[0], parts[1]))
            else:
                qstrs.append((parts[0], ""))
            idx += 1
        self.quick_strings = qstrs

    def _load_dialog_states(self):
        path = self._path("dialog_states.txt")
        if not os.path.exists(path):
            return
        self.dialog_states = [l.strip() for l in read_nonempty_lines(path) if l.strip()]

    def get_id(self, table_name, index):
        """Return identifier for (table_name, index) or None if out of range."""
        tbl = self.tables.get(table_name)
        if tbl is not None and 0 <= index < len(tbl):
            return tbl[index]
        return None

    def is_unique_first(self, table_name, index):
        """Return True iff find_object(table, id) resolves back to this exact index."""
        ident = self.get_id(table_name, index)
        if ident is None:
            return False
        return self.first_index.get(table_name, {}).get(ident.lower()) == index


def _load_lhs_operations(header_operations_path):
    """Extract the set of integer opcode values in lhs_operations from header_operations.py."""
    known_constants = {"neg": NEG_FLAG, "this_or_next": THIS_OR_NEXT_FLAG}
    lhs_ops = set()
    with open(header_operations_path, "r", encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=header_operations_path)

    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name == "lhs_operations" and isinstance(node.value, (ast.List, ast.Tuple)):
                for elt in node.value.elts:
                    try:
                        val = ExpressionEvaluator(known_constants).evaluate(elt)
                        if isinstance(val, int):
                            lhs_ops.add(val)
                    except Exception:
                        pass
            elif not isinstance(node.value, (ast.List, ast.Tuple)):
                try:
                    val = ExpressionEvaluator(known_constants).evaluate(node.value)
                    if isinstance(val, (int, float)):
                        known_constants[name] = int(val)
                except Exception:
                    pass
    return lhs_ops


class StatementBlockDecompiler:
    """
    Decompiles M&B 1.011 statement-block token sequences into Warband 1.174
    Module System Python code, automatically applying 1.011 -> 1.174 opcode
    migrations and symbolic operand resolution.
    """

    def __init__(self, symbols, header_path=None, id_table_path=None):
        self.symbols = symbols
        self.header_path = resolve_header_operations_path(header_path)
        self.changed_mappings = (
            load_changed_mappings(id_table_path) if id_table_path else {713: 714, 715: 716, 716: 717}
        )
        self.lhs_operations = _load_lhs_operations(self.header_path)
        self.opcode_names = self._build_opcode_name_map(self.header_path)
        self.stats = {
            "blocks_decompiled": 0,
            "statements_decompiled": 0,
            "opcodes_migrated": 0,
            "local_fallback_blocks": 0,
            "missing_warband_anims": {},
        }

    @staticmethod
    def _build_opcode_name_map(header_path):
        known = load_known_opcodes(header_path)
        val_to_names = {}
        for name, (val, _) in known.items():
            if name in ("neg", "this_or_next"):
                continue
            val_to_names.setdefault(val, []).append(name)

        mapping = {}
        for val, names in val_to_names.items():
            if val in PREFERRED_OPCODE_NAMES and PREFERRED_OPCODE_NAMES[val] in names:
                mapping[val] = PREFERRED_OPCODE_NAMES[val]
            else:
                mapping[val] = names[0]
        return mapping

    def translate_opcode(self, raw_opcode):
        """
        Translate a 1.011 raw opcode integer to Warband 1.174 in a single
        non-chained pass, returning (new_raw_opcode, new_base_opcode, expr_str).
        """
        base_op, has_neg, has_ton = extract_base_opcode(raw_opcode)
        if base_op in self.changed_mappings:
            new_base = self.changed_mappings[base_op]
            self.stats["opcodes_migrated"] += 1
        else:
            new_base = base_op

        new_raw = (raw_opcode & MODIFIER_MASK) | new_base

        # Check for direct compound alias like lt = neg|ge, neq = neg|eq, le = neg|gt
        if not has_ton and new_raw in self.opcode_names:
            return new_raw, new_base, self.opcode_names[new_raw]

        base_expr = self.opcode_names.get(new_base, str(new_base))
        if has_ton and has_neg:
            if (NEG_FLAG | new_base) in self.opcode_names:
                expr = f"this_or_next|{self.opcode_names[NEG_FLAG | new_base]}"
            else:
                expr = f"this_or_next|neg|{base_expr}"
        elif has_ton:
            expr = f"this_or_next|{base_expr}"
        elif has_neg:
            expr = f"neg|{base_expr}"
        else:
            expr = base_expr
        return new_raw, new_base, expr

    def _can_use_symbolic_locals(self, statements):
        """
        Simulate process_operations.py local variable registration on this
        statement block. Returns True iff ':var_N' strings will compile to the
        EXACT same local variable indices without any unassigned-local error.
        """
        assigned_order = []
        assigned_set = set()

        for new_raw, params in statements:
            if new_raw in self.lhs_operations and params:
                p0 = params[0]
                if p0 >= 0:
                    tag0 = p0 >> OP_NUM_VALUE_BITS
                    val0 = p0 & OP_VALUE_MASK
                    if tag0 == TAG_LOCAL_VARIABLE:
                        if val0 not in assigned_set:
                            if val0 != len(assigned_order):
                                return False
                            assigned_order.append(val0)
                            assigned_set.add(val0)
            for p in params:
                if p >= 0:
                    tag = p >> OP_NUM_VALUE_BITS
                    val = p & OP_VALUE_MASK
                    if tag == TAG_LOCAL_VARIABLE and val not in assigned_set:
                        return False
        return True

    def format_operand(self, raw_int, use_symbolic_locals=True):
        """Decode a 64-bit operand integer into a Module System Python expression."""
        if raw_int < 0:
            return str(raw_int)

        tag = raw_int >> OP_NUM_VALUE_BITS
        val = raw_int & OP_VALUE_MASK

        if tag == 0:
            return str(raw_int)

        if tag == TAG_REGISTER:
            if 0 <= val <= 63 or val == 65:
                return f"reg{val}"
            return f"reg({val})"

        if tag == TAG_VARIABLE:
            if 0 <= val < len(self.symbols.variables):
                return repr("$" + self.symbols.variables[val])
            return f"(opmask_variable | {val})"

        if tag == TAG_LOCAL_VARIABLE:
            if use_symbolic_locals:
                return repr(f":var_{val}")
            return f"(opmask_local_variable | {val})"

        if tag == TAG_QUICK_STRING:
            if 0 <= val < len(self.symbols.quick_strings):
                _, qtext = self.symbols.quick_strings[val]
                return repr("@" + unspace(qtext))
            return f"(opmask_quick_string | {val})"

        if tag in TAG_TO_TABLE_AND_PREFIX:
            table_name, prefix = TAG_TO_TABLE_AND_PREFIX[tag]
            if self.symbols.is_unique_first(table_name, val):
                ident = self.symbols.get_id(table_name, val)
                # Guard animations against Warband 1.174 module_animations.py
                if tag == TAG_ANIMATION and self.symbols.warband_animations is not None:
                    if ident.lower() not in self.symbols.warband_animations:
                        self.stats["missing_warband_anims"][ident] = (
                            self.stats["missing_warband_anims"].get(ident, 0) + 1
                        )
                        return f"({tag} << op_num_value_bits | {val})"
                return repr(prefix + ident)
            return f"({tag} << op_num_value_bits | {val})"

        return str(raw_int)

    def decompile_block(self, tokens, start_idx=0, consume_all_remaining=False, base_indent="    "):
        """
        Parse and decompile one statement block starting at tokens[start_idx].

        Returns (python_list_expr_str, next_idx).
        """
        parsed = parse_statement_block(
            tokens,
            start_idx=start_idx,
            known_opcodes=None,
            capture_statement_details=True,
            consume_all_remaining=consume_all_remaining,
        )
        if not parsed["structure_success"]:
            raise ValueError("Malformed statement block: " + "; ".join(parsed["errors"]))

        self.stats["blocks_decompiled"] += 1
        stmts_raw = parsed["statements"]
        if not stmts_raw:
            return "[]", parsed["next_idx"]

        translated = []
        for st in stmts_raw:
            new_raw, new_base, op_expr = self.translate_opcode(st["raw_opcode"])
            int_params = [int(p) for p in st["parameters"]]
            translated.append((new_raw, new_base, op_expr, int_params))
            self.stats["statements_decompiled"] += 1

        use_sym_locals = self._can_use_symbolic_locals(
            [(nr, params) for nr, _, _, params in translated]
        )
        if not use_sym_locals:
            self.stats["local_fallback_blocks"] += 1

        lines = ["["]
        depth = 0
        for _, new_base, op_expr, int_params in translated:
            if new_base in _INDENT_DEC_OPS:
                depth = max(0, depth - 1)
            elif new_base in _INDENT_MID_OPS:
                depth = max(0, depth - 1)

            pad = base_indent + "  " + ("  " * depth)
            if not int_params:
                lines.append(f"{pad}({op_expr}),")
            else:
                formatted_params = ", ".join(
                    self.format_operand(p, use_symbolic_locals=use_sym_locals)
                    for p in int_params
                )
                lines.append(f"{pad}({op_expr}, {formatted_params}),")

            if new_base in _INDENT_INC_OPS or new_base in _INDENT_MID_OPS:
                depth += 1

        lines.append(f"{base_indent}]")
        return "\n".join(lines), parsed["next_idx"]
