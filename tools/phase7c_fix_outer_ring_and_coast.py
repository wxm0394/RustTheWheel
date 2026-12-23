#!/usr/bin/env python3
import shutil, sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "RTW_Unified"
LIVE = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/RTW_Unified")
SRC_MAP = ROOT / "build" / "_phase7_backup" / "map.txt"

RT_WATER, RT_MTN, RT_STEPPE, RT_PLAIN, RT_SNOW, RT_SEA, RT_FORD = 0, 1, 2, 3, 4, 5, 7
LAND = {1, 2, 3, 4, 10, 11, 12}

# Massive zero-smear ocean horizon skirt beyond playable map
HORIZON_X = 700.0
HORIZON_Y = 500.0

def load_core_grid(path):
    with path.open("r", encoding="utf-8-sig") as f:
        nv = int(f.readline())
        vs = [tuple(map(float, f.readline().split())) for _ in range(nv)]
        nf = int(f.readline())
        fs = [tuple(map(int, f.readline().split())) for _ in range(nf)]
    xs = sorted({round(v[0], 3) for v in vs})
    ys = sorted({round(v[1], 3) for v in vs})
    gw, gh = len(xs), len(ys)
    x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
    dx, dy = (x1 - x0) / (gw - 1), (y1 - y0) / (gh - 1)
    tg = [[RT_WATER] * gw for _ in range(gh)]
    zg = [[max(0.0, vs[y * gw + x][2]) for x in range(gw)] for y in range(gh)]
    has_ford_7 = any(ps[0] == RT_FORD for ps in fs)
    for ps in fs:
        t, i0 = ps[0], ps[3]
        gx = max(0, min(gw - 1, int(round((vs[i0][0] - x0) / dx))))
        gy = max(0, min(gh - 1, int(round((vs[i0][1] - y0) / dy))))
        if has_ford_7:
            tg[gy][gx] = RT_SEA if t == RT_FORD else (RT_PLAIN if t == RT_SEA else t)
        else:
            # Post-phase6d map: Thinny sea lanes are already terrain=5 (RT_SEA); preserve them!
            tg[gy][gx] = RT_SEA if t == RT_SEA else t
    return xs, ys, tg, zg

def _point_in_tri_2d(px, py, ax, ay, bx, by, cx, cy):
    d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
    d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
    d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
    has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
    has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
    return not (has_neg and has_pos)


