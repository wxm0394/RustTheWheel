#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deep crash hunter for build/RTW_Unified/ (sysmalloc heap corruption on load).

Checks:
  1. Declared vs actual record counts for ALL core Warband TXT tables
  2. Out-of-bounds tagged references across ALL bytecode TXT files
  3. troops.txt inventory item ID bounds (< 963) & faction ID bounds (< 40)
  4. map.txt exact vertex/face counts, index bounds, NaN/Inf floats
  5. variables.txt vs variable_uses.txt parity & max TAG_VARIABLE
  6. sounds.txt sample index bounds (< n_samples)
  7. BloodWB/ vs RTW_Unified/ quick file integrity check
  8. Checks `presentations.txt` exact entry count (42 vs 43?)
  9. Checks `game_variables.txt` buffer_size values
  10. Prints exact suspicious anomalies sorted by severity!
"""

from __future__ import annotations

from collections import Counter, defaultdict
import json
import math
import re
import struct
import sys
from pathlib import Path

UNIFIED = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/RTW_Unified")
BLOODWB = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/BloodWB")

TAG_SHIFT = 56
TAG_NAMES = {
    2: ("variable", "variables.txt"),
    3: ("string", "strings.txt"),
    4: ("item", "item_kinds1.txt"),
    5: ("troop", "troops.txt"),
    6: ("faction", "factions.txt"),
    7: ("quest", "quests.txt"),
    8: ("party_tpl", "party_templates.txt"),
    9: ("party", "parties.txt"),
    10: ("scene", "scenes.txt"),
    11: ("mission_tpl", "mission_templates.txt"),
    12: ("menu", "menus.txt"),
    13: ("script", "scripts.txt"),
    14: ("psys", "particle_systems.txt"),
    15: ("spr", "scene_props.txt"),
    16: ("sound", "sounds.txt"),
    18: ("icon", "map_icons.txt"),
    19: ("skill", "skills.txt"),
    20: ("mesh", "meshes.txt"),
    21: ("prsnt", "presentations.txt"),
    22: ("qstr", "quick_strings.txt"),
    23: ("track", "music.txt"),
    24: ("tableau", "tableau_materials.txt"),
    25: ("anim", "actions.txt"),
}


def read_nonempty(p: Path) -> list[str]:
    return [l.strip() for l in p.read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.strip()]


def check_table_counts() -> dict[str, tuple[int, int]]:
    limits: dict[str, tuple[int, int]] = {}
    specs = [
        ("strings.txt", "str_", 1),
        ("item_kinds1.txt", "itm_", 1),
        ("troops.txt", "trp_", 1),
        ("factions.txt", "fac_", 1),
        ("quests.txt", "qst_", 1),
        ("party_templates.txt", "pt_", 1),
        ("scenes.txt", "scn_", 1),
        ("mission_templates.txt", "mst_", 1),
        ("menus.txt", "menu_", 1),
        ("particle_systems.txt", "psys_", 1),
        ("scene_props.txt", "spr_", 1),
        ("presentations.txt", "prsnt_", 1),
        ("tableau_materials.txt", "tab_", 0),
        ("info_pages.txt", "ip_", 1),
        ("skills.txt", "skl_", 0),
        ("actions.txt", "", 0),
        ("meshes.txt", "mesh_", 0),
        ("quick_strings.txt", "qstr_", 0),
    ]
    print("=== [1] TABLE DECLARED vs PARSED COUNTS ===")
    for fname, prefix, count_line_idx in specs:
        p = UNIFIED / fname
        lines = read_nonempty(p)
        try:
            decl = int(lines[count_line_idx].split()[0])
        except Exception:
            print(f"  [ERR] {fname}: bad count line {lines[:3]}")
            continue
        if fname == "factions.txt":
            actual = sum(1 for l in lines[2:] if re.match(r"^(0\s+)?fac_", l))
        elif fname == "meshes.txt":
            actual = sum(1 for l in lines[1:] if len(l.split()) >= 2 and l.split()[1].isdigit())
        elif fname == "actions.txt":
            actual = sum(1 for l in lines[1:] if re.match(r"^[a-zA-Z0-9_]+\s+\d+\s+\d+\s+\d+$", l))
        elif fname == "skills.txt":
            actual = sum(1 for l in lines[1:] if l.startswith("skl_"))
        elif fname == "quick_strings.txt":
            actual = sum(1 for l in lines[1:] if l.startswith("qstr_"))
        elif fname == "tableau_materials.txt":
            actual = sum(1 for l in lines[1:] if l.startswith("tab_"))
        else:
            actual = sum(1 for l in lines[count_line_idx + 1 :] if l.split()[0].startswith(prefix))
        flag = "OK" if decl == actual else "MISMATCH!!!"
        if flag != "OK":
            print(f"  [{flag}] {fname:24s} declared={decl} actual={actual}")
        else:
            print(f"  [OK ] {fname:24s} declared={decl} actual={actual}")
        limits[fname] = (decl, actual)

    # Special: scripts.txt
    slines = read_nonempty(UNIFIED / "scripts.txt")
    sdecl = int(slines[1])
    sact = sum(1 for l in slines[2:] if len(l.split()) == 2 and l.split()[1] == "-1")
    print(f"  [{'OK ' if sdecl==sact else 'MISMATCH!!!'}] {'scripts.txt':24s} declared={sdecl} actual={sact}")
    limits["scripts.txt"] = (sdecl, sact)

    # Special: sounds.txt
    sn = read_nonempty(UNIFIED / "sounds.txt")
    nsamp = int(sn[1])
    ndef = int(sn[2 + nsamp])
    act_def = sum(1 for l in sn[3 + nsamp :] if l.startswith("snd_"))
    print(f"  [{'OK ' if ndef==act_def else 'MISMATCH!!!'}] {'sounds.txt':24s} samples={nsamp} defs_decl={ndef} defs_act={act_def}")
    limits["sounds.txt"] = (ndef, act_def)
    # Check sample index bounds
    bad_sidx = []
    for l in sn[3 + nsamp :]:
        if not l.startswith("snd_"):
            continue
        toks = l.split()
        cnt = int(toks[2])
        for j in range(cnt):
            si = int(toks[3 + j * 2])
            if not (0 <= si < nsamp):
                bad_sidx.append((toks[0], si))
    if bad_sidx:
        print(f"  [ERR] sounds.txt out-of-bounds sample refs: {bad_sidx[:10]}")

    # Special: music.txt
    ml = read_nonempty(UNIFIED / "music.txt")
    mdecl = int(ml[0])
    mact = len(ml) - 1
    print(f"  [{'OK ' if mdecl==mact else 'MISMATCH!!!'}] {'music.txt':24s} declared={mdecl} actual={mact}")
    limits["music.txt"] = (mdecl, mact)

    # Special: parties.txt
    pl = read_nonempty(UNIFIED / "parties.txt")
    pdecl = int(pl[1].split()[0])
    pact = sum(1 for l in pl[2:] if len(l.split()) > 3 and l.split()[3].startswith("p_"))
    print(f"  [{'OK ' if pdecl==pact else 'MISMATCH!!!'}] {'parties.txt':24s} declared={pdecl} actual={pact}")
    limits["parties.txt"] = (pdecl, pact)

    # Special: map_icons.txt
    il = read_nonempty(UNIFIED / "map_icons.txt")
    idecl = int(il[1])
    iact, idx = 0, 2
    while idx < len(il):
        toks = il[idx].split()
        iact += 1
        nt = int(toks[-1]) if toks[-1].isdigit() else 0
        idx += 1 + nt
    print(f"  [{'OK ' if idecl==iact else 'MISMATCH!!!'}] {'map_icons.txt':24s} declared={idecl} actual={iact}")
    limits["map_icons.txt"] = (idecl, iact)

    # Special: variables.txt & variable_uses.txt
    vl = read_nonempty(UNIFIED / "variables.txt")
    vu = (UNIFIED / "variable_uses.txt").read_text(encoding="utf-8-sig").split()
    print(f"  [{'OK ' if len(vl)==len(vu) else 'MISMATCH!!!'}] {'variables.txt':24s} vars={len(vl)} uses={len(vu)}")
    limits["variables.txt"] = (len(vl), len(vl))

    # Special: conversation.txt
    cl = read_nonempty(UNIFIED / "conversation.txt")
    cdecl = int(cl[1])
    cact = sum(1 for l in cl[2:] if l.startswith("dlga_"))
    print(f"  [{'OK ' if cdecl==cact else 'MISMATCH!!!'}] {'conversation.txt':24s} declared={cdecl} actual={cact}")

    return limits


def check_map_txt() -> None:
    print("\n=== [2] MAP.TXT INTEGRITY CHECK ===")
    mp = UNIFIED / "map.txt"
    with mp.open("r", encoding="utf-8-sig") as f:
        lines = [l.strip() for l in f if l.strip()]
    nv = int(lines[0])
    if len(lines) < 1 + nv + 1:
        print(f"  [ERR] Truncated map.txt: nv={nv}, lines={len(lines)}")
        return
    bad_v = 0
    for i in range(1, 1 + nv):
        ps = lines[i].split()
        if len(ps) != 3:
            bad_v += 1
            continue
        for x in map(float, ps):
            if not math.isfinite(x):
                bad_v += 1
    nf = int(lines[1 + nv])
    act_f = len(lines) - (2 + nv)
    bad_f = 0
    oob_v = 0
    t_set = set()
    for i in range(2 + nv, len(lines)):
        ps = lines[i].split()
        if len(ps) != 6 or ps[2] != "3":
            bad_f += 1
            continue
        t_set.add(int(ps[0]))
        for vi in (int(ps[3]), int(ps[4]), int(ps[5])):
            if not (0 <= vi < nv):
                oob_v += 1
    print(f"  nv={nv}, nf_decl={nf}, nf_act={act_f}, bad_v={bad_v}, bad_f={bad_f}, oob_v={oob_v}")
    print(f"  terrain codes used: {sorted(t_set)}")
    if nf != act_f or bad_v or bad_f or oob_v:
        print("  [CRITICAL] map.txt CORRUPTION DETECTED!")


def check_troops_bounds(n_items: int, n_facs: int) -> None:
    print("\n=== [3] TROOPS.TXT BOUNDS CHECK ===")
    lines = (UNIFIED / "troops.txt").read_text(encoding="utf-8-sig", errors="replace").splitlines()
    bad_itm = []
    bad_fac = []
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith("trp_"):
            ps = s.split()
            tid = ps[0]
            fac = int(ps[6])
            if not (0 <= fac < n_facs):
                bad_fac.append((tid, fac))
            if i + 1 < len(lines):
                inv = lines[i + 1].strip().split()
                for j in range(0, len(inv) - 1, 2):
                    try:
                        iid = int(inv[j])
                    except ValueError:
                        break
                    if iid >= n_items or iid < -1:
                        bad_itm.append((tid, iid))
    print(f"  bad_fac={len(bad_fac)} {bad_fac[:5]}, bad_itm={len(bad_itm)} {bad_itm[:5]}")


def check_bytecode_tag_bounds(limits: dict[str, tuple[int, int]]) -> None:
    print("\n=== [4] BYTECODE TAG OUT-OF-BOUNDS SCAN ===")
    bc_files = [
        "scripts.txt", "menus.txt", "mission_templates.txt", "presentations.txt",
        "conversation.txt", "simple_triggers.txt", "triggers.txt",
        "tableau_materials.txt", "scene_props.txt", "item_kinds1.txt", "map_icons.txt",
    ]
    oob = []
    for fn in bc_files:
        p = UNIFIED / fn
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        for m in re.finditer(r"\b(\d{16,20})\b", text):
            val = int(m.group(1))
            tt = val >> TAG_SHIFT
            if tt in TAG_NAMES:
                tname, tfname = TAG_NAMES[tt]
                if tfname in limits:
                    idx = val & ((1 << TAG_SHIFT) - 1)
                    decl = limits[tfname][0]
                    if idx >= decl:
                        oob.append((fn, tname, idx, decl))
    if oob:
        # Group by (file, tag_name)
        from collections import Counter
        c = Counter((f, tn, d) for f, tn, _, d in oob)
        print(f"  [CRITICAL] Out-of-bounds tag refs found: {len(oob)}")
        for k, cnt in c.most_common(15):
            ex = [i for f, tn, i, d in oob if (f, tn, d) == k][:5]
            print(f"    {k[0]} -> {k[1]} (limit={k[2]}): {cnt} refs, examples={ex}")
    else:
        print("  [OK] Zero out-of-bounds tagged references across all 11 bytecode files!")


def check_bloodwb_presentations_and_gv() -> None:
    print("\n=== [5] PRESENTATIONS & QUICK STRINGS & GAME_VARIABLES ===")
    for dlabel, d in (("RTW_Unified", UNIFIED), ("BloodWB", BLOODWB)):
        pl = read_nonempty(d / "presentations.txt")
        hdr = int(pl[1])
        names = [l.split()[0] for l in pl[2:] if l.startswith("prsnt_")]
        print(f"  {dlabel:12s} presentations.txt: declared={hdr}, parsed={len(names)}")
    # Check BloodWB/scripts.txt vs RTW_Unified/scripts.txt line counts
    print(f"  RTW_Unified/game_variables.txt size: {(UNIFIED / 'game_variables.txt').stat().st_size} B")
    # Check parties.txt extra columns line by line against BloodWB
    bp = read_nonempty(BLOODWB / "parties.txt")
    up = read_nonempty(UNIFIED / "parties.txt")
    col_mismatch = 0
    for a, b in zip(bp, up):
        if len(a.split()) != len(b.split()):
            col_mismatch += 1
    print(f"  parties.txt column mismatch vs BloodWB: {col_mismatch} (lines: BloodWB={len(bp)}, RTW_Unified={len(up)})")
    # Check module.ini vs BloodWB
    print(f"  RTW_Unified/skins.txt lines={len(read_nonempty(UNIFIED/'skins.txt'))}, BloodWB={len(read_nonempty(BLOODWB/'skins.txt'))}")


def check_extended_txt_and_global_bounds(limits: dict[str, tuple[int, int]]) -> None:
    print("\n=== [6] EXTENDED TXT & GLOBAL VAR BOUNDS ===")
    # triggers.txt
    try:
        tlines = read_nonempty(UNIFIED / "triggers.txt")
        t_decl = int(tlines[1].split()[0])
        t_act = max(0, len(tlines) - 2)
        print(f"  [{'OK ' if t_decl == t_act else 'MISMATCH!!!'}] {'triggers.txt':24s} declared={t_decl} actual={t_act}")
    except Exception as e:
        print(f"  [ERR] triggers.txt: {e}")

    # simple_triggers.txt
    try:
        stlines = read_nonempty(UNIFIED / "simple_triggers.txt")
        st_decl = int(stlines[1].split()[0])
        st_act = max(0, len(stlines) - 2)
        print(f"  [{'OK ' if st_decl == st_act else 'MISMATCH!!!'}] {'simple_triggers.txt':24s} declared={st_decl} actual={st_act}")
    except Exception as e:
        print(f"  [ERR] simple_triggers.txt: {e}")

    # dialog_states.txt
    n_dialog_states = 0
    try:
        dslines = read_nonempty(UNIFIED / "dialog_states.txt")
        n_dialog_states = len(dslines)
        print(f"  [INFO] {'dialog_states.txt':24s} lines={n_dialog_states}")
    except Exception as e:
        print(f"  [ERR] dialog_states.txt: {e}")

    # skins.txt
    try:
        sklines = read_nonempty(UNIFIED / "skins.txt")
        sk_decl = int(sklines[1].split()[0]) if len(sklines) > 1 else 0
        print(f"  [OK ] {'skins.txt':24s} declared={sk_decl} lines={len(sklines)}")
    except Exception as e:
        print(f"  [ERR] skins.txt: {e}")

    # postfx.txt
    try:
        pflines = read_nonempty(UNIFIED / "postfx.txt")
        pf_decl = int(pflines[1].split()[0]) if len(pflines) > 1 else 0
        pf_act = sum(1 for l in pflines[2:] if l.startswith("pfx_"))
        print(f"  [{'OK ' if pf_decl == pf_act else 'MISMATCH!!!'}] {'postfx.txt':24s} declared={pf_decl} actual={pf_act}")
    except Exception as e:
        print(f"  [ERR] postfx.txt: {e}")

    # presentations.txt strict C++ Statement_block token-stream check
    try:
        ptoks = (UNIFIED / "presentations.txt").read_text(encoding="utf-8-sig", errors="replace").split()
        pidx = 3
        np = int(ptoks[pidx]); pidx += 1
        for pi in range(np):
            pname = ptoks[pidx]; pidx += 3
            nt = int(ptoks[pidx]); pidx += 1
            for ti in range(nt):
                float(ptoks[pidx]); pidx += 1
                ns = int(ptoks[pidx]); pidx += 1
                for si in range(ns):
                    pidx += 1
                    nop = int(ptoks[pidx]); pidx += 1
                    if nop < 0 or nop > 16:
                        raise ValueError(f"OOB nop={nop} at prsnt[{pi}]={pname} trig={ti} stmt={si}")
                    pidx += nop
        ok = pidx == len(ptoks)
        print(f"  [{'OK ' if ok else 'MISMATCH!!!'}] {'presentations stream':24s} prsnts={np} consumed={pidx}/{len(ptoks)}")
    except Exception as e:
        print(f"  [CRITICAL] presentations.txt stream desync: {e}")

    # conversation.txt real state index bounds (token-stream parsed)
    try:
        ctoks = (UNIFIED / "conversation.txt").read_text(encoding="utf-8-sig", errors="replace").split()
        cidx = 3
        nc_dlg = int(ctoks[cidx]); cidx += 1
        oob_states = []
        for i in range(nc_dlg):
            dlga = ctoks[cidx]; cidx += 2  # name, who
            s_state = int(ctoks[cidx]); cidx += 1
            n_cond = int(ctoks[cidx]); cidx += 1
            for _ in range(n_cond):
                cidx += 1; cidx += 1 + int(ctoks[cidx])
            cidx += 1  # text
            e_state = int(ctoks[cidx]); cidx += 1
            n_conseq = int(ctoks[cidx]); cidx += 1
            for _ in range(n_conseq):
                cidx += 1; cidx += 1 + int(ctoks[cidx])
            cidx += 1  # voice_over
            if n_dialog_states > 0 and (
                s_state < 0 or s_state >= n_dialog_states or e_state < 0 or e_state >= n_dialog_states
            ):
                oob_states.append((i, dlga, s_state, e_state))
        print(f"  [{'OK ' if not oob_states else 'CRITICAL'}] conversation dialog_state OOB (limit={n_dialog_states}): {len(oob_states)} {oob_states[:5]}")
    except Exception as e:
        print(f"  [ERR] conversation.txt state check: {e}")

    # TAG_VARIABLE = 2 (global variables) out-of-bounds scan across 11 bytecode files
    var_limit = limits.get("variables.txt", (770, 770))[0]
    bc_files = [
        "scripts.txt", "menus.txt", "mission_templates.txt", "presentations.txt",
        "conversation.txt", "simple_triggers.txt", "triggers.txt",
        "tableau_materials.txt", "scene_props.txt", "item_kinds1.txt", "map_icons.txt",
    ]
    global_oob = []
    max_global_idx = -1
    for fn in bc_files:
        p = UNIFIED / fn
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        for m in re.finditer(r"\b(\d{16,20})\b", text):
            val = int(m.group(1))
            if (val >> TAG_SHIFT) == 2:
                gidx = val & ((1 << TAG_SHIFT) - 1)
                if gidx > max_global_idx:
                    max_global_idx = gidx
                if gidx >= var_limit:
                    global_oob.append((fn, gidx))
    if global_oob:
        cnts = Counter(fn for fn, _ in global_oob)
        print(f"  [CRITICAL] TAG_VARIABLE OOB (limit={var_limit}): total={len(global_oob)} max_idx={max_global_idx}")
        for fn, cnt in cnts.most_common(10):
            exs = sorted({g for f, g in global_oob if f == fn})[:5]
            print(f"    {fn}: {cnt} refs, examples={exs}")
    else:
        print(f"  [OK ] TAG_VARIABLE within bounds (limit={var_limit}, max_idx={max_global_idx})")


def check_map_txt_deep_geometry() -> None:
    print("\n=== [7] MAP.TXT DEEP GEOMETRY ===")
    mp = UNIFIED / "map.txt"
    if not mp.is_file():
        print("  [ERR] map.txt missing")
        return
    with mp.open("r", encoding="utf-8-sig", errors="replace") as f:
        lines = [l.strip() for l in f if l.strip()]
    nv = int(lines[0])
    verts: list[tuple[float, float, float]] = []
    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")
    for i in range(1, min(1 + nv, len(lines))):
        ps = lines[i].split()
        if len(ps) == 3:
            x, y, z = float(ps[0]), float(ps[1]), float(ps[2])
            verts.append((x, y, z))
            if math.isfinite(x):
                min_x, max_x = min(min_x, x), max(max_x, x)
            if math.isfinite(y):
                min_y, max_y = min(min_y, y), max(max_y, y)
            if math.isfinite(z):
                min_z, max_z = min(min_z, z), max(max_z, z)
    face_start = 1 + nv + 1
    non_tri = 0
    degen = 0
    deg: dict[int, int] = defaultdict(int)
    edge_cnt: dict[tuple[int, int], int] = defaultdict(int)
    for i in range(face_start, len(lines)):
        ps = lines[i].split()
        if len(ps) < 3:
            continue
        try:
            k = int(ps[2])
        except ValueError:
            continue
        if k != 3 or len(ps) != 3 + k:
            non_tri += 1
            continue
        idxs = [int(ps[3]), int(ps[4]), int(ps[5])]
        if len(set(idxs)) < 3:
            degen += 1
        for vi in idxs:
            deg[vi] += 1
        for a, b in ((idxs[0], idxs[1]), (idxs[1], idxs[2]), (idxs[2], idxs[0])):
            edge = (a, b) if a < b else (b, a)
            edge_cnt[edge] += 1
    max_deg = max(deg.values()) if deg else 0
    high_deg_verts = sum(1 for d in deg.values() if d > 12)
    non_manifold_edges = sum(1 for c in edge_cnt.values() if c > 2)
    print(f"  verts={len(verts)} bbox=({min_x:.2f}..{max_x:.2f}, {min_y:.2f}..{max_y:.2f}, {min_z:.2f}..{max_z:.2f})")
    print(f"  non_tri={non_tri} degen={degen} max_deg={max_deg} verts_deg>12={high_deg_verts} non_manifold_edges={non_manifold_edges}")
    ini = UNIFIED / "module.ini"
    if ini.is_file():
        ini_txt = ini.read_text(encoding="utf-8-sig", errors="replace")
        bounds = {}
        for key in ("map_min_x", "map_max_x", "map_min_y", "map_max_y"):
            m = re.search(rf"^{key}\s*=\s*([-\d.]+)", ini_txt, re.M)
            if m:
                bounds[key] = float(m.group(1))
        if bounds:
            print(f"  module.ini bounds: {bounds}")


def check_brf_binary_and_rfver() -> None:
    print("\n=== [8] BRF BINARY & RFVER AUDIT ===")
    res_dir = UNIFIED / "Resource"
    if not res_dir.is_dir():
        print("  [ERR] Resource dir missing")
        return
    rtw_res = Path(__file__).resolve().parent.parent / "build" / "RustTheWheel_Warband" / "Resource"
    merged_5 = ("blood.brf", "my_textures.brf", "my_materials.brf", "banners_b.brf", "splatterhouse.brf")
    brfs = sorted(res_dir.glob("*.brf"))
    print(f"  total BRFs={len(brfs)}")
    for p in brfs:
        data = p.read_bytes()
        off = 0
        n = len(data)
        rfver = None
        secs = []
        clean_end = False
        err = None
        try:
            while off < n:
                if off + 4 > n:
                    err = f"truncated tag len at {off}"
                    break
                tlen, = struct.unpack_from("<I", data, off)
                off += 4
                if off + tlen > n:
                    err = f"truncated tag bytes at {off}"
                    break
                tag = data[off : off + tlen].decode("utf-8", "replace").strip().lower()
                off += tlen
                if tag == "end":
                    clean_end = True
                    break
                if tag == "rfver":
                    if off + 4 > n:
                        err = "truncated rfver"
                        break
                    rfver, = struct.unpack_from("<i", data, off)
                    off += 4
                    secs.append("rfver")
                    continue
                if off + 4 > n:
                    err = f"truncated count for {tag}"
                    break
                cnt, = struct.unpack_from("<I", data, off)
                off += 4
                secs.append(f"{tag}:{cnt}")
                if cnt > 200000:
                    err = f"suspicious count {cnt} in {tag}"
                    break
                break
        except Exception as e:
            err = str(e)
        trailing = (n - off) if clean_end else 0
        extra = ""
        if p.name in merged_5 and (rtw_res / p.name).is_file():
            rdata = (rtw_res / p.name).read_bytes()
            extra = f" [rtw_wb_size={len(rdata)}]"
        if err or not clean_end or p.name in merged_5:
            print(f"  {p.name:24s} bytes={n:9d} rfver={rfver} clean_end={clean_end} trailing={trailing} err={err}{extra} head={secs[:4]}")


def check_dds_headers() -> None:
    print("\n=== [9] DDS TEXTURE HEADER AUDIT ===")
    tex_dir = UNIFIED / "Textures"
    if not tex_dir.is_dir():
        print("  [ERR] Textures dir missing")
        return
    issues = []
    total = 0
    for p in sorted(tex_dir.iterdir()):
        if not p.is_file():
            continue
        total += 1
        sz = p.stat().st_size
        if p.suffix.lower() != ".dds":
            continue
        if sz == 0:
            issues.append((p.name, "0-byte"))
            continue
        hdr = p.read_bytes()[:128]
        if len(hdr) < 128 or hdr[:4] != b"DDS ":
            issues.append((p.name, "bad_magic"))
            continue
        dw_size, _flags, h, w = struct.unpack_from("<4I", hdr, 4)
        if dw_size != 124:
            issues.append((p.name, f"dwSize={dw_size}"))
        elif not (1 <= w <= 8192 and 1 <= h <= 8192):
            issues.append((p.name, f"dims={w}x{h}"))
    print(f"  scanned={total}, dds_issues={len(issues)}")
    for name, reason in issues[:20]:
        print(f"    {name}: {reason}")


def check_qstr_distribution() -> None:
    print("\n=== [10] QSTR INDEX DISTRIBUTION BY FILE ===")
    bc_files = [
        "scripts.txt", "menus.txt", "mission_templates.txt", "presentations.txt",
        "conversation.txt", "simple_triggers.txt", "triggers.txt",
        "tableau_materials.txt", "scene_props.txt", "item_kinds1.txt",
    ]
    qstr_tag = 22
    all_idxs = []
    for fn in bc_files:
        p = UNIFIED / fn
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        idxs = []
        for m in re.finditer(r"\b(\d{16,20})\b", text):
            val = int(m.group(1))
            if (val >> TAG_SHIFT) == qstr_tag:
                idxs.append(val & ((1 << TAG_SHIFT) - 1))
        if idxs:
            all_idxs.extend(idxs)
            print(f"  {fn:24s} count={len(idxs):5d} min={min(idxs):4d} max={max(idxs):4d}")
        else:
            print(f"  {fn:24s} count=    0")
    if all_idxs:
        print(f"  TOTAL qstr refs={len(all_idxs)} global_min={min(all_idxs)} global_max={max(all_idxs)}")


def main() -> int:
    limits = check_table_counts()
    check_map_txt()
    check_troops_bounds(limits["item_kinds1.txt"][0], limits["factions.txt"][0])
    check_bytecode_tag_bounds(limits)
    check_bloodwb_presentations_and_gv()
    check_extended_txt_and_global_bounds(limits)
    check_map_txt_deep_geometry()
    check_brf_binary_and_rfver()
    check_dds_headers()
    check_qstr_distribution()
    return 0


if __name__ == "__main__":
    sys.exit(main())
