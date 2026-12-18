#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tier 3 (Logic / Bytecode) Decompilers: RTW 1.011 TXT -> Warband 1.174 module_*.py.

Covers:
  * tableau_materials.txt   -> module_tableau_materials.py
  * presentations.txt       -> module_presentations.py
  * scripts.txt             -> module_scripts.py
  * mission_templates.txt   -> module_mission_templates.py
  * menus.txt               -> module_game_menus.py
  * simple_triggers.txt     -> module_simple_triggers.py
  * triggers.txt            -> module_triggers.py
  * conversation.txt (v1)   -> module_dialogs.py (compiles to Warband v2)
"""

import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

try:
    from tools.decompile_common import (
        next_nonempty,
        read_nonempty_lines,
        strip_prefix,
        unspace,
    )
except ImportError:
    from decompile_common import (
        next_nonempty,
        read_nonempty_lines,
        strip_prefix,
        unspace,
    )

_HEADER_COMMENT = (
    "# -*- coding: utf-8 -*-\n"
    "# Auto-decompiled from RustTheWheel 1.011 TXT for Warband 1.174 Module System\n\n"
)


def decompile_tableau_materials(mod_dir, output_dir, symbols, block_decompiler):
    """Decompile tableau_materials.txt -> module_tableau_materials.py."""
    src = os.path.join(mod_dir, "tableau_materials.txt")
    lines = read_nonempty_lines(src)
    idx, cnt_line = next_nonempty(lines, 0)
    declared = int(cnt_line)
    idx += 1

    out_path = os.path.join(output_dir, "module_tableau_materials.py")
    parsed = 0
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_tableau_materials import *\n\n")
        f.write("tableaus = [\n")
        for _ in range(declared):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            tokens = line.split()
            tab_id = strip_prefix(tokens[0], "tab_")
            flags = int(tokens[1])
            sample_mat = tokens[2]
            w, h = int(tokens[3]), int(tokens[4])
            min_x, min_y = int(tokens[5]), int(tokens[6])
            max_x, max_y = int(tokens[7]), int(tokens[8])
            block_str, _ = block_decompiler.decompile_block(
                tokens, start_idx=9, consume_all_remaining=True, base_indent="    "
            )
            f.write(
                f"  ({tab_id!r}, {flags}, {sample_mat!r}, {w}, {h}, "
                f"{min_x}, {min_y}, {max_x}, {max_y},\n    {block_str}),\n"
            )
            parsed += 1
            idx += 1
        f.write("]\n")

    return {"module": "tableau_materials", "declared": declared, "parsed": parsed, "output": out_path}


def decompile_presentations(mod_dir, output_dir, symbols, block_decompiler):
    """Decompile presentations.txt -> module_presentations.py."""
    src = os.path.join(mod_dir, "presentations.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # presentationsfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    out_path = os.path.join(output_dir, "module_presentations.py")
    parsed = 0
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_triggers import *\n")
        f.write("from header_presentations import *\n\n")
        f.write("presentations = [\n")
        for _ in range(declared):
            idx, hdr = next_nonempty(lines, idx)
            if hdr is None:
                break
            hp = hdr.split()
            prsnt_id = strip_prefix(hp[0], "prsnt_")
            flags = int(hp[1])
            mesh_id = int(hp[2])
            num_trigs = int(hp[3])
            idx += 1

            f.write(f"  ({prsnt_id!r}, {flags}, {mesh_id}, [\n")
            for _ in range(num_trigs):
                idx, tline = next_nonempty(lines, idx)
                if tline is None:
                    break
                ttokens = tline.split()
                check = float(ttokens[0])
                block_str, _ = block_decompiler.decompile_block(
                    ttokens, start_idx=1, consume_all_remaining=True, base_indent="      "
                )
                f.write(f"    ({check!r}, {block_str}),\n")
                idx += 1
            f.write("  ]),\n")
            parsed += 1
        f.write("]\n")

    return {"module": "presentations", "declared": declared, "parsed": parsed, "output": out_path}


def decompile_scripts(mod_dir, output_dir, symbols, block_decompiler):
    """Decompile scripts.txt -> module_scripts.py."""
    src = os.path.join(mod_dir, "scripts.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # scriptsfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    out_path = os.path.join(output_dir, "module_scripts.py")
    parsed = 0
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_triggers import *\n\n")
        f.write("scripts = [\n")
        for _ in range(declared):
            idx, hdr = next_nonempty(lines, idx)
            if hdr is None:
                break
            hp = hdr.split()
            script_name = hp[0]
            flag_str = hp[1] if len(hp) > 1 else "-1"
            idx += 1

            idx, body = next_nonempty(lines, idx)
            if body is None:
                break
            tokens = body.split()
            block_str, _ = block_decompiler.decompile_block(
                tokens, start_idx=0, consume_all_remaining=True, base_indent="    "
            )
            if flag_str == "-1":
                f.write(f"  ({script_name!r},\n    {block_str}),\n")
            else:
                f.write(f"  ({script_name!r}, {float(flag_str)!r},\n    {block_str}),\n")
            parsed += 1
            idx += 1
        f.write("]\n")

    return {"module": "scripts", "declared": declared, "parsed": parsed, "output": out_path}


def decompile_mission_templates(mod_dir, output_dir, symbols, block_decompiler):
    """Decompile mission_templates.txt -> module_mission_templates.py."""
    src = os.path.join(mod_dir, "mission_templates.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # missionsfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    out_path = os.path.join(output_dir, "module_mission_templates.py")
    parsed = 0
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_triggers import *\n")
        f.write("from header_mission_templates import *\n")
        f.write("from header_mission_types import *\n\n")
        f.write("mission_templates = [\n")
        for _ in range(declared):
            idx, hdr = next_nonempty(lines, idx)
            if hdr is None:
                break
            hp = hdr.split()
            mst_id = strip_prefix(hp[0], "mst_")
            flags = int(hp[2])
            types = int(hp[3])
            desc_raw = lines[idx + 1].strip() if (idx + 1) < len(lines) else ""
            desc = unspace(desc_raw)
            idx += 2

            idx, grp_line = next_nonempty(lines, idx)
            gtokens = grp_line.split()
            num_groups = int(gtokens[0])
            groups = []
            if num_groups == 0:
                if len(gtokens) >= 2:
                    num_triggers = int(gtokens[1])
                    idx += 1
                else:
                    idx += 1
                    idx, tc_line = next_nonempty(lines, idx)
                    num_triggers = int(tc_line.split()[0])
                    idx += 1
            else:
                # Group 0 follows num_groups on grp_line
                g0 = [int(x) for x in gtokens[1:]]
                groups.append((g0[0], g0[1], g0[2], g0[3], g0[4], g0[6 : 6 + g0[5]]))
                idx += 1
                for _ in range(num_groups - 1):
                    idx, gline = next_nonempty(lines, idx)
                    gp = [int(x) for x in gline.split()]
                    groups.append((gp[0], gp[1], gp[2], gp[3], gp[4], gp[6 : 6 + gp[5]]))
                    idx += 1
                idx, tc_line = next_nonempty(lines, idx)
                num_triggers = int(tc_line.split()[0])
                idx += 1

            f.write(f"  ({mst_id!r}, {flags}, {types}, {desc!r},\n")
            f.write(f"    {groups!r},\n")
            f.write("    [\n")
            for _ in range(num_triggers):
                idx, tline = next_nonempty(lines, idx)
                if tline is None:
                    break
                ttokens = tline.split()
                check = float(ttokens[0])
                delay = float(ttokens[1])
                rearm = float(ttokens[2])
                cond_str, next_i = block_decompiler.decompile_block(
                    ttokens, start_idx=3, consume_all_remaining=False, base_indent="        "
                )
                cons_str, _ = block_decompiler.decompile_block(
                    ttokens, start_idx=next_i, consume_all_remaining=True, base_indent="        "
                )
                f.write(f"      ({check!r}, {delay!r}, {rearm!r},\n        {cond_str},\n        {cons_str}),\n")
                idx += 1
            f.write("    ]),\n")
            parsed += 1
        f.write("]\n")

    return {
        "module": "mission_templates",
        "declared": declared,
        "parsed": parsed,
        "output": out_path,
    }


def decompile_game_menus(mod_dir, output_dir, symbols, block_decompiler):
    """Decompile menus.txt -> module_game_menus.py."""
    src = os.path.join(mod_dir, "menus.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # menusfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    out_path = os.path.join(output_dir, "module_game_menus.py")
    parsed = 0
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_triggers import *\n")
        f.write("from header_game_menus import *\n\n")
        f.write("game_menus = [\n")
        for _ in range(declared):
            idx, hdr = next_nonempty(lines, idx)
            if hdr is None:
                break
            tokens = hdr.split()
            menu_id = strip_prefix(tokens[0], "menu_")
            flags = int(tokens[1])
            text = unspace(tokens[2])
            mesh_name = tokens[3]
            cond_str, next_i = block_decompiler.decompile_block(
                tokens, start_idx=4, consume_all_remaining=False, base_indent="    "
            )
            num_items = int(tokens[next_i])
            idx += 1

            f.write(f"  ({menu_id!r}, {flags}, {text!r}, {mesh_name!r},\n    {cond_str},\n    [\n")
            if num_items > 0:
                idx, items_line = next_nonempty(lines, idx)
                itoks = items_line.split()
                pos = 0
                for _ in range(num_items):
                    mno_id = strip_prefix(itoks[pos], "mno_")
                    pos += 1
                    icond, pos = block_decompiler.decompile_block(
                        itoks, start_idx=pos, consume_all_remaining=False, base_indent="        "
                    )
                    opt_text = unspace(itoks[pos])
                    pos += 1
                    icons, pos = block_decompiler.decompile_block(
                        itoks, start_idx=pos, consume_all_remaining=False, base_indent="        "
                    )
                    door_name = unspace(itoks[pos])
                    pos += 1
                    if door_name != ".":
                        f.write(
                            f"      ({mno_id!r},\n        {icond},\n        {opt_text!r},\n"
                            f"        {icons}, {door_name!r}),\n"
                        )
                    else:
                        f.write(
                            f"      ({mno_id!r},\n        {icond},\n        {opt_text!r},\n"
                            f"        {icons}),\n"
                        )
                idx += 1
            f.write("    ]),\n")
            parsed += 1
        f.write("]\n")

    return {"module": "game_menus", "declared": declared, "parsed": parsed, "output": out_path}


def decompile_simple_triggers(mod_dir, output_dir, symbols, block_decompiler):
    """Decompile simple_triggers.txt -> module_simple_triggers.py."""
    src = os.path.join(mod_dir, "simple_triggers.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # simple_triggers_file version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    out_path = os.path.join(output_dir, "module_simple_triggers.py")
    parsed = 0
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_triggers import *\n\n")
        f.write("simple_triggers = [\n")
        for _ in range(declared):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            tokens = line.split()
            check = float(tokens[0])
            block_str, _ = block_decompiler.decompile_block(
                tokens, start_idx=1, consume_all_remaining=True, base_indent="    "
            )
            f.write(f"  ({check!r},\n    {block_str}),\n")
            parsed += 1
            idx += 1
        f.write("]\n")

    return {"module": "simple_triggers", "declared": declared, "parsed": parsed, "output": out_path}


def decompile_triggers(mod_dir, output_dir, symbols, block_decompiler):
    """Decompile triggers.txt -> module_triggers.py."""
    src = os.path.join(mod_dir, "triggers.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # triggersfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    out_path = os.path.join(output_dir, "module_triggers.py")
    parsed = 0
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_triggers import *\n\n")
        f.write("triggers = [\n")
        for _ in range(declared):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            tokens = line.split()
            check = float(tokens[0])
            delay = float(tokens[1])
            rearm = float(tokens[2])
            cond_str, next_i = block_decompiler.decompile_block(
                tokens, start_idx=3, consume_all_remaining=False, base_indent="    "
            )
            cons_str, _ = block_decompiler.decompile_block(
                tokens, start_idx=next_i, consume_all_remaining=True, base_indent="    "
            )
            f.write(f"  ({check!r}, {delay!r}, {rearm!r},\n    {cond_str},\n    {cons_str}),\n")
            parsed += 1
            idx += 1
        f.write("]\n")

    return {"module": "triggers", "declared": declared, "parsed": parsed, "output": out_path}


def decompile_dialogs(mod_dir, output_dir, symbols, block_decompiler):
    """
    Decompile conversation.txt (supports 1.011 version 1 and Warband version 2)
    + dialog_states.txt into Warband 1.174 module_dialogs.py.
    """
    src = os.path.join(mod_dir, "conversation.txt")
    lines = read_nonempty_lines(src)
    idx, ver_line = next_nonempty(lines, 0)
    version = int(ver_line.split()[-1])
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    states = symbols.dialog_states
    out_path = os.path.join(output_dir, "module_dialogs.py")
    parsed = 0
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_triggers import *\n")
        f.write("from header_dialogs import *\n\n")
        f.write("dialogs = [\n")
        for _ in range(declared):
            idx, line = next_nonempty(lines, idx)
            if line is None:
                break
            tokens = line.split()
            # tokens[0] is auto-generated dialog_id
            speaker = int(tokens[1])
            in_state_idx = int(tokens[2])
            in_state = states[in_state_idx] if 0 <= in_state_idx < len(states) else f"state_{in_state_idx}"

            cond_str, pos = block_decompiler.decompile_block(
                tokens, start_idx=3, consume_all_remaining=False, base_indent="    "
            )
            raw_text = tokens[pos]
            text = "" if raw_text == "NO_TEXT" else unspace(raw_text)
            pos += 1

            out_state_idx = int(tokens[pos])
            out_state = states[out_state_idx] if 0 <= out_state_idx < len(states) else f"state_{out_state_idx}"
            pos += 1

            cons_str, pos = block_decompiler.decompile_block(
                tokens, start_idx=pos, consume_all_remaining=(version < 2), base_indent="    "
            )
            voice_over = tokens[pos] if (version >= 2 and pos < len(tokens)) else "NO_VOICEOVER"
            if voice_over != "NO_VOICEOVER":
                f.write(
                    f"  [{speaker}, {in_state!r},\n    {cond_str},\n    {text!r}, "
                    f"{out_state!r},\n    {cons_str}, {voice_over!r}],\n"
                )
            else:
                f.write(
                    f"  [{speaker}, {in_state!r},\n    {cond_str},\n    {text!r}, "
                    f"{out_state!r},\n    {cons_str}],\n"
                )
            parsed += 1
            idx += 1
        f.write("]\n")

    return {
        "module": "dialogs",
        "source_version": version,
        "declared": declared,
        "parsed": parsed,
        "output": out_path,
    }


TIER3_DECOMPILERS = {
    "tableau_materials": decompile_tableau_materials,
    "presentations": decompile_presentations,
    "scripts": decompile_scripts,
    "mission_templates": decompile_mission_templates,
    "game_menus": decompile_game_menus,
    "simple_triggers": decompile_simple_triggers,
    "triggers": decompile_triggers,
    "dialogs": decompile_dialogs,
}
