#!/usr/bin/env python3
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOODWB = Path('/agent_data/GOG Games/Mount Blade Warband/game/Modules/BloodWB')
RTW_BASE = Path('/agent_data/GOG Games/Mount Blade Warband/game/Modules/RustTheWheel')
NATIVE_1174 = ROOT / 'Native_1174'
TARGETS = [
    ROOT / 'build' / 'RTW_Unified',
    Path('/agent_data/GOG Games/Mount Blade Warband/game/Modules/RTW_Unified'),
]
BACKUP = ROOT / 'build' / '_phase6d_backup'

EXTRA_QSTR_TEXT = {
    'qstr_ironflesh': 'ironflesh',
    'qstr_leadership': 'leadership',
    'qstr_power_strike': 'power_strike',
    'qstr_horse_archery': 'horse_archery',
    'qstr_power_throw': 'power_throw',
    'qstr_riding': 'riding',
    'qstr_power_draw': 'power_draw',
    'qstr_trade': 'trade',
    'qstr_weapon_master': 'weapon_master',
    'qstr_tactics': 'tactics',
    'qstr_engineer': 'engineer',
    'qstr_shield': 'shield',
    'qstr_athletics': 'athletics',
    'qstr_inventory_management': 'inventory_management',
    'qstr_persuasion': 'persuasion',
    'qstr_Calculating_value_of': 'Calculating_value_of_original_items!',
    'qstr_A_{reg3?daughter:son': (
        'A_{reg3?daughter:son}_of_unknown_peasant_parents,_abandoned_at_a_church_in_infancy.'
        '_Raised_and_educated_by_the_priests_in_the_church_library,_faith_became_part_of_your_blood.'
    ),
    'qstr_As_a_{reg3?girl:boy}_grow': (
        'As_a_{reg3?girl:boy}_growing_out_of_childhood,_you_joined_the_local_church_choir,'
        '_where_your_voice_and_talent_brought_you_to_the_front_before_admiring_crowds.'
    ),
    'qstr_Though_the_distinction_felt_s': (
        'Though_the_distinction_felt_sudden_to_you,_somewhere_along_the_way_you_had_become_a_{s13}.'
        '_After_your_lord_was_assassinated_in_a_coup,_you_set_out_to_seek_your_own_destiny.'
    ),
    'qstr_Though_the_distinction_felt_su': (
        'Though_the_distinction_felt_sudden_to_you,_somewhere_along_the_way_you_had_become_a_{s13}.'
        '_Seduced_and_bitten_on_the_shoulder,_you_awoke_as_an_undead_creature_thirsting_for_human_blood.'
    ),
    'qstr_Though_the_distinction_felt_sud': (
        'Though_the_distinction_felt_sudden_to_you,_somewhere_along_the_way_you_had_become_a_{s13}.'
        '_Seduced_and_bitten_on_the_shoulder,_you_awoke_as_an_undead_creature_thirsting_for_human_blood.'
    ),
    'qstr_Though_the_distinction_felt_sudd': (
        'Though_the_distinction_felt_sudden_to_you,_somewhere_along_the_way_you_had_become_a_{s13}.'
        '_Attacked_by_a_giant_wolf_one_night,_your_wounds_healed_unnaturally_as_claws_and_yellow_eyes_emerged.'
    ),
    'qstr_Though_the_distinction_felt_sudde': (
        'Though_the_distinction_felt_sudden_to_you,_somewhere_along_the_way_you_had_become_a_{s13}.'
        '_In_and_out_of_prison_since_youth,_you_lived_outside_the_law_by_the_motto_that_whatever_does_not_kill_you_makes_you_stronger.'
    ),
    'qstr_Though_the_distinction_felt_sudden': (
        'Though_the_distinction_felt_sudden_to_you,_somewhere_along_the_way_you_had_become_a_{s13}.'
        '_Drawn_to_the_secrets_of_death_and_necromancy,_you_raised_an_undead_host_to_harvest_the_battlefields.'
    ),
}


def read_nonempty(p):
    return [l.strip() for l in p.read_text(encoding='utf-8-sig', errors='replace').splitlines() if l.strip()]


