#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tier 2 (Entity Table) Decompilers: RTW 1.011 TXT -> Warband 1.174 module_*.py.

Covers:
  * map_icons.txt         -> module_map_icons.py
  * item_kinds1.txt (v2)  -> module_items.py (compiles to Warband v3)
  * troops.txt (v1)       -> module_troops.py (compiles to Warband v2)
  * party_templates.txt   -> module_party_templates.py
  * parties.txt           -> module_parties.py
  * scene_props.txt       -> module_scene_props.py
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


def _parse_simple_trigger_list(lines, idx, num_triggers, block_decompiler):
    """Parse num_triggers lines of '<check_interval> <stmt_block>'."""
    triggers = []
    for _ in range(num_triggers):
        idx, tline = next_nonempty(lines, idx)
        if tline is None:
            break
        tokens = tline.split()
        check_interval = float(tokens[0])
        block_str, _ = block_decompiler.decompile_block(
            tokens, start_idx=1, consume_all_remaining=True, base_indent="      "
        )
        triggers.append((check_interval, block_str))
        idx += 1
    return triggers, idx


def _format_triggers_list(triggers):
    if not triggers:
        return "[]"
    lines = ["["]
    for check_interval, block_str in triggers:
        lines.append(f"    ({check_interval!r}, {block_str}),")
    lines.append("  ]")
    return "\n".join(lines)


