#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tier 1 (Leaf Data Table) Decompilers: RTW 1.011 TXT -> Warband 1.174 module_*.py.

Covers:
  * strings.txt          -> module_strings.py
  * skills.txt           -> module_skills.py
  * music.txt            -> module_music.py
  * meshes.txt           -> module_meshes.py
  * sounds.txt (v2->v3)  -> module_sounds.py
  * factions.txt         -> module_factions.py
  * quests.txt           -> module_quests.py
  * particle_systems.txt -> module_particle_systems.py
  * scenes.txt           -> module_scenes.py
  * variables.txt        -> module_variables.py (+ variables.txt copy)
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
        sanitize_music_id,
        strip_prefix,
        unspace,
    )
except ImportError:
    from decompile_common import (
        next_nonempty,
        read_nonempty_lines,
        sanitize_music_id,
        strip_prefix,
        unspace,
    )

_HEADER_COMMENT = (
    "# -*- coding: utf-8 -*-\n"
    "# Auto-decompiled from RustTheWheel 1.011 TXT for Warband 1.174 Module System\n\n"
)


def decompile_strings(mod_dir, output_dir, symbols=None):
    """Decompile strings.txt -> module_strings.py."""
    src = os.path.join(mod_dir, "strings.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # stringsfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    records = []
    while idx < len(lines):
        idx, line = next_nonempty(lines, idx)
        if line is None:
            break
        parts = line.split(maxsplit=1)
        sid = strip_prefix(parts[0], "str_")
        text = unspace(parts[1]) if len(parts) > 1 else ""
        records.append((sid, text))
        idx += 1

    out_path = os.path.join(output_dir, "module_strings.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("strings = [\n")
        for sid, text in records:
            f.write(f"  ({sid!r}, {text!r}),\n")
        f.write("]\n")

    return {"module": "strings", "declared": declared, "parsed": len(records), "output": out_path}


def decompile_skills(mod_dir, output_dir, symbols=None):
    """Decompile skills.txt -> module_skills.py."""
    src = os.path.join(mod_dir, "skills.txt")
    lines = read_nonempty_lines(src)
    idx, cnt_line = next_nonempty(lines, 0)
    declared = int(cnt_line)
    idx += 1

    records = []
    while idx < len(lines):
        idx, line = next_nonempty(lines, idx)
        if line is None:
            break
        parts = line.split(maxsplit=4)
        skl_id = strip_prefix(parts[0], "skl_")
        name = unspace(parts[1])
        flags = int(parts[2])
        max_lvl = int(parts[3])
        desc = unspace(parts[4]) if len(parts) > 4 else ""
        records.append((skl_id, name, flags, max_lvl, desc))
        idx += 1

    out_path = os.path.join(output_dir, "module_skills.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_skills import *\n\n")
        f.write("skills = [\n")
        for skl_id, name, flags, max_lvl, desc in records:
            f.write(f"  ({skl_id!r}, {name!r}, {flags}, {max_lvl}, {desc!r}),\n")
        f.write("]\n")

    return {"module": "skills", "declared": declared, "parsed": len(records), "output": out_path}


def decompile_music(mod_dir, output_dir, symbols=None):
    """Decompile music.txt -> module_music.py."""
    src = os.path.join(mod_dir, "music.txt")
    lines = read_nonempty_lines(src)
    idx, cnt_line = next_nonempty(lines, 0)
    declared = int(cnt_line)
    idx += 1

    records = []
    used_ids = set()
    while idx < len(lines):
        idx, line = next_nonempty(lines, idx)
        if line is None:
            break
        parts = line.split()
        filename = parts[0]
        track_flags = int(parts[1])
        combined_flags = int(parts[2])
        continue_flags = combined_flags & ~track_flags
        track_id = sanitize_music_id(filename, used_ids)
        records.append((track_id, filename, track_flags, continue_flags))
        idx += 1

    out_path = os.path.join(output_dir, "module_music.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_music import *\n\n")
        f.write("tracks = [\n")
        for track_id, filename, tf, cf in records:
            f.write(f"  ({track_id!r}, {filename!r}, {tf}, {cf}),\n")
        f.write("]\n")

    return {"module": "music", "declared": declared, "parsed": len(records), "output": out_path}


def decompile_meshes(mod_dir, output_dir, symbols=None):
    """Decompile meshes.txt -> module_meshes.py."""
    src = os.path.join(mod_dir, "meshes.txt")
    lines = read_nonempty_lines(src)
    idx, cnt_line = next_nonempty(lines, 0)
    declared = int(cnt_line)
    idx += 1

    records = []
    while idx < len(lines):
        idx, line = next_nonempty(lines, idx)
        if line is None:
            break
        parts = line.split()
        mesh_id = strip_prefix(parts[0], "mesh_")
        flags = int(parts[1])
        resource = parts[2]
        floats = [float(x) for x in parts[3:12]]
        records.append((mesh_id, flags, resource, *floats))
        idx += 1

    out_path = os.path.join(output_dir, "module_meshes.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_meshes import *\n\n")
        f.write("meshes = [\n")
        for rec in records:
            mesh_id, flags, res = rec[0], rec[1], rec[2]
            fvals = ", ".join(f"{v:.6f}" for v in rec[3:])
            f.write(f"  ({mesh_id!r}, {flags}, {res!r}, {fvals}),\n")
        f.write("]\n")

    return {"module": "meshes", "declared": declared, "parsed": len(records), "output": out_path}


def decompile_sounds(mod_dir, output_dir, symbols=None):
    """
    Decompile sounds.txt (supports both 1.011 version 2 and Warband version 3)
    into Warband 1.174 module_sounds.py.
    """
    src = os.path.join(mod_dir, "sounds.txt")
    lines = read_nonempty_lines(src)
    idx, ver_line = next_nonempty(lines, 0)
    version = int(ver_line.split()[-1])
    idx, sample_cnt_line = next_nonempty(lines, idx + 1)
    num_samples = int(sample_cnt_line)
    idx += 1

    samples = []
    for _ in range(num_samples):
        idx, sline = next_nonempty(lines, idx)
        sparts = sline.split()
        samples.append((sparts[0], int(sparts[1])))
        idx += 1

    idx, snd_cnt_line = next_nonempty(lines, idx)
    declared = int(snd_cnt_line)
    idx += 1

    records = []
    for _ in range(declared):
        idx, line = next_nonempty(lines, idx)
        if line is None:
            break
        parts = line.split()
        snd_id = strip_prefix(parts[0], "snd_")
        flags = int(parts[1])
        n_refs = int(parts[2])
        ref_tokens = parts[3:]
        sample_entries = []
        if version >= 3:
            for j in range(n_refs):
                s_idx = int(ref_tokens[2 * j])
                s_flag = int(ref_tokens[2 * j + 1])
                fname = samples[s_idx][0]
                sample_entries.append([fname, s_flag] if s_flag != 0 else fname)
        else:
            for j in range(n_refs):
                s_idx = int(ref_tokens[j])
                sample_entries.append(samples[s_idx][0])
        records.append((snd_id, flags, sample_entries))
        idx += 1

    out_path = os.path.join(output_dir, "module_sounds.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_sounds import *\n\n")
        f.write("sounds = [\n")
        for snd_id, flags, sample_entries in records:
            f.write(f"  ({snd_id!r}, {flags}, {sample_entries!r}),\n")
        f.write("]\n")

    return {
        "module": "sounds",
        "source_version": version,
        "declared": declared,
        "parsed": len(records),
        "samples": num_samples,
        "output": out_path,
    }


def decompile_factions(mod_dir, output_dir, symbols=None):
    """
    Decompile factions.txt -> module_factions.py.

    Uses verified Warband field mapping:
      * header flags preserved directly (33280, 1, 0, etc.)
      * coherence read from relation matrix diagonal [i][i]
      * leading integer on subsequent headers is previous faction's rank_count
    """
    src = os.path.join(mod_dir, "factions.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # factionsfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    factions = []
    while idx < len(lines):
        idx, line = next_nonempty(lines, idx)
        if line is None:
            break
        parts = line.split()
        if parts[0].startswith("fac_"):
            fac_id = strip_prefix(parts[0], "fac_")
            fac_name = unspace(parts[1])
            flags = int(parts[2])
            color = int(parts[3]) if len(parts) > 3 else 0xAAAAAA
        else:
            # Leading token(s): prev_rank_count [rank_1 ... rank_K] fac_id name flags color
            prev_ranks_count = int(parts[0])
            if factions:
                factions[-1]["ranks"] = [unspace(r) for r in parts[1 : 1 + prev_ranks_count]]
            fac_pos = 1 + prev_ranks_count
            if fac_pos >= len(parts):
                idx += 1
                continue
            fac_id = strip_prefix(parts[fac_pos], "fac_")
            fac_name = unspace(parts[fac_pos + 1])
            flags = int(parts[fac_pos + 2])
            color = int(parts[fac_pos + 3]) if len(parts) > fac_pos + 3 else 0xAAAAAA

        idx += 1
        idx, rel_line = next_nonempty(lines, idx)
        rel_vals = [float(x) for x in rel_line.split()] if rel_line else []
        cur_idx = len(factions)
        coherence = rel_vals[cur_idx] if cur_idx < len(rel_vals) else 0.0
        factions.append({
            "id": fac_id,
            "name": fac_name,
            "flags": flags,
            "coherence": coherence,
            "color": color,
            "relations": rel_vals,
            "ranks": [],
        })
        idx += 1

    out_path = os.path.join(output_dir, "module_factions.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_factions import *\n\n")
        f.write("factions = [\n")
        for i, fac in enumerate(factions):
            rels = []
            for j, val in enumerate(fac["relations"]):
                if j != i and val != 0.0 and j < len(factions):
                    rels.append((factions[j]["id"], round(val, 6)))
            f.write(
                f"  ({fac['id']!r}, {fac['name']!r}, {fac['flags']}, "
                f"{fac['coherence']:.6f}, {rels!r}, {fac['ranks']!r}, {fac['color']}),\n"
            )
        f.write("]\n")

    return {"module": "factions", "declared": declared, "parsed": len(factions), "output": out_path}


def decompile_quests(mod_dir, output_dir, symbols=None):
    """Decompile quests.txt -> module_quests.py."""
    src = os.path.join(mod_dir, "quests.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # questsfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    records = []
    while idx < len(lines):
        idx, line = next_nonempty(lines, idx)
        if line is None:
            break
        parts = line.split(maxsplit=3)
        qst_id = strip_prefix(parts[0], "qst_")
        title = unspace(parts[1])
        flags = int(parts[2])
        desc = unspace(parts[3]) if len(parts) > 3 else ""
        records.append((qst_id, title, flags, desc))
        idx += 1

    out_path = os.path.join(output_dir, "module_quests.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_quests import *\n\n")
        f.write("quests = [\n")
        for qst_id, title, flags, desc in records:
            f.write(f"  ({qst_id!r}, {title!r}, {flags}, {desc!r}),\n")
        f.write("]\n")

    return {"module": "quests", "declared": declared, "parsed": len(records), "output": out_path}


def decompile_particle_systems(mod_dir, output_dir, symbols=None):
    """Decompile particle_systems.txt -> module_particle_systems.py."""
    src = os.path.join(mod_dir, "particle_systems.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # particle_systemsfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    records = []
    for _ in range(declared):
        idx, hdr = next_nonempty(lines, idx)
        if hdr is None:
            break
        hp = hdr.split()
        psys_id = strip_prefix(hp[0], "psys_")
        flags = int(hp[1])
        mesh_name = hp[2]
        num_particles = int(hp[3])
        life = float(hp[4])
        damping = float(hp[5])
        gravity = float(hp[6])
        turb_size = float(hp[7])
        turb_wt = float(hp[8])
        idx += 1

        keys = []
        for _ in range(5):  # alpha, red, green, blue, scale
            idx, kline = next_nonempty(lines, idx)
            kp = [float(x) for x in kline.split()]
            keys.append(((kp[0], kp[1]), (kp[2], kp[3])))
            idx += 1

        idx, emit_line = next_nonempty(lines, idx)
        ep = [float(x) for x in emit_line.split()]
        emit_box = (ep[0], ep[1], ep[2])
        emit_vel = (ep[3], ep[4], ep[5])
        emit_rnd = ep[6]
        idx += 1

        idx, ang_line = next_nonempty(lines, idx)
        ap = [float(x) for x in ang_line.split()]
        ang_speed = ap[0]
        ang_damping = ap[1] if len(ap) > 1 else 0.0
        idx += 1

        records.append((
            psys_id, flags, mesh_name, num_particles, life, damping, gravity,
            turb_size, turb_wt, keys, emit_box, emit_vel, emit_rnd, ang_speed, ang_damping,
        ))

    out_path = os.path.join(output_dir, "module_particle_systems.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_particle_systems import *\n\n")
        f.write("particle_systems = [\n")
        for rec in records:
            (
                psys_id, flags, mesh_name, num_particles, life, damping, gravity,
                turb_size, turb_wt, keys, emit_box, emit_vel, emit_rnd, ang_speed, ang_damping,
            ) = rec
            key_args = ", ".join(f"{k1!r}, {k2!r}" for k1, k2 in keys)
            f.write(
                f"  ({psys_id!r}, {flags}, {mesh_name!r}, "
                f"{num_particles}, {life:.6f}, {damping:.6f}, {gravity:.6f}, "
                f"{turb_size:.6f}, {turb_wt:.6f}, "
                f"{key_args}, {emit_box!r}, {emit_vel!r}, {emit_rnd:.6f}, "
                f"{ang_speed:.6f}, {ang_damping:.6f}),\n"
            )
        f.write("]\n")

    return {
        "module": "particle_systems",
        "declared": declared,
        "parsed": len(records),
        "output": out_path,
    }


def decompile_scenes(mod_dir, output_dir, symbols):
    """Decompile scenes.txt -> module_scenes.py."""
    src = os.path.join(mod_dir, "scenes.txt")
    lines = read_nonempty_lines(src)
    idx, _ = next_nonempty(lines, 0)  # scenesfile version 1
    idx, cnt_line = next_nonempty(lines, idx + 1)
    declared = int(cnt_line)
    idx += 1

    raw_scenes = []
    for _ in range(declared):
        idx, hdr = next_nonempty(lines, idx)
        if hdr is None:
            break
        hp = hdr.split()
        scn_id = strip_prefix(hp[0], "scn_")
        # hp[1] is replace_spaces(scene[0])
        flags = int(hp[2])
        mesh_name = hp[3]
        body_name = hp[4]
        min_pos = (float(hp[5]), float(hp[6]))
        max_pos = (float(hp[7]), float(hp[8]))
        water_level = float(hp[9])
        terrain_code = hp[10]
        idx += 1

        idx, pass_line = next_nonempty(lines, idx)
        pp = [int(x) for x in pass_line.split()]
        num_pass = pp[0]
        passage_indices = pp[1 : 1 + num_pass]
        idx += 1

        idx, chest_line = next_nonempty(lines, idx)
        cp = [int(x) for x in chest_line.split()]
        num_chests = cp[0]
        chest_indices = cp[1 : 1 + num_chests]
        idx += 1

        idx, outer_line = next_nonempty(lines, idx)
        outer_terrain = outer_line.split()[0]
        idx += 1

        raw_scenes.append((
            scn_id, flags, mesh_name, body_name, min_pos, max_pos,
            water_level, terrain_code, passage_indices, chest_indices, outer_terrain,
        ))

    scene_ids = [s[0] for s in raw_scenes]
    out_path = os.path.join(output_dir, "module_scenes.py")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("from header_common import *\n")
        f.write("from header_operations import *\n")
        f.write("from header_triggers import *\n")
        f.write("from header_scenes import *\n\n")
        f.write("scenes = [\n")
        for rec in raw_scenes:
            (
                scn_id, flags, mesh_name, body_name, min_pos, max_pos,
                water_level, terrain_code, passage_indices, chest_indices, outer_terrain,
            ) = rec
            passages = []
            for p_idx in passage_indices:
                if p_idx == 100000:
                    passages.append("exit")
                elif p_idx == 0:
                    passages.append("")
                elif 0 < p_idx < len(scene_ids):
                    passages.append(scene_ids[p_idx])
                else:
                    passages.append("")

            chest_troops = []
            for t_idx in chest_indices:
                tid = symbols.get_id("troops", t_idx) if symbols else None
                if tid:
                    chest_troops.append(tid)

            base_tuple = (
                f"  ({scn_id!r}, {flags}, {mesh_name!r}, {body_name!r}, "
                f"{min_pos!r}, {max_pos!r}, {water_level:.6f}, {terrain_code!r}, "
                f"{passages!r}, {chest_troops!r}"
            )
            if outer_terrain != "0":
                f.write(f"{base_tuple}, {outer_terrain!r}),\n")
            else:
                f.write(f"{base_tuple}),\n")
        f.write("]\n")

    return {"module": "scenes", "declared": declared, "parsed": len(raw_scenes), "output": out_path}


def decompile_variables(mod_dir, output_dir, symbols=None):
    """Export RTW variables.txt -> module_variables.py and variables.txt."""
    src = os.path.join(mod_dir, "variables.txt")
    var_names = [l.strip() for l in read_nonempty_lines(src) if l.strip()]

    py_path = os.path.join(output_dir, "module_variables.py")
    with open(py_path, "w", encoding="utf-8") as f:
        f.write(_HEADER_COMMENT)
        f.write("reserved_variables = [\n")
        for v in var_names:
            f.write(f"  {v!r},\n")
        f.write("]\n")

    txt_path = os.path.join(output_dir, "variables.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        for v in var_names:
            f.write(v + "\n")

    return {
        "module": "variables",
        "declared": len(var_names),
        "parsed": len(var_names),
        "output": py_path,
    }


TIER1_DECOMPILERS = {
    "variables": decompile_variables,
    "strings": decompile_strings,
    "skills": decompile_skills,
    "music": decompile_music,
    "meshes": decompile_meshes,
    "sounds": decompile_sounds,
    "factions": decompile_factions,
    "quests": decompile_quests,
    "particle_systems": decompile_particle_systems,
    "scenes": decompile_scenes,
}