def build_quick_strings():
    b_entries = read_nonempty(BLOODWB / 'quick_strings.txt')[1:]
    r_entries = read_nonempty(RTW_BASE / 'quick_strings.txt')[1:]
    n_entries = read_nonempty(NATIVE_1174 / 'quick_strings.txt')[1:]
    cn_s_lines = read_nonempty(BLOODWB / 'languages' / 'cn_s' / 'quick_strings.csv')

    b_map = {l.split(None, 1)[0]: l for l in b_entries}
    r_map = {l.split(None, 1)[0]: l for l in r_entries}
    n_map = {l.split(None, 1)[0]: l for l in n_entries}
    cn_s_keys = [l.split('|', 1)[0].lstrip('\ufeff') for l in cn_s_lines if '|' in l]

    for i in range(60):
        assert b_entries[i].split()[0] == r_entries[i].split()[0] == cn_s_keys[i], f'mismatch at {i}'

    # Exact BloodWB 575-entry qstr layout:
    #   0..62   : BloodWB presentations (63)
    #   63..254 : cn_s[60..251] (192, includes 15 extra skill names in game_get_item_extra_text)
    #   255..257: player_get_value_of_original_items + use_item gate strings (3)
    #   258..574: cn_s[252..568] (317, includes 8 extra character background strings)
    keys = (
        [l.split(None, 1)[0] for l in b_entries]
        + cn_s_keys[60:252]
        + ['qstr_Calculating_value_of', 'qstr_{s7}_opened_the_gate', 'qstr_{s7}_closed_the_gate']
        + cn_s_keys[252:]
    )
    assert len(keys) == 575, f'expected 575 quick_strings, got {len(keys)}'

    merged_qs = []
    for k in keys:
        if k in b_map:
            merged_qs.append(b_map[k])
        elif k in r_map:
            merged_qs.append(r_map[k])
        elif k in n_map:
            merged_qs.append(n_map[k])
        elif k in EXTRA_QSTR_TEXT:
            merged_qs.append(f'{k} {EXTRA_QSTR_TEXT[k]}')
        else:
            raise ValueError(f'Missing English fallback for quick_string key: {k}')
    return merged_qs


def recount_trigger_line(line):
    toks = line.split()
    interval = toks[0]
    decl_n = int(toks[1])
    idx = 2
    actual_n = 0
    while idx < len(toks):
        op = int(toks[idx]); idx += 1
        nop = int(toks[idx]); idx += 1
        if nop < 0 or nop > 16 or idx + nop > len(toks):
            raise ValueError(f'Malformed statement in presentation trigger: op={op} nop={nop} rem={len(toks)-idx}')
        idx += nop
        actual_n += 1
    if decl_n != actual_n:
        fixed = f'{interval}  {actual_n} ' + ' '.join(toks[2:])
        return fixed, (decl_n, actual_n)
    return line, None


def validate_presentations_stream(text):
    toks = text.split()
    idx = 0
    assert toks[idx:idx + 3] == ['presentationsfile', 'version', '1']
    idx += 3
    n_prsnt = int(toks[idx]); idx += 1
    for pi in range(n_prsnt):
        name = toks[idx]; idx += 1
        int(toks[idx]); idx += 1
        int(toks[idx]); idx += 1
        n_trig = int(toks[idx]); idx += 1
        for ti in range(n_trig):
            float(toks[idx]); idx += 1
            n_stmt = int(toks[idx]); idx += 1
            for si in range(n_stmt):
                int(toks[idx]); idx += 1
                nop = int(toks[idx]); idx += 1
                assert 0 <= nop <= 16, f'OOB nop={nop} at prsnt[{pi}]={name} trig={ti} stmt={si}'
                idx += nop
    assert idx == len(toks), f'presentations.txt token mismatch: consumed {idx}/{len(toks)}'
    return n_prsnt, idx