def snap_parties_to_smoothed_mesh(parties_path, verts, faces, x0, x1, y0, y1):
    """Snap any active/spawn party displaced into water/disconnected land after Phase 7C smoothing."""
    from collections import defaultdict

    if not parties_path.is_file():
        return [], (x0, x1, y0, y1)

    PASSABLE = {2, 3, 4, 5, 10, 11, 12, 13}
    PURE_LAND = {2, 3, 4, 10, 11, 12, 13}
    nf = len(faces)
    ft = [f[0] for f in faces]

    e2f = defaultdict(list)
    for fi, (_, v0, v1, v2) in enumerate(faces):
        for a, b in ((v0, v1), (v1, v2), (v2, v0)):
            e2f[(min(a, b), max(a, b))].append(fi)
    adj = [[] for _ in range(nf)]
    for fs_adj in e2f.values():
        if len(fs_adj) == 2:
            adj[fs_adj[0]].append(fs_adj[1])
            adj[fs_adj[1]].append(fs_adj[0])

    comp = [-1] * nf
    best_cid, best_sz, cid = -1, 0, 0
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
                best_sz, best_cid = sz, cid
            cid += 1

    # Spatial bucket index (4x4 world units) for fast point-in-triangle lookup + safe centroids
    BUCKET = 4.0
    tri_buckets = defaultdict(list)
    safe_land_pts = []
    safe_lane_pts = []
    for fi, (t, v0, v1, v2) in enumerate(faces):
        ax, ay, _ = verts[v0]
        bx, by, _ = verts[v1]
        cx, cy, _ = verts[v2]
        if comp[fi] == best_cid:
            mx, my = (ax + bx + cx) / 3.0, (ay + by + cy) / 3.0
            if x0 + 2.0 <= mx <= x1 - 2.0 and y0 + 2.0 <= my <= y1 - 2.0:
                if t in PURE_LAND:
                    safe_land_pts.append((mx, my))
                elif t == RT_SEA:
                    safe_lane_pts.append((mx, my))
        bx0, bx1 = int(min(ax, bx, cx) // BUCKET), int(max(ax, bx, cx) // BUCKET)
        by0, by1 = int(min(ay, by, cy) // BUCKET), int(max(ay, by, cy) // BUCKET)
        for gx in range(bx0, bx1 + 1):
            for gy in range(by0, by1 + 1):
                tri_buckets[(gx, gy)].append(fi)

    def face_at(px, py):
        for fi in tri_buckets.get((int(px // BUCKET), int(py // BUCKET)), ()):
            _, v0, v1, v2 = faces[fi]
            if _point_in_tri_2d(px, py, verts[v0][0], verts[v0][1], verts[v1][0], verts[v1][1], verts[v2][0], verts[v2][1]):
                return fi
        return -1

    def nearest_pt(px, py, pts):
        return min(pts, key=lambda p: (p[0] - px) ** 2 + (p[1] - py) ** 2)

    lines = parties_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    out = []
    moved = []
    min_px, max_px = 1e9, -1e9
    min_py, max_py = 1e9, -1e9

    for l in lines:
        toks = l.split()
        if len(toks) >= 20 and toks[3].startswith("p_"):
            pid = toks[3]
            flags = int(toks[5])
            is_disabled = bool(flags & 0x100)
            is_spawn = pid.endswith("_spawn_point") and pid != "p_spawn_points_end"
            is_bridge = pid.startswith("p_bridge_")
            skip_temp = (
                pid.startswith("p_temp") or pid.startswith("p_main_party_backup")
                or pid.startswith("p_encountered") or pid.startswith("p_collective")
                or pid.startswith("p_player_casualties") or pid.startswith("p_enemy_casualties")
                or pid.startswith("p_ally_casualties") or pid == "p_spawn_points_end"
            )
            px, py = float(toks[14]), float(toks[15])
            if (not is_disabled or is_spawn) and not skip_temp:
                fi = face_at(px, py)
                if is_bridge:
                    ok = fi >= 0 and ft[fi] in PASSABLE and comp[fi] == best_cid
                    if not ok and (safe_lane_pts or safe_land_pts):
                        nx, ny = nearest_pt(px, py, safe_lane_pts or safe_land_pts)
                        for ci in (14, 16, 18):
                            toks[ci] = f"{nx:.6f}"
                            toks[ci + 1] = f"{ny:.6f}"
                        moved.append((pid, (px, py), (nx, ny)))
                        px, py = nx, ny
                        l = " " + " ".join(toks) + " "
                else:
                    ok = fi >= 0 and ft[fi] in PURE_LAND and comp[fi] == best_cid
                    if not ok and safe_land_pts:
                        nx, ny = nearest_pt(px, py, safe_land_pts)
                        for ci in (14, 16, 18):
                            toks[ci] = f"{nx:.6f}"
                            toks[ci + 1] = f"{ny:.6f}"
                        moved.append((pid, (px, py), (nx, ny)))
                        px, py = nx, ny
                        l = " " + " ".join(toks) + " "
                min_px, max_px = min(min_px, px), max(max_px, px)
                min_py, max_py = min(min_py, py), max(max_py, py)
        out.append(l)

    if moved:
        parties_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    if min_px > max_px:
        return moved, (x0, x1, y0, y1)
    return moved, (min_px, max_px, min_py, max_py)


def main():
    xs, ys, tg, zg = load_core_grid(SRC_MAP)
    gw, gh = len(xs), len(ys)
    x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]

    # 1. Clean 1-cell jagged noise spurs (keep sea lanes intact)
    for _ in range(2):
        nt = [r[:] for r in tg]
        for y in range(1, gh - 1):
            for x in range(1, gw - 1):
                if tg[y][x] == RT_SEA:
                    continue
                ln, wn, sl = 0, 0, RT_PLAIN
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx or dy:
                            v = tg[y + dy][x + dx]
                            if v in LAND: ln += 1; sl = v
                            elif v == RT_WATER: wn += 1
                if tg[y][x] == RT_WATER and ln >= 5: nt[y][x] = sl
                elif tg[y][x] in LAND and wn >= 5: nt[y][x] = RT_WATER
        tg = nt

    # 2. Gentle distance-based beach -> hill elevation ramp (sea & sea-lanes locked flat at z=0.0)
    dist = [[99] * gw for _ in range(gh)]
    q = deque()
    for y in range(gh):
        for x in range(gw):
            if tg[y][x] in (RT_WATER, RT_SEA):
                dist[y][x] = 0
                q.append((x, y))
    while q:
        x, y = q.popleft()
        nd = dist[y][x] + 1
        if nd > 7: continue
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < gw and 0 <= ny < gh and dist[ny][nx] > nd:
                dist[ny][nx] = nd
                q.append((nx, ny))
    for y in range(gh):
        for x in range(gw):
            t, d = tg[y][x], dist[y][x]
            if t in (RT_WATER, RT_SEA): zg[y][x] = 0.0
            elif d == 1:
                zg[y][x] = min(zg[y][x], 0.10)
                if t in (RT_SNOW, 12, RT_MTN): tg[y][x] = RT_PLAIN
            elif d == 2:
                zg[y][x] = min(zg[y][x], 0.30)
                if t in (RT_SNOW, 12): tg[y][x] = RT_PLAIN
                if t == RT_MTN: tg[y][x] = RT_STEPPE
            elif d == 3: zg[y][x] = min(zg[y][x], 0.65)
            elif d == 4: zg[y][x] = min(zg[y][x], 1.05)
            else: zg[y][x] = min(zg[y][x], 2.4 if t == RT_MTN else 1.25)

    for _ in range(5):
        nz = [r[:] for r in zg]
        for y in range(1, gh - 1):
            for x in range(1, gw - 1):
                if tg[y][x] in (RT_WATER, RT_SEA): nz[y][x] = 0.0; continue
                nz[y][x] = (zg[y][x] * 2 + zg[y - 1][x] + zg[y + 1][x] + zg[y][x - 1] + zg[y][x + 1]) / 6.0
        zg = nz

    # 3. Tangential (x, y) Laplacian smoothing to melt rigid square staircase coastlines!
    px = [[xs[x] for x in range(gw)] for y in range(gh)]
    py = [[ys[y] for x in range(gw)] for y in range(gh)]
    for _ in range(3):
        npx = [r[:] for r in px]
        npy = [r[:] for r in py]
        for y in range(1, gh - 1):
            for x in range(1, gw - 1):
                # Strongly smooth coastal vertices to remove sawtooth spikes; lightly relax interior
                is_coast = (tg[y][x] in LAND and dist[y][x] <= 2) or (
                    tg[y][x] == RT_WATER and any(tg[y + dy][x + dx] in LAND for dy in (-1, 0, 1) for dx in (-1, 0, 1))
                )
                w = 0.55 if is_coast else 0.15
                ax = (px[y][x - 1] + px[y][x + 1] + px[y - 1][x] + px[y + 1][x]) * 0.25
                ay = (py[y][x - 1] + py[y][x + 1] + py[y - 1][x] + py[y + 1][x]) * 0.25
                npx[y][x] = px[y][x] * (1 - w) + ax * w
                npy[y][x] = py[y][x] * (1 - w) + ay * w
        px, py = npx, npy

    # Build vertex array: core (0 .. gw*gh-1) + ultra-lightweight outer pure-water ring out to ±700 x ±500
    verts = []
    for y in range(gh):
        for x in range(gw):
            verts.append((px[y][x], py[y][x], zg[y][x]))

    # Add 1 outer ocean ring matching every boundary edge of the core map!
    ring_bottom = []
    for x in range(gw):
        ring_bottom.append(len(verts))
        verts.append((x0 + (x1 - x0) * x / (gw - 1) if x not in (0, gw - 1) else (-HORIZON_X if x == 0 else HORIZON_X), -HORIZON_Y, 0.0))
    ring_top = []
    for x in range(gw):
        ring_top.append(len(verts))
        verts.append((x0 + (x1 - x0) * x / (gw - 1) if x not in (0, gw - 1) else (-HORIZON_X if x == 0 else HORIZON_X), HORIZON_Y, 0.0))
    ring_left = []
    for y in range(gh):
        if y == 0: ring_left.append(ring_bottom[0])
        elif y == gh - 1: ring_left.append(ring_top[0])
        else:
            ring_left.append(len(verts))
            verts.append((-HORIZON_X, y0 + (y1 - y0) * y / (gh - 1), 0.0))
    ring_right = []
    for y in range(gh):
        if y == 0: ring_right.append(ring_bottom[-1])
        elif y == gh - 1: ring_right.append(ring_top[-1])
        else:
            ring_right.append(len(verts))
            verts.append((HORIZON_X, y0 + (y1 - y0) * y / (gh - 1), 0.0))

    # Build faces with cohesive quad terrain (eliminates checkerboard sawtooth triangles!)
    faces = []
    def is_land_c(t): return t in LAND
    for y in range(gh - 1):
        for x in range(gw - 1):
            v00, v10 = y * gw + x, y * gw + x + 1
            v01, v11 = v00 + gw, v00 + gw + 1
            c = [tg[y][x], tg[y][x + 1], tg[y + 1][x], tg[y + 1][x + 1]]
            # Cohesive terrain decision per quad (prevents alternating water/land sawtooth inside 1 quad!)
            n_sea = sum(1 for t in c if t == RT_SEA)
            n_wat = sum(1 for t in c if t == RT_WATER)
            n_lnd = sum(1 for t in c if t in LAND)
            if n_sea >= 2:
                ta = tb = RT_SEA
            elif n_wat >= 3:
                ta = tb = RT_WATER
            elif n_lnd >= 3:
                # Pick dominant land terrain
                l_vals = [t for t in c if t in LAND]
                dom = max(set(l_vals), key=l_vals.count)
                ta = tb = dom
            else:
                # True diagonal coast: pick diagonal that separates water vs land cleanly!
                if (is_land_c(c[0]) and is_land_c(c[3])) or (c[0] == RT_WATER and c[3] == RT_WATER):
                    # Split along v00-v11
                    ta = c[1] if c[1] in LAND else (c[0] if c[0] in LAND else RT_WATER)
                    tb = c[2] if c[2] in LAND else (c[3] if c[3] in LAND else RT_WATER)
                    faces.append((ta, v00, v10, v11))
                    faces.append((tb, v00, v11, v01))
                    continue
                else:
                    # Flip split along v10-v01
                    ta = c[0] if c[0] in LAND else RT_WATER
                    tb = c[3] if c[3] in LAND else RT_WATER
                    faces.append((ta, v00, v10, v01))
                    faces.append((tb, v10, v11, v01))
                    continue
            faces.append((ta, v00, v10, v11))
            faces.append((tb, v00, v11, v01))

    # Stitch outer pure-water horizon skirt (zero smearing, mathematically hides ALL skybox!)
    for x in range(gw - 1):
        c0, c1 = x, x + 1
        b0, b1 = ring_bottom[x], ring_bottom[x + 1]
        faces.append((RT_WATER, b0, b1, c1))
        faces.append((RT_WATER, b0, c1, c0))
        tc0, tc1 = (gh - 1) * gw + x, (gh - 1) * gw + x + 1
        t0, t1 = ring_top[x], ring_top[x + 1]
        faces.append((RT_WATER, tc0, tc1, t1))
        faces.append((RT_WATER, tc0, t1, t0))
    for y in range(gh - 1):
        c0, c1 = y * gw, (y + 1) * gw
        l0, l1 = ring_left[y], ring_left[y + 1]
        faces.append((RT_WATER, l0, c0, c1))
        faces.append((RT_WATER, l0, c1, l1))
        rc0, rc1 = y * gw + (gw - 1), (y + 1) * gw + (gw - 1)
        r0, r1 = ring_right[y], ring_right[y + 1]
        faces.append((RT_WATER, rc0, r0, r1))
        faces.append((RT_WATER, rc0, r1, rc1))

    # Write map.txt
    map_out = BUILD / "map.txt"
    with map_out.open("w", encoding="utf-8") as f:
        f.write(f"{len(verts)}\n")
        for x, y, z in verts:
            f.write(f"{x:.6f} {y:.6f} {z:.6f}\n")
        f.write(f"{len(faces)}\n")
        for t, i0, i1, i2 in faces:
            f.write(f"{t} 0 3 {i0} {i1} {i2}\n")

    sea_f = sum(1 for f in faces if f[0] == RT_SEA)
    assert sea_f > 0, "FATAL: 0 RT_SEA (terrain=5) faces after Phase 7C! Atlantic Thinny lanes were lost."

    # P1-1: Re-verify & snap coastal/eroded parties onto largest connected passable land component
    parties_p = BUILD / "parties.txt"
    moved_parties, active_bounds = snap_parties_to_smoothed_mesh(parties_p, verts, faces, x0, x1, y0, y1)

    # P1-2: Compute camera bounds covering ALL active parties (+8u padding) while staying inside core map
    cam_min_x = min(-215, int(max(x0, active_bounds[0] - 8.0)))
    cam_max_x = max(215, int(min(x1, active_bounds[1] + 8.0)))
    cam_min_y = min(-102, int(max(y0, active_bounds[2] - 8.0)))
    cam_max_y = max(102, int(min(y1, active_bounds[3] + 8.0)))

    ini_p = BUILD / "module.ini"
    targets = {
        "map_min_x": str(cam_min_x), "map_max_x": str(cam_max_x),
        "map_min_y": str(cam_min_y), "map_max_y": str(cam_max_y),
        "map_max_distance": "120.0",
        "auto_create_note_indices": "1",
    }
    out_ini = []
    seen = set()
    for l in ini_p.read_text(encoding="utf-8-sig").splitlines():
        if "=" in l and not l.lstrip().startswith("#"):
            k = l.split("=", 1)[0].strip()
            if k in targets:
                out_ini.append(f"{k} = {targets[k]}")
                seen.add(k)
                continue
        out_ini.append(l)
    for k, v in targets.items():
        if k not in seen: out_ini.append(f"{k} = {v}")
    ini_p.write_text("\n".join(out_ini) + "\n", encoding="utf-8")

    # Sync map.txt, module.ini, and snapped parties.txt to live Modules/RTW_Unified if present
    if LIVE.is_dir():
        shutil.copy2(map_out, LIVE / "map.txt")
        shutil.copy2(ini_p, LIVE / "module.ini")
        if parties_p.is_file():
            shutil.copy2(parties_p, LIVE / "parties.txt")
    print(
        f"OK Phase 7C! verts={len(verts):,d}, faces={len(faces):,d}, sea_lane_faces={sea_f}, "
        f"snapped_parties={len(moved_parties)}, cam=[{cam_min_x}..{cam_max_x}]x[{cam_min_y}..{cam_max_y}], "
        f"horizon=±{HORIZON_X:.0f}x±{HORIZON_Y:.0f}"
    )
    if LIVE.is_dir():
        print(f"Synced map.txt, module.ini & parties.txt -> {LIVE}")

if __name__ == "__main__":
    main()
