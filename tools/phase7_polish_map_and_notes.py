#!/usr/bin/env python3
import shutil, sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.opcode_common import load_known_opcodes, resolve_header_operations_path
from tools.verify_checks import check_A

BUILD = ROOT / 'build' / 'RTW_Unified'
LIVE = Path('/agent_data/GOG Games/Mount Blade Warband/game/Modules/RTW_Unified')
BACKUP = ROOT / 'build' / '_phase7_backup'
RT_WATER, RT_MTN, RT_STEPPE, RT_PLAIN, RT_SNOW, RT_SEA, RT_FORD = 0, 1, 2, 3, 4, 5, 7
LAND = {1, 2, 3, 4, 10, 11, 12}
OX0, OX1, OY0, OY1 = -285.0, 285.0, -170.0, 170.0
OW, OH = 248, 148
NL = chr(10)

def tag(tt, idx):
    return (tt << 56) | idx

def enc(op, *ps):
    return [str(op), str(len(ps))] + [str(p) for p in ps]

def load_ops():
    kn = load_known_opcodes(resolve_header_operations_path(None))
    return {k: (int(v[0]) if isinstance(v, tuple) else int(v)) for k, v in kn.items() if isinstance(k, str)}

def polish_map(src_p, dst_p):
    with src_p.open('r', encoding='utf-8-sig') as f:
        nv = int(f.readline())
        vs = [tuple(map(float, f.readline().split())) for _ in range(nv)]
        nf = int(f.readline())
        fs = [tuple(map(int, f.readline().split())) for _ in range(nf)]
    xs = sorted({round(v[0], 3) for v in vs})
    ys = sorted({round(v[1], 3) for v in vs})
    iw, ih = len(xs), len(ys)
    ix0, ix1, iy0, iy1 = xs[0], xs[-1], ys[0], ys[-1]
    idx_s, idy_s = (ix1 - ix0) / (iw - 1), (iy1 - iy0) / (ih - 1)
    it = [[RT_WATER] * iw for _ in range(ih)]
    iz = [[max(0.0, vs[y * iw + x][2]) for x in range(iw)] for y in range(ih)]
    has_ford_7 = any(ps[0] == RT_FORD for ps in fs)
    for ps in fs:
        t, i0 = ps[0], ps[3]
        gx = max(0, min(iw - 1, int(round((vs[i0][0] - ix0) / idx_s))))
        gy = max(0, min(ih - 1, int(round((vs[i0][1] - iy0) / idy_s))))
        if has_ford_7:
            it[gy][gx] = RT_SEA if t == RT_FORD else (RT_PLAIN if t == RT_SEA else t)
        else:
            # Post-phase6d map: Thinny sea lanes are already terrain=5 (RT_SEA); preserve them!
            it[gy][gx] = RT_SEA if t == RT_SEA else t
    odx, ody = (OX1 - OX0) / (OW - 1), (OY1 - OY0) / (OH - 1)
    tg = [[RT_WATER] * OW for _ in range(OH)]
    zg = [[0.0] * OW for _ in range(OH)]
    for y in range(OH):
        wy = OY0 + y * ody
        sy = max(0, min(ih - 1, int(round((max(iy0, min(iy1, wy)) - iy0) / idy_s))))
        for x in range(OW):
            wx = OX0 + x * odx
            sx = max(0, min(iw - 1, int(round((max(ix0, min(ix1, wx)) - ix0) / idx_s))))
            tv, zv = it[sy][sx], iz[sy][sx]
            if tv == RT_SEA and (wx < ix0 or wx > ix1 or wy < iy0 or wy > iy1):
                tv, zv = RT_WATER, 0.0
            if (wy < iy0 and -100.0 < wx < 220.0) or wx > ix1:
                tv, zv = RT_WATER, 0.0
            if tv in LAND and (wx < ix0 or wy > iy1):
                zv = min(zv, 0.85)
            tg[y][x] = tv
            zg[y][x] = 0.0 if tv in (RT_WATER, RT_SEA) else zv
    for _ in range(2):
        nt = [r[:] for r in tg]
        for y in range(1, OH - 1):
            for x in range(1, OW - 1):
                if tg[y][x] == RT_SEA:
                    continue
                ln, wn, sl = 0, 0, RT_PLAIN
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx or dy:
                            v = tg[y + dy][x + dx]
                            if v in LAND:
                                ln += 1
                                sl = v
                            elif v == RT_WATER:
                                wn += 1
                if tg[y][x] == RT_WATER and ln >= 6:
                    nt[y][x] = sl
                elif tg[y][x] in LAND and wn >= 6:
                    nt[y][x] = RT_WATER
        tg = nt
    dist = [[99] * OW for _ in range(OH)]
    q = deque()
    for y in range(OH):
        for x in range(OW):
            if tg[y][x] in (RT_WATER, RT_SEA):
                dist[y][x] = 0
                q.append((x, y))
    while q:
        x, y = q.popleft()
        nd = dist[y][x] + 1
        if nd > 7:
            continue
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < OW and 0 <= ny < OH and dist[ny][nx] > nd:
                dist[ny][nx] = nd
                q.append((nx, ny))
    for y in range(OH):
        for x in range(OW):
            t, d = tg[y][x], dist[y][x]
            if t in (RT_WATER, RT_SEA):
                zg[y][x] = 0.0
            elif d == 1:
                zg[y][x] = min(zg[y][x], 0.14)
                if t in (RT_SNOW, 12, RT_MTN):
                    tg[y][x] = RT_PLAIN
            elif d == 2:
                zg[y][x] = min(zg[y][x], 0.34)
                if t in (RT_SNOW, 12):
                    tg[y][x] = RT_PLAIN
                if t == RT_MTN:
                    tg[y][x] = RT_STEPPE
            elif d == 3:
                zg[y][x] = min(zg[y][x], 0.68)
            elif d == 4:
                zg[y][x] = min(zg[y][x], 1.10)
            else:
                zg[y][x] = min(zg[y][x], 2.5 if t == RT_MTN else 1.3)
    for _ in range(5):
        nz = [r[:] for r in zg]
        for y in range(1, OH - 1):
            for x in range(1, OW - 1):
                if tg[y][x] in (RT_WATER, RT_SEA):
                    nz[y][x] = 0.0
                    continue
                nz[y][x] = (zg[y][x] * 2 + zg[y - 1][x] + zg[y + 1][x] + zg[y][x - 1] + zg[y][x + 1]) / 6.0
        zg = nz
    onv, onf = OW * OH, (OW - 1) * (OH - 1) * 2
    with dst_p.open('w', encoding='utf-8') as f:
        f.write(str(onv) + NL)
        for y in range(OH):
            wy = OY0 + y * ody
            for x in range(OW):
                f.write(f'{OX0 + x * odx:.6f} {wy:.6f} {zg[y][x]:.6f}' + NL)
        f.write(str(onf) + NL)
        for y in range(OH - 1):
            for x in range(OW - 1):
                v00, v10 = y * OW + x, y * OW + x + 1
                v01, v11 = v00 + OW, v00 + OW + 1
                ta, tb = tg[y][x], tg[y + 1][x + 1]
                cs = (tg[y][x], tg[y][x + 1], tg[y + 1][x], tg[y + 1][x + 1])
                if sum(1 for c in cs if c == RT_SEA) >= 2:
                    ta = tb = RT_SEA
                f.write(f'{ta} 0 3 {v00} {v10} {v11}' + NL)
                f.write(f'{tb} 0 3 {v00} {v11} {v01}' + NL)
    return onv, onf