def build_presentations():
    src = BACKUP / 'presentations.txt' if (BACKUP / 'presentations.txt').is_file() else BLOODWB / 'presentations.txt'
    lines = src.read_text(encoding='utf-8-sig', errors='replace').splitlines()
    out = lines[:2]
    i = 2
    prsnt_count = 0
    fixes = []
    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        if not s:
            out.append(raw)
            i += 1
            continue
        if s.startswith('prsnt_'):
            parts = s.split()
            name = parts[0]
            decl_trigs = int(parts[3])
            # Collect trigger lines immediately following before next blank or prsnt_
            trig_lines = []
            j = i + 1
            while j < len(lines) and lines[j].strip() and not lines[j].strip().startswith('prsnt_'):
                trig_lines.append(lines[j])
                j += 1
            if decl_trigs > 0 and len(trig_lines) == 0:
                fixes.append(f'DROPPED orphaned header at L{i + 1}: {s}')
                i = j
                continue
            assert len(trig_lines) == decl_trigs, f'L{i + 1} {name}: decl_trigs={decl_trigs} != actual={len(trig_lines)}'
            out.append(raw)
            for ti, tl in enumerate(trig_lines):
                fixed_tl, changed = recount_trigger_line(tl)
                if changed:
                    fixes.append(f'FIXED {name} trig#{ti}: n_stmt {changed[0]} -> {changed[1]}')
                out.append(fixed_tl)
            prsnt_count += 1
            i = j
        else:
            raise ValueError(f'Unexpected line L{i + 1}: {raw[:80]}')

    out[1] = f' {prsnt_count}'
    text = '\n'.join(out) + '\n'
    n_p, n_toks = validate_presentations_stream(text)
    return text, n_p, n_toks, fixes


def fix_map_joker_hang():
    src = BACKUP / 'map.txt' if (BACKUP / 'map.txt').is_file() else TARGETS[0] / 'map.txt'
    lines = src.read_text(encoding='utf-8-sig', errors='replace').splitlines()
    nv = int(lines[0].strip())
    nf = int(lines[1 + nv].strip())
    head = lines[:2 + nv]
    face_lines = lines[2 + nv:2 + nv + nf]
    assert len(face_lines) == nf, f'map.txt face count mismatch: {len(face_lines)} != {nf}'

    # Convert all terrain=7 (rt_bridge joker_region, which triggers O(2^N) DFS hang
    # in rglManifold::find_region_with_tag_for_joker_region) to terrain=5 (rt_desert,
    # passable sandy shoal). Fill both triangles of each lane quad to eliminate
    # diagonal pinches, and remap stray SW land terrain=5 to terrain=2 (rt_steppe)
    # so terrain=5 is 100% exclusive to the 4 Thinny Atlantic lanes.
    out_faces = [l.split() for l in face_lines]
    converted_lanes = 0
    remapped_sw_desert = 0
    for qi in range(0, nf - 1, 2):
        t0 = int(out_faces[qi][0])
        t1 = int(out_faces[qi + 1][0])
        if t0 == 7 or t1 == 7:
            if t0 in (0, 7, 15):
                out_faces[qi][0] = '5'
                converted_lanes += 1
            if t1 in (0, 7, 15):
                out_faces[qi + 1][0] = '5'
                converted_lanes += 1
        else:
            if t0 == 5:
                out_faces[qi][0] = '2'
                remapped_sw_desert += 1
            if t1 == 5:
                out_faces[qi + 1][0] = '2'
                remapped_sw_desert += 1

    # Verify zero terrain=7 remains
    rem7 = sum(1 for f in out_faces if int(f[0]) == 7)
    assert rem7 == 0, f'terrain=7 still remaining: {rem7}'
    out_text = '\n'.join(head + [' '.join(f) for f in out_faces]) + '\n'
    return out_text, converted_lanes, remapped_sw_desert


def fix_scripts_thinny_speed():
    src = TARGETS[0] / 'scripts.txt'
    lines = src.read_text(encoding='utf-8-sig', errors='replace').splitlines()
    changed = False
    for i, l in enumerate(lines):
        if l.strip() == 'game_get_party_speed_multiplier -1' and i + 1 < len(lines):
            old = '31 2 1224979098644774913 7 2075 1 300'
            new = '31 2 1224979098644774913 5 2075 1 300'
            if old in lines[i + 1]:
                lines[i + 1] = lines[i + 1].replace(old, new)
                changed = True
            else:
                assert new in lines[i + 1], f'Unexpected game_get_party_speed_multiplier body: {lines[i + 1]}'
            break
    return '\n'.join(lines) + '\n', changed