def decompile_map_icons(mod_dir, output_dir, symbols, block_decompiler):
    """Decompile map_icons.txt -> module_map_icons.py."""
    src = os.path.join(mod_dir, "map_icons.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # map_icons_file version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    records = []
    for _ in range(declared):
        idx, hdr = next_nonempty(lines, idx)
        if hdr is None:
            break
        hp = hdr.split()
        icon_id = hp[0]
        flags = int(hp[1])
        mesh_name = hp[2]
        scale = float(hp[3])
        sound_id = int(hp[4])
        ox, oy, oz = float(hp[5]), float(hp[6]), float(hp[7])
        num_trigs = int(hp[8])
        triggers, idx = _parse_simple_trigger_list(lines, idx + 1, num_trigs, block_decompiler)
        records.append((icon_id, flags, mesh_name, scale, sound_id, ox, oy, oz, triggers))

    out_path = os.path.join(output_dir, "module_map_icons.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_triggers import *\n")
        f.write("from header_map_icons import *\n\n")
        f.write("map_icons = [\n")
        for icon_id, flags, mesh_name, scale, sound_id, ox, oy, oz, triggers in records:
            trig_str = _format_triggers_list(triggers)
            f.write(
                f"  ({icon_id!r}, {flags}, {mesh_name!r}, {scale:.6f}, {sound_id}, "
                f"{ox:.6f}, {oy:.6f}, {oz:.6f}, {trig_str}),\n"
            )
        f.write("]\n")

    return {"module": "map_icons", "declared": declared, "parsed": len(records), "output": out_path}


def pack_item_stats(
    weight_val,
    abundance_val,
    head_armor_val,
    body_armor_val,
    leg_armor_val,
    difficulty_val,
    hit_points_val,
    speed_rating_val,
    missile_speed_val,
    weapon_length_val,
    max_ammo_val,
    thrust_damage_val,
    swing_damage_val,
):
    """Pack the 13 Warband item_kinds1.txt stats back into item[6] bitfield."""
    w_units = int(round(weight_val * 4.0)) & 0xFF
    return (
        ((head_armor_val & 0xFF) << 0)
        | ((body_armor_val & 0xFF) << 8)
        | ((leg_armor_val & 0xFF) << 16)
        | (w_units << 24)
        | ((difficulty_val & 0xFF) << 32)
        | ((hit_points_val & 0xFFFF) << 40)
        | ((swing_damage_val & 0x3FF) << 50)
        | ((thrust_damage_val & 0x3FF) << 60)
        | ((weapon_length_val & 0x3FF) << 70)
        | ((speed_rating_val & 0xFF) << 80)
        | ((missile_speed_val & 0x3FF) << 90)
        | ((max_ammo_val & 0xFF) << 100)
        | ((abundance_val & 0xFF) << 110)
    )


def decompile_items(mod_dir, output_dir, symbols, block_decompiler):
    """
    Decompile item_kinds1.txt (supports 1.011 version 2 and Warband version 3)
    into Warband 1.174 module_items.py.
    """
    src = os.path.join(mod_dir, "item_kinds1.txt")
    lines = read_nonempty_lines(src)
    idx, ver_line = next_nonempty(lines, 0)
    version = int(ver_line.split()[-1])
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    records = []
    for _ in range(declared):
        idx, line = next_nonempty(lines, idx)
        if line is None:
            break
        tokens = line.split()
        item_id = strip_prefix(tokens[0], "itm_")
        item_name = unspace(tokens[1])
        # tokens[2] is plural/duplicate name
        num_meshes = int(tokens[3])
        pos = 4
        meshes = []
        for _ in range(num_meshes):
            meshes.append((tokens[pos], int(tokens[pos + 1])))
            pos += 2

        flags = int(tokens[pos + 0])
        caps = int(tokens[pos + 1])
        price = int(tokens[pos + 2])
        imodbits = int(tokens[pos + 3])
        stats = pack_item_stats(
            weight_val=float(tokens[pos + 4]),
            abundance_val=int(tokens[pos + 5]),
            head_armor_val=int(tokens[pos + 6]),
            body_armor_val=int(tokens[pos + 7]),
            leg_armor_val=int(tokens[pos + 8]),
            difficulty_val=int(tokens[pos + 9]),
            hit_points_val=int(tokens[pos + 10]),
            speed_rating_val=int(tokens[pos + 11]),
            missile_speed_val=int(tokens[pos + 12]),
            weapon_length_val=int(tokens[pos + 13]),
            max_ammo_val=int(tokens[pos + 14]),
            thrust_damage_val=int(tokens[pos + 15]),
            swing_damage_val=int(tokens[pos + 16]),
        )
        idx += 1

        factions = []
        if version >= 3:
            idx, fcnt_line = next_nonempty(lines, idx)
            num_facs = int(fcnt_line.split()[0])
            idx += 1
            if num_facs > 0:
                idx, fids_line = next_nonempty(lines, idx)
                factions = [int(x) for x in fids_line.split()[:num_facs]]
                idx += 1

        idx, tcnt_line = next_nonempty(lines, idx)
        num_trigs = int(tcnt_line.split()[0])
        triggers, idx = _parse_simple_trigger_list(lines, idx + 1, num_trigs, block_decompiler)
        records.append((
            item_id, item_name, meshes, flags, caps, price, stats, imodbits, triggers, factions,
        ))

    out_path = os.path.join(output_dir, "module_items.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_triggers import *\n")
        f.write("from header_items import *\n\n")
        f.write("items = [\n")
        for rec in records:
            item_id, item_name, meshes, flags, caps, price, stats, imodbits, triggers, factions = rec
            trig_str = _format_triggers_list(triggers)
            if factions:
                f.write(
                    f"  [{item_id!r}, {item_name!r}, {meshes!r}, {flags}, {caps}, "
                    f"{price}, {stats}, {imodbits}, {trig_str}, {factions!r}],\n"
                )
            else:
                f.write(
                    f"  [{item_id!r}, {item_name!r}, {meshes!r}, {flags}, {caps}, "
                    f"{price}, {stats}, {imodbits}, {trig_str}],\n"
                )
        f.write("]\n")

    return {
        "module": "items",
        "source_version": version,
        "declared": declared,
        "parsed": len(records),
        "output": out_path,
    }


def pack_troop_attributes(strength, agility, intelligence, charisma, level):
    """Pack 5 troop attribute integers into troop[8] bitfield."""
    return (
        (strength & 0xFF)
        | ((agility & 0xFF) << 8)
        | ((intelligence & 0xFF) << 16)
        | ((charisma & 0xFF) << 24)
        | ((level & 0xFF) << 32)
    )


def pack_troop_proficiencies(wps):
    """Pack 7 10-bit weapon proficiencies into troop[9] bitfield."""
    val = 0
    for i, wp in enumerate(wps):
        val |= (wp & 0x3FF) << (10 * i)
    return val


def pack_troop_skills(skill_words):
    """Pack 6 32-bit skill words into troop[10] bitfield."""
    val = 0
    for i, w in enumerate(skill_words):
        val |= (w & 0xFFFFFFFF) << (32 * i)
    return val


def pack_face_key(words4):
    """Pack 4 64-bit face key words (written MSB-first in troops.txt) into one int."""
    return (
        ((words4[0] & 0xFFFFFFFFFFFFFFFF) << 192)
        | ((words4[1] & 0xFFFFFFFFFFFFFFFF) << 128)
        | ((words4[2] & 0xFFFFFFFFFFFFFFFF) << 64)
        | (words4[3] & 0xFFFFFFFFFFFFFFFF)
    )


def decompile_troops(mod_dir, output_dir, symbols=None, block_decompiler=None):
    """
    Decompile troops.txt (supports 1.011 version 1 and Warband version 2)
    into Warband 1.174 module_troops.py.
    """
    src = os.path.join(mod_dir, "troops.txt")
    lines = read_nonempty_lines(src)
    idx, ver_line = next_nonempty(lines, 0)
    version = int(ver_line.split()[-1])
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line.split()[0])
    idx += 1

    records = []
    for _ in range(declared):
        idx, hdr = next_nonempty(lines, idx)
        if hdr is None:
            break
        hp = hdr.split()
        trp_id = strip_prefix(hp[0], "trp_")
        name = unspace(hp[1])
        plural = unspace(hp[2])
        if version >= 2:
            image = 0 if hp[3] == "0" else unspace(hp[3])
            flags = int(hp[4])
            scene = int(hp[5])
            reserved = int(hp[6])
            faction = int(hp[7])
            upg1 = int(hp[8])
            upg2 = int(hp[9])
        else:
            image = 0
            flags = int(hp[3])
            scene = int(hp[4])
            reserved = int(hp[5])
            faction = int(hp[6])
            upg1 = int(hp[7])
            upg2 = int(hp[8])
        idx += 1

        # Line 2: 64 inventory pairs (item_id, shifted_modifier)
        idx, inv_line = next_nonempty(lines, idx)
        inv_tokens = [int(x) for x in inv_line.split()]
        inventory = []
        for j in range(0, len(inv_tokens) - 1, 2):
            item_id = inv_tokens[j]
            mod_word = inv_tokens[j + 1]
            if item_id != -1:
                imod = (mod_word >> 24) & 0xFF
                inventory.append((item_id, imod) if imod != 0 else item_id)
        idx += 1

        # Line 3: attributes (str, agi, int, cha, level)
        idx, attr_line = next_nonempty(lines, idx)
        ap = [int(x) for x in attr_line.split()]
        attrib = pack_troop_attributes(ap[0], ap[1], ap[2], ap[3], ap[4])
        idx += 1

        # Line 4: 7 weapon proficiencies
        idx, wp_line = next_nonempty(lines, idx)
        wps = [int(x) for x in wp_line.split()]
        wp_packed = pack_troop_proficiencies(wps)
        idx += 1

        # Line 5: 6 skill words
        idx, skl_line = next_nonempty(lines, idx)
        skl_words = [int(x) for x in skl_line.split()]
        skl_packed = pack_troop_skills(skl_words)
        idx += 1

        # Line 6: 8 64-bit face key words (4 for face1, 4 for face2)
        idx, fk_line = next_nonempty(lines, idx)
        fk_words = [int(x) for x in fk_line.split()]
        face1 = pack_face_key(fk_words[0:4])
        face2 = pack_face_key(fk_words[4:8])
        idx += 1

        records.append([
            trp_id, name, plural, flags, scene, reserved, faction,
            inventory, attrib, wp_packed, skl_packed, face1, face2, image, upg1, upg2,
        ])

    out_path = os.path.join(output_dir, "module_troops.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_items import *\n")
        f.write("from header_troops import *\n")
        f.write("from header_skills import *\n\n")
        f.write("troops = [\n")
        for rec in records:
            f.write(f"  {rec!r},\n")
        f.write("]\n")

    return {
        "module": "troops",
        "source_version": version,
        "declared": declared,
        "parsed": len(records),
        "output": out_path,
    }