def patch_ini(p):
    targets = {
        'auto_create_note_indices': '1',
        'map_min_x': '-225',
        'map_max_x': '225',
        'map_min_y': '-110',
        'map_max_y': '110',
        'map_max_distance': '175.0',
    }
    seen = set()
    out = []
    for line in p.read_text(encoding='utf-8-sig').splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            k = line.split('=', 1)[0].strip()
            if k in targets:
                out.append(f'{k} = {targets[k]}')
                seen.add(k)
                continue
        out.append(line)
    for k, v in targets.items():
        if k not in seen:
            out.append(f'{k} = {v}')
    p.write_text(NL.join(out) + NL, encoding='utf-8')

def patch_scripts(p):
    lines = p.read_text(encoding='utf-8-sig', errors='replace').splitlines()
    op = load_ops()
    si = next((i for i, l in enumerate(lines) if l.strip() == 'game_get_party_speed_multiplier -1'), -1)
    if si >= 0:
        lp, lt = tag(17, 0), tag(17, 1)
        st = [
            enc(op['store_script_param'], lp, 1),
            enc(op['party_get_current_terrain'], lt, lp),
            enc(op['try_begin']),
            enc(op['eq'], lt, RT_SEA),
            enc(op['set_trigger_result'], 300),
            enc(op['else_try']),
            enc(op['set_trigger_result'], 100),
            enc(op['try_end']),
        ]
        lines[si + 1] = ' ' + str(len(st)) + ' ' + ' '.join(x for s in st for x in s) + ' '
    gi = next(i for i, l in enumerate(lines) if l.strip() == 'game_start -1')
    gp = lines[gi + 1].strip().split()
    oc = int(gp[0])
    opn, ofn, otn = op['party_set_note_available'], op['faction_set_note_available'], op['troop_set_note_available']
    if str(opn) not in gp[1:]:
        lmin, lmax = tag(17, 0), tag(18, 0)
        used = [int(x) - lmin for x in gp[1:] if x.isdigit() and lmin <= int(x) < lmax]
        li = tag(17, (max(used) + 1) if used else 0)
        ns = [
            enc(op['try_for_range'], li, tag(9, 18), tag(9, 167)),
            enc(opn, li, 1),
            enc(op['try_end']),
            enc(op['try_for_range'], li, tag(6, 15), tag(6, 21)),
            enc(ofn, li, 1),
            enc(op['try_end']),
            enc(op['try_for_range'], li, tag(5, 228), tag(5, 360)),
            enc(otn, li, 1),
            enc(op['try_end']),
        ]
        lines[gi + 1] = ' ' + str(oc + len(ns)) + ' ' + ' '.join(gp[1:] + [x for s in ns for x in s]) + ' '
    p.write_text(NL.join(lines) + NL, encoding='utf-8')
    return opn, ofn, otn

def main():
    BACKUP.mkdir(parents=True, exist_ok=True)
    for fn in ('map.txt', 'module.ini', 'scripts.txt'):
        if not (BACKUP / fn).exists():
            shutil.copy2(BUILD / fn, BACKUP / fn)
    nv, nf = polish_map(BACKUP / 'map.txt', BUILD / 'map.txt')
    patch_ini(BUILD / 'module.ini')
    ops = patch_scripts(BUILD / 'scripts.txt')
    for fn in ('map.txt', 'module.ini', 'scripts.txt'):
        shutil.copy2(BUILD / fn, LIVE / fn)
    print(f'OK map={OW}x{OH} ({nv}v/{nf}f) skirt=+50 smooth coast sea_slot=5 notes_ops={ops}')
    st, _ = check_A(candidate_path=str(LIVE / 'scripts.txt'), output_dir=str(ROOT / 'verification_results'))
    return 0 if st == 'PASS' else 1

if __name__ == '__main__':
    sys.exit(main())