def fix_parties_on_passable_land(map_text):
    from collections import defaultdict, deque

    mlines = map_text.splitlines()
    nv = int(mlines[0].strip())
    nf = int(mlines[1 + nv].strip())
    verts = [tuple(map(float, l.split())) for l in mlines[1:1 + nv]]
    xs = sorted({round(v[0], 4) for v in verts})
    ys = sorted({round(v[1], 4) for v in verts})
    min_x, max_x = xs[0], xs[-1]
    min_y, max_y = ys[0], ys[-1]
    W, H = len(xs), len(ys)
    faces = [l.split() for l in mlines[2 + nv:2 + nv + nf]]

    # Build edge-adjacency to find the main connected passable super-component (comp#0)
    PASSABLE = {2, 3, 4, 5, 10, 11, 12, 13}
    PURE_LAND = {2, 3, 4, 10, 11, 12, 13}
    e2f = defaultdict(list)
    ft = [int(f[0]) for f in faces]
    for fi, f in enumerate(faces):
        v0, v1, v2 = int(f[3]), int(f[4]), int(f[5])
        for a, b in ((v0, v1), (v1, v2), (v2, v0)):
            e2f[(min(a, b), max(a, b))].append(fi)
    adj = [[] for _ in range(nf)]
    for fs in e2f.values():
        if len(fs) == 2:
            adj[fs[0]].append(fs[1])
            adj[fs[1]].append(fs[0])
    comp = [-1] * nf
    best_cid, best_sz = -1, 0
    cid = 0
    for fi in range(nf):
        if ft[fi] in PASSABLE and comp[fi] == -1:
            q = deque([fi])
            comp[fi] = cid
            sz = 0
            while q:
                u = q.popleft()
                sz += 1
                for v in adj[u]:
                    if ft[v] in PASSABLE and comp[v] == -1:
                        comp[v] = cid
                        q.append(v)
            if sz > best_sz:
                best_sz = sz
                best_cid = cid
            cid += 1

    # Safe quad centers inside comp#best_cid with 1-cell margin from map edge
    safe_land_pts = []
    safe_lane_pts = []
    dx = (max_x - min_x) / (W - 1)
    dy = (max_y - min_y) / (H - 1)
    for gy in range(1, H - 2):
        for gx in range(1, W - 2):
            qi = (gy * (W - 1) + gx) * 2
            t0, t1 = ft[qi], ft[qi + 1]
            c0, c1 = comp[qi], comp[qi + 1]
            if c0 == best_cid and c1 == best_cid:
                cx = min_x + (gx + 0.5) * dx
                cy = min_y + (gy + 0.5) * dy
                if t0 in PURE_LAND and t1 in PURE_LAND:
                    safe_land_pts.append((cx, cy))
                elif t0 == 5 and t1 == 5:
                    safe_lane_pts.append((cx, cy))

    def quad_info(x, y):
        if not (min_x + dx <= x <= max_x - dx and min_y + dy <= y <= max_y - dy):
            return None
        gx = min(W - 2, max(0, int((x - min_x) / (max_x - min_x) * (W - 1))))
        gy = min(H - 2, max(0, int((y - min_y) / (max_y - min_y) * (H - 1))))
        qi = (gy * (W - 1) + gx) * 2
        return (ft[qi], ft[qi + 1], comp[qi], comp[qi + 1])

    def nearest_pt(x, y, pts):
        return min(pts, key=lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2)

    src = BACKUP / 'parties.txt' if (BACKUP / 'parties.txt').is_file() else TARGETS[0] / 'parties.txt'
    lines = src.read_text(encoding='utf-8-sig', errors='replace').splitlines()
    out = []
    moved = []
    for l in lines:
        toks = l.split()
        if len(toks) >= 20 and toks[3].startswith('p_'):
            pid = toks[3]
            flags = int(toks[5])
            is_disabled = bool(flags & 0x100)
            x, y = float(toks[14]), float(toks[15])
            is_spawn = pid.endswith('_spawn_point') and pid != 'p_spawn_points_end'
            is_bridge = pid.startswith('p_bridge_')
            if (not is_disabled) or is_spawn:
                qi = quad_info(x, y)
                if is_bridge:
                    ok = qi is not None and qi[0] in PASSABLE and qi[1] in PASSABLE and qi[2] == best_cid and qi[3] == best_cid
                    if not ok:
                        nx, ny = nearest_pt(x, y, safe_lane_pts or safe_land_pts)
                        for ci in (14, 16, 18):
                            toks[ci] = f'{nx:.6f}'
                            toks[ci + 1] = f'{ny:.6f}'
                        moved.append((pid, (x, y), (nx, ny)))
                        l = ' ' + ' '.join(toks) + ' '
                else:
                    ok = qi is not None and qi[0] in PURE_LAND and qi[1] in PURE_LAND and qi[2] == best_cid and qi[3] == best_cid
                    if not ok:
                        nx, ny = nearest_pt(x, y, safe_land_pts)
                        for ci in (14, 16, 18):
                            toks[ci] = f'{nx:.6f}'
                            toks[ci + 1] = f'{ny:.6f}'
                        moved.append((pid, (x, y), (nx, ny)))
                        l = ' ' + ' '.join(toks) + ' '
        out.append(l)
    return '\n'.join(out) + '\n', moved