def decompile_party_templates(mod_dir, output_dir, symbols=None, block_decompiler=None):
    """Decompile party_templates.txt -> module_party_templates.py."""
    src = os.path.join(mod_dir, "party_templates.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # partytemplatesfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    records = []
    for _ in range(declared):
        idx, line = next_nonempty(lines, idx)
        if line is None:
            break
        parts = line.split()
        pt_id = strip_prefix(parts[0], "pt_")
        name = unspace(parts[1])
        flags = int(parts[2])
        menu_id = int(parts[3])
        faction = int(parts[4])
        personality = int(parts[5])
        pos = 6
        members = []
        while pos < len(parts):
            troop_id = int(parts[pos])
            if troop_id == -1:
                pos += 1
            else:
                min_t = int(parts[pos + 1])
                max_t = int(parts[pos + 2])
                mflags = int(parts[pos + 3])
                members.append((troop_id, min_t, max_t, mflags) if mflags != 0 else (troop_id, min_t, max_t))
                pos += 4
        records.append((pt_id, name, flags, menu_id, faction, personality, members))
        idx += 1

    out_path = os.path.join(output_dir, "module_party_templates.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_parties import *\n\n")
        f.write("party_templates = [\n")
        for rec in records:
            f.write(f"  {rec!r},\n")
        f.write("]\n")

    return {
        "module": "party_templates",
        "declared": declared,
        "parsed": len(records),
        "output": out_path,
    }


def decompile_parties(mod_dir, output_dir, symbols=None, block_decompiler=None):
    """Decompile parties.txt -> module_parties.py."""
    src = os.path.join(mod_dir, "parties.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # partiesfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line.split()[0])
    idx += 1

    records = []
    for _ in range(declared):
        idx, line = next_nonempty(lines, idx)
        if line is None:
            break
        parts = line.split()
        # Format: 1 i i p_<id> <name> <flags> <menu> <pt> <faction> <pers> <pers> <ai_beh> <ai_obj> <ai_obj> <x1> <y1> <x2> <y2> <x> <y> <z> <n_mem> [trp cnt wnd flg]*
        p_id = strip_prefix(parts[3], "p_")
        name = unspace(parts[4])
        flags = int(parts[5])
        menu_no = int(parts[6])
        party_tpl = int(parts[7])
        faction = int(parts[8])
        personality = int(parts[9])
        ai_behavior = int(parts[11])
        ai_target = int(parts[12])
        pos_xy = (float(parts[18]), float(parts[19]))
        num_members = int(parts[21])
        members = []
        mpos = 22
        for _ in range(num_members):
            trp = int(parts[mpos])
            cnt = int(parts[mpos + 1])
            # parts[mpos + 2] is wounded (always 0 in process_parties.py)
            mflags = int(parts[mpos + 3])
            members.append((trp, cnt, mflags))
            mpos += 4
        idx += 1

        idx, bear_line = next_nonempty(lines, idx)
        bearing_rad = float(bear_line.split()[0]) if bear_line else 0.0
        bearing_deg = bearing_rad * 180.0 / 3.1415926
        idx += 1

        if abs(bearing_deg) > 1e-6:
            records.append((
                p_id, name, flags, menu_no, party_tpl, faction, personality,
                ai_behavior, ai_target, pos_xy, members, round(bearing_deg, 6),
            ))
        else:
            records.append((
                p_id, name, flags, menu_no, party_tpl, faction, personality,
                ai_behavior, ai_target, pos_xy, members,
            ))

    out_path = os.path.join(output_dir, "module_parties.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_parties import *\n\n")
        f.write("parties = [\n")
        for rec in records:
            f.write(f"  {rec!r},\n")
        f.write("]\n")

    return {"module": "parties", "declared": declared, "parsed": len(records), "output": out_path}


def decompile_scene_props(mod_dir, output_dir, symbols, block_decompiler):
    """Decompile scene_props.txt -> module_scene_props.py."""
    src = os.path.join(mod_dir, "scene_props.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # scene_propsfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    records = []
    for _ in range(declared):
        idx, hdr = next_nonempty(lines, idx)
        if hdr is None:
            break
        hp = hdr.split()
        spr_id = strip_prefix(hp[0], "spr_")
        flags = int(hp[1])
        # hp[2] is derived from flags via get_spr_hit_points(flags)
        mesh_name = hp[3]
        physics_obj = hp[4]
        num_trigs = int(hp[5])
        triggers, idx = _parse_simple_trigger_list(lines, idx + 1, num_trigs, block_decompiler)
        records.append((spr_id, flags, mesh_name, physics_obj, triggers))

    out_path = os.path.join(output_dir, "module_scene_props.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_triggers import *\n")
        f.write("from header_scene_props import *\n\n")
        f.write("scene_props = [\n")
        for spr_id, flags, mesh_name, physics_obj, triggers in records:
            trig_str = _format_triggers_list(triggers)
            f.write(
                f"  ({spr_id!r}, {flags}, {mesh_name!r}, {physics_obj!r}, {trig_str}),\n"
            )
        f.write("]\n")

    return {
        "module": "scene_props",
        "declared": declared,
        "parsed": len(records),
        "output": out_path,
    }


TIER2_DECOMPILERS = {
    "map_icons": decompile_map_icons,
    "items": decompile_items,
    "troops": decompile_troops,
    "party_templates": decompile_party_templates,
    "parties": decompile_parties,
    "scene_props": decompile_scene_props,
}