def main():
    BACKUP.mkdir(parents=True, exist_ok=True)
    for fn in ('quick_strings.txt', 'presentations.txt', 'map.txt', 'scripts.txt', 'parties.txt'):
        src, dst = TARGETS[0] / fn, BACKUP / fn
        if not dst.exists() and src.is_file():
            shutil.copy2(src, dst)

    merged_qs = build_quick_strings()
    qs_text = str(len(merged_qs)) + '\n' + '\n'.join(merged_qs) + '\n'
    print(f'quick_strings.txt: reconstructed {len(merged_qs)} entries (0..{len(merged_qs)-1})')

    p_text, n_p, n_toks, p_fixes = build_presentations()
    print(f'presentations.txt: validated {n_p} presentations ({n_toks}/{n_toks} tokens)')
    for fx in p_fixes:
        print(f'  - {fx}')

    map_text, conv_lanes, remap_sw = fix_map_joker_hang()
    print(f'map.txt: replaced all terrain=7 joker faces -> terrain=5 ({conv_lanes} lane tris, {remap_sw} SW desert->steppe, remaining t7=0)')

    scr_text, scr_changed = fix_scripts_thinny_speed()
    print(f'scripts.txt: game_get_party_speed_multiplier terrain check -> 5 (updated={scr_changed})')

    parties_text, moved_parties = fix_parties_on_passable_land(map_text)
    print(f'parties.txt: snapped {len(moved_parties)} OOB/water/mountain/border parties onto safe connected land')
    for pid, (ox, oy), (nx, ny) in moved_parties[:15]:
        print(f'  - {pid}: ({ox:.2f}, {oy:.2f}) -> ({nx:.2f}, {ny:.2f})')
    if len(moved_parties) > 15:
        print(f'  ... (+{len(moved_parties) - 15} more)')

    for tdir in TARGETS:
        if tdir.is_dir():
            (tdir / 'quick_strings.txt').write_text(qs_text, encoding='utf-8')
            (tdir / 'presentations.txt').write_text(p_text, encoding='utf-8')
            (tdir / 'map.txt').write_text(map_text, encoding='utf-8')
            (tdir / 'scripts.txt').write_text(scr_text, encoding='utf-8')
            (tdir / 'parties.txt').write_text(parties_text, encoding='utf-8')
            print(f'SYNCED: {tdir}')

    return subprocess.call([sys.executable, str(ROOT / 'tools' / 'diagnose_rtw_unified_crash.py')])


if __name__ == '__main__':
    sys.exit(main())
