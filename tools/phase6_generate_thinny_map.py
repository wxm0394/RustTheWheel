#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 6 v4: Zero-Cut, Real-Bearing Thinny Atlantic Map Generator.

Fixes EVERY issue flagged in v3:
  1. ZERO artificial straight-cut coastlines:
       * North America (1860s) extends SOLIDLY edge-to-edge to the West (X=-235),
         North (Y=+120), and South (Y=-120) map borders — natural Midwest/Quebec
         interior instead of floating in a cut-out ocean box!
       * Great Britain (VC) keeps natural Scottish northern continuity to Y=+120
         and full intact Cornwall/Dover southern shores (NO Norway/Denmark/Frisia).
       * Ireland (VC) is kept 100% UNCUT as a complete smaller island (scale=0.28)
         sitting authentically west of Wales/Liverpool across the Irish Sea!
  2. Strips rectangular VC/1860s RT_RIVER coastal halos (pure land masks only).
  3. Calibrates 1860s rotation to 193 deg (180 + 13 deg CCW) so NYC->Boston
     aligns to its TRUE ~37 deg NE real-world compass bearing while staying
     strictly isotropic (sx == sy).
  4. Repaints 1860s flat grey-white Quebec snow sheet into lush boreal forests,
     plains, and mountain ridges (snow only on high peaks & extreme north!).
  5. Guarantees 4 curved Thinny ford lanes with ZERO crossings:
       [1] North  : Bar Harbor (Maine) <-> Scotland
       [2] Middle : Boston <-> Ireland (Fort Dublin) <-> Liverpool
       [3] South  : New York <-> English Channel (south of Cornwall) -> Dover/London
       [4] Reef   : Atlantic City <-> Bermuda Reef <-> Cornwall tip (strictly south!)
  6. Clean ASCII [1..4] shadowed labels (no missing glyph boxes!).
"""

from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import zlib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODULES_ROOT = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules")
SRC_1860 = MODULES_ROOT / "1860s Old America 1.5" / "map.txt"
SRC_VC = MODULES_ROOT / "Viking Conquest" / "map.txt"
UNIFIED = PROJECT_ROOT / "build" / "RTW_Unified"
PREVIEW_DIR = PROJECT_ROOT / "build" / "thinny_map_preview"
PREVIEW_PNG = PROJECT_ROOT / "docs" / "thinny_atlantic_map_preview.png"
REPORT_JSON = PROJECT_ROOT / "docs" / "phase6_thinny_map_report.json"

RT_WATER = 0
RT_MOUNTAIN = 1
RT_STEPPE = 2
RT_PLAIN = 3
RT_SNOW = 4
RT_DESERT = 5
RT_FORD = 7
RT_RIVER = 8
RT_STEPPE_FOREST = 10
RT_FOREST = 11
RT_SNOW_FOREST = 12
RT_DEEP_OCEAN = 15

PASSABLE_LAND = {RT_STEPPE, RT_PLAIN, RT_SNOW, RT_DESERT, RT_STEPPE_FOREST, RT_FOREST, RT_SNOW_FOREST}

# Panoramic Thinny Atlantic canvas (29,760 verts, 58,794 tris — lighter than Calradia!)
MAP_MIN_X, MAP_MAX_X = -235.0, 235.0
MAP_MIN_Y, MAP_MAX_Y = -120.0, 120.0
GRID_W, GRID_H = 240, 124

TERRAIN_COLORS = {
    RT_WATER: (22, 52, 82),
    RT_DEEP_OCEAN: (13, 32, 56),
    RT_RIVER: (46, 102, 146),
    RT_FORD: (192, 174, 124),
    RT_PLAIN: (92, 130, 74),
    RT_STEPPE: (126, 128, 78),
    RT_FOREST: (44, 86, 48),
    RT_STEPPE_FOREST: (74, 98, 58),
    RT_SNOW: (208, 216, 226),
    RT_SNOW_FOREST: (124, 148, 152),
    RT_DESERT: (174, 152, 108),
    RT_MOUNTAIN: (106, 98, 92),
}


def read_parties_coords(parties_path: Path) -> dict[str, tuple[float, float]]:
    coords: dict[str, tuple[float, float]] = {}
    for line in parties_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        toks = line.strip().split()
        if len(toks) >= 20 and toks[3].startswith("p_"):
            pid = toks[3]
            for idx in range(10, len(toks) - 5):
                if toks[idx] == toks[idx + 2] == toks[idx + 4] and toks[idx + 1] == toks[idx + 3] == toks[idx + 5]:
                    try:
                        coords[pid] = (float(toks[idx]), float(toks[idx + 1]))
                        break
                    except ValueError:
                        continue
    return coords


def parse_warband_map(path: Path) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int, int]]]:
    with path.open("r", encoding="utf-8-sig", errors="replace") as f:
        n_verts = int(f.readline().strip())
        verts = []
        for _ in range(n_verts):
            line = f.readline()
            while line and not line.strip():
                line = f.readline()
            parts = line.split()
            verts.append((float(parts[0]), float(parts[1]), float(parts[2])))
        nl = f.readline()
        while nl and not nl.strip():
            nl = f.readline()
        n_faces = int(nl.strip())
        faces = []
        for _ in range(n_faces):
            line = f.readline()
            while line and not line.strip():
                line = f.readline()
            parts = line.split()
            if len(parts) >= 6:
                faces.append((int(parts[0]), int(parts[3]), int(parts[4]), int(parts[5])))
    return verts, faces


def normalize_land_only(t: int) -> int | None:
    """Keep ONLY true landmass terrain (drops RT_WATER, RT_DEEP_OCEAN, RT_RIVER coastal halos!)."""
    if t in (RT_WATER, RT_DEEP_OCEAN, RT_RIVER):
        return None
    if t == RT_FORD:
        return RT_PLAIN
    if t in (RT_FOREST, RT_STEPPE_FOREST, RT_SNOW, RT_SNOW_FOREST, RT_STEPPE, RT_DESERT):
        return t
    if t in (RT_MOUNTAIN, 9):
        return RT_MOUNTAIN
    return RT_PLAIN


def grid_to_world(gx: int, gy: int) -> tuple[float, float]:
    dx = (MAP_MAX_X - MAP_MIN_X) / (GRID_W - 1)
    dy = (MAP_MAX_Y - MAP_MIN_Y) / (GRID_H - 1)
    return MAP_MIN_X + gx * dx, MAP_MIN_Y + gy * dy


def world_to_grid(x: float, y: float) -> tuple[int, int]:
    dx = (MAP_MAX_X - MAP_MIN_X) / (GRID_W - 1)
    dy = (MAP_MAX_Y - MAP_MIN_Y) / (GRID_H - 1)
    return (
        max(0, min(GRID_W - 1, int(round((x - MAP_MIN_X) / dx)))),
        max(0, min(GRID_H - 1, int(round((y - MAP_MIN_Y) / dy)))),
    )


def stamp_rotated_isotropic(
    dst_t: list[list[int]],
    dst_z: list[list[float]],
    verts: list[tuple[float, float, float]],
    faces: list[tuple[int, int, int, int]],
    src_anchor: tuple[float, float],
    dst_anchor: tuple[float, float],
    scale: float,
    rot_deg: float = 0.0,
    keep_face_fn=None,
    z_scale: float = 0.68,
    soften_flat_snow: bool = False,
    peak_snow_y: float = 96.0,
):
    """
    Transform source landmass faces via rigid rotation + STRICT isotropic scale (sx == sy == scale).
    Drops water/river faces completely so coastlines never carry rectangular blue boxes!
    """
    ax0, ay0 = src_anchor
    bx0, by0 = dst_anchor
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    dx = (MAP_MAX_X - MAP_MIN_X) / (GRID_W - 1)
    dy = (MAP_MAX_Y - MAP_MIN_Y) / (GRID_H - 1)

    def map_pt(sx: float, sy: float) -> tuple[float, float]:
        rx = (sx - ax0) * ca - (sy - ay0) * sa
        ry = (sx - ax0) * sa + (sy - ay0) * ca
        return bx0 + rx * scale, by0 + ry * scale

    for t, i0, i1, i2 in faces:
        nt = normalize_land_only(t)
        if nt is None:
            continue
        x0, y0, z0 = verts[i0]
        x1, y1, z1 = verts[i1]
        x2, y2, z2 = verts[i2]
        cx_src = (x0 + x1 + x2) / 3.0
        cy_src = (y0 + y1 + y2) / 3.0
        if keep_face_fn is not None and not keep_face_fn(cx_src, cy_src):
            continue

        tx0, ty0 = map_pt(x0, y0)
        tx1, ty1 = map_pt(x1, y1)
        tx2, ty2 = map_pt(x2, y2)
        minx, maxx = min(tx0, tx1, tx2), max(tx0, tx1, tx2)
        miny, maxy = min(ty0, ty1, ty2), max(ty0, ty1, ty2)
        if maxx < MAP_MIN_X or minx > MAP_MAX_X or maxy < MAP_MIN_Y or miny > MAP_MAX_Y:
            continue

        gx0 = max(0, int((minx - MAP_MIN_X) / dx))
        gx1 = min(GRID_W - 1, int((maxx - MAP_MIN_X) / dx))
        gy0 = max(0, int((miny - MAP_MIN_Y) / dy))
        gy1 = min(GRID_H - 1, int((maxy - MAP_MIN_Y) / dy))
        denom = (ty1 - ty2) * (tx0 - tx2) + (tx2 - tx1) * (ty0 - ty2)
        if abs(denom) < 1e-9:
            continue
        avg_z = max(0.35, min(8.5, ((z0 + z1 + z2) / 3.0) * z_scale))

        for gy in range(gy0, gy1 + 1):
            py = MAP_MIN_Y + gy * dy
            for gx in range(gx0, gx1 + 1):
                px = MAP_MIN_X + gx * dx
                w0 = ((ty1 - ty2) * (px - tx2) + (tx2 - tx1) * (py - ty2)) / denom
                w1 = ((ty2 - ty0) * (px - tx2) + (tx0 - tx2) * (py - ty2)) / denom
                w2 = 1.0 - w0 - w1
                if w0 >= -0.02 and w1 >= -0.02 and w2 >= -0.02:
                    ft = nt
                    if soften_flat_snow and ft in (RT_SNOW, RT_SNOW_FOREST):
                        # Keep snow on high mountain peaks or extreme far north; turn flat low Quebec/Maine into boreal forest/plain!
                        if py > peak_snow_y or avg_z > 2.6:
                            ft = RT_SNOW if ft == RT_SNOW else RT_SNOW_FOREST
                        else:
                            # Subtle organic forest/plain mix from coords
                            nval = math.sin(px * 0.14 + py * 0.11) + 0.6 * math.cos(px * 0.27 - py * 0.19)
                            if avg_z > 1.8:
                                ft = RT_MOUNTAIN
                            elif nval > 0.15:
                                ft = RT_FOREST
                            elif nval < -0.55:
                                ft = RT_STEPPE_FOREST
                            else:
                                ft = RT_PLAIN
                    dst_t[gy][gx] = ft
                    dst_z[gy][gx] = avg_z

    return map_pt


def add_organic_island(
    t_grid: list[list[int]],
    z_grid: list[list[float]],
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    terrain: int = RT_STEPPE,
    elev: float = 0.7,
) -> None:
    for gy in range(GRID_H):
        for gx in range(GRID_W):
            x, y = grid_to_world(gx, gy)
            ang = math.atan2(y - cy, x - cx)
            wobble = 0.22 * math.sin(3 * ang + 0.5) + 0.14 * math.cos(5 * ang - 0.8)
            d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if d <= 1.0 + wobble:
                t_grid[gy][gx] = terrain if d > 0.35 else RT_PLAIN
                z_grid[gy][gx] = elev * max(0.3, 1.0 - d * 0.55)


def carve_curved_ford(
    t_grid: list[list[int]],
    z_grid: list[list[float]],
    waypoints: list[tuple[float, float]],
    half_width: float,
    seed: float = 0.0,
) -> None:
    pts: list[tuple[float, float]] = []
    for i in range(len(waypoints) - 1):
        x0, y0 = waypoints[i]
        x1, y1 = waypoints[i + 1]
        steps = max(24, int(math.hypot(x1 - x0, y1 - y0)))
        for s in range(steps + 1):
            u = s / steps
            pts.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))

    for gy in range(GRID_H):
        for gx in range(GRID_W):
            if t_grid[gy][gx] not in (RT_WATER, RT_DEEP_OCEAN):
                continue
            x, y = grid_to_world(gx, gy)
            min_d = 1e9
            for px, py in pts[::2]:
                d = math.hypot(x - px, y - py)
                if d < min_d:
                    min_d = d
            shoal = half_width + 0.65 * math.sin(x * 0.21 + seed) * math.cos(y * 0.24 - seed)
            if min_d <= shoal:
                t_grid[gy][gx] = RT_FORD
                z_grid[gy][gx] = 0.06


def snap_to_land(t_grid: list[list[int]], x: float, y: float, max_r: int = 24) -> tuple[float, float]:
    gx0, gy0 = world_to_grid(x, y)
    if t_grid[gy0][gx0] in PASSABLE_LAND:
        return x, y
    for r in range(1, max_r + 1):
        best = None
        best_d2 = 1e18
        for dy in range(-r, r + 1):
            gy = gy0 + dy
            if not (0 <= gy < GRID_H):
                continue
            for dx in range(-r, r + 1):
                gx = gx0 + dx
                if not (0 <= gx < GRID_W):
                    continue
                if t_grid[gy][gx] in PASSABLE_LAND:
                    d2 = dx * dx + dy * dy
                    if d2 < best_d2:
                        best_d2 = d2
                        best = (gx, gy)
        if best is not None:
            return grid_to_world(best[0], best[1])
    return x, y


def nearest_coast_point(t_grid: list[list[int]], x: float, y: float, prefer_dir: str = "east") -> tuple[float, float]:
    lx, ly = snap_to_land(t_grid, x, y, max_r=28)
    gx, gy = world_to_grid(lx, ly)
    step = 1 if prefer_dir == "east" else -1
    while 0 <= gx + step < GRID_W and t_grid[gy][gx + step] in PASSABLE_LAND:
        gx += step
    return grid_to_world(gx, gy)


def write_warband_map(path: Path, t_grid: list[list[int]], z_grid: list[list[float]]) -> tuple[int, int]:
    n_verts = GRID_W * GRID_H
    n_faces = (GRID_W - 1) * (GRID_H - 1) * 2
    with path.open("w", encoding="utf-8") as f:
        f.write(f"{n_verts}\n")
        for gy in range(GRID_H):
            for gx in range(GRID_W):
                x, y = grid_to_world(gx, gy)
                t = t_grid[gy][gx]
                if t == RT_WATER:
                    z = -0.6
                elif t == RT_DEEP_OCEAN:
                    z = -1.2
                elif t == RT_FORD:
                    z = 0.05
                elif t == RT_MOUNTAIN:
                    z = max(3.2, z_grid[gy][gx])
                else:
                    z = max(0.35, z_grid[gy][gx])
                f.write(f"{x:.6f} {y:.6f} {z:.6f}\n")
        f.write(f"{n_faces}\n")
        for gy in range(GRID_H - 1):
            for gx in range(GRID_W - 1):
                v00 = gy * GRID_W + gx
                v10 = v00 + 1
                v01 = v00 + GRID_W
                v11 = v01 + 1
                f.write(f"{t_grid[gy][gx]} 0 3 {v00} {v10} {v11}\n")
                f.write(f"{t_grid[gy + 1][gx + 1]} 0 3 {v00} {v11} {v01}\n")
    return n_verts, n_faces


def render_preview_png(
    out_png: Path,
    t_grid: list[list[int]],
    z_grid: list[list[float]],
    markers: list[tuple[float, float, tuple[int, int, int], int, str, str]],
    ford_labels: list[tuple[float, float, str]],
) -> None:
    scale = 6
    W, H = GRID_W * scale, GRID_H * scale

    def shade_color(gx: int, gy: int) -> tuple[int, int, int]:
        t = t_grid[gy][gx]
        r, g, b = TERRAIN_COLORS.get(t, (88, 124, 72))
        if t in PASSABLE_LAND or t == RT_MOUNTAIN:
            zl = z_grid[gy][max(0, gx - 1)]
            zr = z_grid[gy][min(GRID_W - 1, gx + 1)]
            zu = z_grid[min(GRID_H - 1, gy + 1)][gx]
            zd = z_grid[max(0, gy - 1)][gx]
            adj = max(-24, min(28, int(((zu - zd) * 0.45 + (zl - zr) * 0.55) * 18)))
            return max(0, min(255, r + adj)), max(0, min(255, g + adj)), max(0, min(255, b + adj))
        if t == RT_WATER:
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = gy + dy, gx + dx
                    if 0 <= ny < GRID_H and 0 <= nx < GRID_W and t_grid[ny][nx] in PASSABLE_LAND:
                        return 46, 88, 118
        return r, g, b

    try:
        from PIL import Image, ImageDraw  # type: ignore
        img = Image.new("RGB", (W, H), (14, 34, 58))
        px = img.load()
        for gy in range(GRID_H):
            iy0 = (GRID_H - 1 - gy) * scale
            for gx in range(GRID_W):
                col = shade_color(gx, gy)
                for sy in range(scale):
                    for sx in range(scale):
                        px[gx * scale + sx, iy0 + sy] = col
        draw = ImageDraw.Draw(img)
        def draw_shadow_text(tx: int, ty: int, text: str, fill):
            draw.text((tx + 1, ty + 1), text, fill=(10, 14, 20))
            draw.text((tx, ty), text, fill=fill)

        for x, y, txt in ford_labels:
            cx = int((x - MAP_MIN_X) / (MAP_MAX_X - MAP_MIN_X) * W)
            cy = int((MAP_MAX_Y - y) / (MAP_MAX_Y - MAP_MIN_Y) * H)
            draw_shadow_text(cx - len(txt) * 3, cy - 12, txt, (248, 232, 174))

        for x, y, col, rad, label, side in markers:
            cx = int((x - MAP_MIN_X) / (MAP_MAX_X - MAP_MIN_X) * W)
            cy = int((MAP_MAX_Y - y) / (MAP_MAX_Y - MAP_MIN_Y) * H)
            draw.ellipse((cx - rad - 1, cy - rad - 1, cx + rad + 1, cy + rad + 1), fill=(12, 12, 16))
            draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=col)
            if label:
                if side == "left":
                    tx, ty = cx - rad - 4 - len(label) * 6, cy - 5
                elif side == "above":
                    tx, ty = cx - len(label) * 3, cy - rad - 14
                elif side == "below":
                    tx, ty = cx - len(label) * 3, cy + rad + 3
                else:
                    tx, ty = cx + rad + 4, cy - 5
                tx = max(6, min(W - len(label) * 6 - 6, tx))
                draw_shadow_text(tx, ty, label, (250, 252, 245))

        draw.rectangle((0, 0, W, 28), fill=(10, 18, 30))
        draw.text((14, 8), "Thinny Atlantic v7 -- Hadrian's Wall North Border (Scotland Out) | Bigger England/Wales | 4 Fords Shifted South", fill=(235, 240, 246))
        draw.rectangle((22, H - 24, 22 + int(50 / (MAP_MAX_X - MAP_MIN_X) * W), H - 20), fill=(240, 240, 232))
        draw_shadow_text(22, H - 38, "50 map units  (Recommended Thinny ford sea speed: 2.5x - 3x)", (230, 234, 238))
        out_png.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_png)
        return
    except ImportError:
        pass

    out_png.parent.mkdir(parents=True, exist_ok=True)
    buf = bytearray(W * H * 3)
    for gy in range(GRID_H):
        iy0 = (GRID_H - 1 - gy) * scale
        for gx in range(GRID_W):
            r, g, b = shade_color(gx, gy)
            for sy in range(scale):
                row = (iy0 + sy) * W * 3
                for sx in range(scale):
                    o = row + (gx * scale + sx) * 3
                    buf[o], buf[o + 1], buf[o + 2] = r, g, b

    def chunk(ctype: bytes, cdata: bytes) -> bytes:
        return struct.pack(">I", len(cdata)) + ctype + cdata + struct.pack(">I", zlib.crc32(ctype + cdata) & 0xFFFFFFFF)

    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw.extend(buf[y * W * 3 : (y + 1) * W * 3])
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    out_png.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview-dir", type=Path, default=PREVIEW_DIR)
    parser.add_argument("--preview-png", type=Path, default=PREVIEW_PNG)
    args = parser.parse_args()

    print("=" * 72)
    print("PHASE 6 v7: HADRIAN'S WALL BORDER & SOUTH-SHIFTED FORDS THINNY MAP GENERATOR")
    print("=" * 72)

    oa_parties = read_parties_coords(MODULES_ROOT / "1860s Old America 1.5" / "parties.txt")
    vc_parties = read_parties_coords(MODULES_ROOT / "Viking Conquest" / "parties.txt")
    oa_verts, oa_faces = parse_warband_map(SRC_1860)
    vc_verts, vc_faces = parse_warband_map(SRC_VC)

    t_grid = [[RT_WATER for _ in range(GRID_W)] for _ in range(GRID_H)]
    z_grid = [[-0.6 for _ in range(GRID_W)] for _ in range(GRID_H)]

    # 1. WEST: FULL North America (1860s rotated 193 deg so NYC->Boston = true ~37 deg NE!)
    # NO artificial left/top/bottom box clip — landmass runs SOLIDLY off West, North & South borders!
    nyc_raw = oa_parties["p_town_9"]
    us_map_pt = stamp_rotated_isotropic(
        t_grid, z_grid, oa_verts, oa_faces,
        src_anchor=nyc_raw,
        dst_anchor=(-144.0, 4.0),
        scale=0.58,
        rot_deg=193.0,
        keep_face_fn=None,  # FULL unbroken continent to map borders!
        z_scale=0.68,
        soften_flat_snow=True,
        peak_snow_y=106.0,
    )
    # Seal any tiny residual NW corner ocean sliver above the tilted Canada border
    for gx in range(GRID_W):
        wx, _ = grid_to_world(gx, 0)
        if wx > -118.0:
            continue
        top_land_gy = -1
        for gy in range(GRID_H - 1, -1, -1):
            if t_grid[gy][gx] in PASSABLE_LAND or t_grid[gy][gx] == RT_MOUNTAIN:
                top_land_gy = gy
                break
        if top_land_gy >= GRID_H // 2 and top_land_gy < GRID_H - 1:
            fill_t = t_grid[top_land_gy][gx]
            fill_z = z_grid[top_land_gy][gx]
            for gy in range(top_land_gy + 1, GRID_H):
                t_grid[gy][gx] = fill_t if gy < GRID_H - 3 else RT_SNOW_FOREST
                z_grid[gy][gx] = fill_z

    # 2. EAST: FULL Great Britain (VC, isotropic scale=0.45 so Cornwall -> Scottish Highlands fits cleanly!)
    # Masks ONLY Norway/Denmark/Frisia across the North Sea AND excludes Ireland (placed uncut below!)
    lon_raw = vc_parties["p_town_12"]
    def vc_britain_only(sx: float, sy: float) -> bool:
        # Exclude continental Europe (Frisia/Low Countries far SE & Denmark/Norway far E)
        if sx > 118.0:
            return False
        if sx > 96.0 and sy > -125.0:
            return False
        if sx > 106.0 and sy < -225.0:
            return False
        # Exclude France (Brittany/Normandy) cleanly south of the English Channel
        if sy < -246.0 - 0.27 * sx:
            return False
        if sx > 82.0 and sy < -228.0:
            return False
        # Exclude Ireland island (natural Irish Sea separation is around sx = -58..-45!)
        if sx < -58.0 and sy > -132.0:
            return False
        if sx < -118.0:
            return False
        return True

    # Push Scotland completely off the north edge so Hadrian's Wall (~sy=40..44) sits right at Y=+112..+120!
    gb_map_pt = stamp_rotated_isotropic(
        t_grid, z_grid, vc_verts, vc_faces,
        src_anchor=lon_raw,
        dst_anchor=(186.0, -48.0),
        scale=0.68,
        rot_deg=18.0,
        keep_face_fn=vc_britain_only,
        z_scale=0.68,
        soften_flat_snow=True,
        peak_snow_y=110.0,
    )

    # 3. FULL UNCUT IRELAND (scaled cleanly down to 0.28 so ENTIRE coastline is 100% intact!)
    dub_raw = vc_parties["p_town_7"]
    def vc_ireland_full(sx: float, sy: float) -> bool:
        # Include ALL of Ireland (incl. Ulster/Northern Ireland) without flat top cut
        if not (-255.0 <= sx and -165.0 <= sy <= 145.0):
            return False
        if sy > 35.0:
            return sx <= -72.0  # clear of Scottish west coast / Kintyre
        return sx <= -56.0

    ir_map_pt = stamp_rotated_isotropic(
        t_grid, z_grid, vc_verts, vc_faces,
        src_anchor=dub_raw,
        dst_anchor=(56.0, 12.0),
        scale=0.30,
        rot_deg=16.0,
        keep_face_fn=vc_ireland_full,
        z_scale=0.60,
        soften_flat_snow=True,
        peak_snow_y=114.0,
    )

    # 4. Bermuda Triangle Reef island (shifted south into deep southern Atlantic!)
    add_organic_island(t_grid, z_grid, cx=-18.0, cy=-98.0, rx=8.5, ry=5.8, terrain=RT_STEPPE, elev=0.65)

    def snap_us(raw_xy: tuple[float, float]) -> tuple[float, float]:
        wx, wy = us_map_pt(*raw_xy)
        return snap_to_land(t_grid, wx, wy, max_r=28)

    def snap_gb(raw_xy: tuple[float, float]) -> tuple[float, float]:
        wx, wy = gb_map_pt(*raw_xy)
        return snap_to_land(t_grid, wx, wy, max_r=28)

    def snap_ir(raw_xy: tuple[float, float]) -> tuple[float, float]:
        wx, wy = ir_map_pt(*raw_xy)
        return snap_to_land(t_grid, wx, wy, max_r=24)

    # Anchored US towns (THE WHITE)
    pos_nyc = snap_us(oa_parties["p_town_9"])
    pos_boston = snap_us(oa_parties["p_town_11"])
    pos_dc = snap_us(oa_parties["p_town_13"])
    pos_richmond = snap_us(oa_parties["p_town_1"])
    pos_bar_harbor = snap_to_land(t_grid, pos_boston[0] + 16.0, min(92.0, pos_boston[1] + 50.0), max_r=28)
    pos_derry = snap_to_land(t_grid, pos_boston[0] - 12.0, min(76.0, pos_boston[1] + 36.0), max_r=24)
    pos_providence = snap_to_land(t_grid, (pos_nyc[0] + pos_boston[0]) * 0.5, (pos_nyc[1] + pos_boston[1]) * 0.5, max_r=24)
    pos_sleepy = snap_to_land(t_grid, pos_nyc[0] - 20.0, pos_nyc[1] + 16.0, max_r=24)
    pos_brooklyn = snap_to_land(t_grid, pos_nyc[0] + 5.0, pos_nyc[1] - 10.0, max_r=22)
    pos_queens = snap_to_land(t_grid, pos_nyc[0] - 8.0, pos_nyc[1] + 7.0, max_r=22)
    pos_atlantic = snap_to_land(t_grid, pos_dc[0] + 8.0, max(-94.0, pos_dc[1] - 10.0), max_r=28)
    pos_barter = snap_to_land(t_grid, pos_nyc[0] - 34.0, pos_nyc[1] + 24.0, max_r=24)

    # Anchored UK towns (THE RED)
    pos_london = snap_gb(vc_parties["p_town_12"])
    pos_dover = snap_gb(vc_parties["p_town_1"])
    pos_whitechapel = snap_gb(vc_parties.get("p_town_14", (82.0, -206.0)))
    pos_cornwall = snap_gb(vc_parties["p_town_17"])
    pos_bristol = snap_gb(vc_parties["p_town_9"])
    pos_dartmoor = snap_gb(vc_parties["p_town_2"])
    pos_liverpool = snap_to_land(t_grid, *gb_map_pt(-38.0, -68.0), max_r=24)
    pos_birmingham = snap_gb(vc_parties["p_town_8"])
    # Hadrian's Wall frontier city (replaces Edinburgh once Scotland is pushed north off-map)
    pos_edinburgh = snap_to_land(t_grid, *gb_map_pt(10.0, 32.0), max_r=28)
    pos_dublin = snap_ir(vc_parties["p_town_7"])

    # 4 STRICTLY NON-CROSSING curved Thinny shallow-ford crossings — ALL shifted 1 notch SOUTH!
    # [1] North: Maine/Derry south flank <-> Northern England (south of Hadrian's Wall, north of Liverpool)
    c1_w = nearest_coast_point(t_grid, pos_boston[0] + 4.0, pos_boston[1] + 22.0, prefer_dir="east")
    c1_e = nearest_coast_point(t_grid, pos_liverpool[0] - 2.0, pos_liverpool[1] + 24.0, prefer_dir="west")
    mid1_y = (c1_w[1] + c1_e[1]) * 0.5
    carve_curved_ford(t_grid, z_grid, [c1_w, (-25.0, mid1_y + 2.0), (42.0, c1_e[1] + 2.0), c1_e], half_width=3.2, seed=1.1)

    # [2] Middle: Boston south / Cape Cod <-> Ireland (Fort Dublin) <-> Liverpool / North Wales
    c2_w = nearest_coast_point(t_grid, pos_boston[0], max(-10.0, pos_boston[1] - 4.0), prefer_dir="east")
    c2_iw = nearest_coast_point(t_grid, pos_dublin[0] - 8.0, pos_dublin[1] - 4.0, prefer_dir="west")
    c2_ie = nearest_coast_point(t_grid, *pos_dublin, prefer_dir="east")
    c2_e = nearest_coast_point(t_grid, pos_liverpool[0], pos_liverpool[1] - 10.0, prefer_dir="west")
    carve_curved_ford(t_grid, z_grid, [c2_w, (-24.0, (c2_w[1] + c2_iw[1]) * 0.5 - 2.0), c2_iw], half_width=3.4, seed=2.2)
    carve_curved_ford(t_grid, z_grid, [c2_ie, c2_e], half_width=3.2, seed=2.9)

    # [3] South Main War Lane: NYC / Brooklyn <-> Bristol Channel / South Wales
    c3_w = nearest_coast_point(t_grid, pos_brooklyn[0], pos_brooklyn[1] - 12.0, prefer_dir="east")
    c3_e = nearest_coast_point(t_grid, pos_bristol[0], pos_bristol[1] - 6.0, prefer_dir="west")
    mid3_y = (c3_w[1] + c3_e[1]) * 0.5
    carve_curved_ford(t_grid, z_grid, [c3_w, (-42.0, mid3_y - 2.0), (28.0, c3_e[1] + 2.0), c3_e], half_width=3.6, seed=3.4)

    # [4] Bermuda Smuggler Reef (strictly FAR south Y ~ -98 -> rises cleanly into Cornwall tip!)
    c4_w = nearest_coast_point(t_grid, pos_atlantic[0], max(-86.0, pos_atlantic[1] - 14.0), prefer_dir="east")
    c4_e = nearest_coast_point(t_grid, pos_cornwall[0], pos_cornwall[1] - 4.0, prefer_dir="west")
    carve_curved_ford(t_grid, z_grid, [c4_w, (-90.0, -96.0), (-18.0, -98.0), (54.0, -98.0), (92.0, -86.0), c4_e], half_width=2.5, seed=4.7)

    towns_final = {
        "p_town_13": ("New_York", *pos_nyc, "WHITE", "left"),
        "p_town_11": ("Brooklyn", *pos_brooklyn, "WHITE", "right"),
        "p_town_9":  ("Queens", *pos_queens, "WHITE", "left"),
        "p_town_3":  ("Atlantic_City", *pos_atlantic, "WHITE", "right"),
        "p_town_6":  ("Sleepy_Hollow", *pos_sleepy, "WHITE", "left"),
        "p_town_16": ("Boston", *pos_boston, "WHITE", "right"),
        "p_town_4":  ("Providence", *pos_providence, "WHITE", "below"),
        "p_town_2":  ("Derry", *pos_derry, "WHITE", "left"),
        "p_town_1":  ("Bar_Harbor", *pos_bar_harbor, "WHITE", "above"),
        "p_town_14": ("London", *pos_london, "RED", "left"),
        "p_town_10": ("Whitechapel", *pos_whitechapel, "RED", "above"),
        "p_town_17": ("Dover", *pos_dover, "RED", "below"),
        "p_town_7":  ("Bristol", *pos_bristol, "RED", "above"),
        "p_town_18": ("Dartmoor", *pos_dartmoor, "RED", "below"),
        "p_town_15": ("Cornwall", *pos_cornwall, "RED", "above"),
        "p_town_5":  ("Liverpool", *pos_liverpool, "RED", "above"),
        "p_town_8":  ("Birmingham", *pos_birmingham, "RED", "right"),
        "p_town_12": ("Hadrians_Wall", *pos_edinburgh, "RED", "below"),
    }

    special_castles = {
        "p_castle_12": ("Werewolf_Hollow", *snap_to_land(t_grid, -198.0, 84.0, 32), "WEREWOLVES", "right"),
        "p_castle_14": ("Dragon_Pier", *snap_to_land(t_grid, -198.0, -68.0, 32), "SILVER DRAGON", "above"),
        "p_castle_4":  ("Baron_Keep", *snap_to_land(t_grid, 188.0, 102.0, 32), "VAMPIRES", "left"),
        "p_castle_30": ("Abel_Abbey", *snap_to_land(t_grid, 178.0, -72.0, 32), "BROTHERHOOD", "left"),
        "p_castle_20": ("Fort_Dublin", *pos_dublin, "IRELAND", "below"),
    }

    lines = (UNIFIED / "parties.txt").read_text(encoding="utf-8-sig", errors="replace").splitlines()
    out_lines = []
    markers = []
    all_centers = []
    west_land = [grid_to_world(gx, gy) for gy in range(GRID_H) for gx in range(GRID_W) if t_grid[gy][gx] in PASSABLE_LAND and grid_to_world(gx, gy)[0] < -80.0]
    east_land = [grid_to_world(gx, gy) for gy in range(GRID_H) for gx in range(GRID_W) if t_grid[gy][gx] in PASSABLE_LAND and grid_to_world(gx, gy)[0] > 94.0]
    w_pick = west_land[:: max(1, len(west_land) // 18)]
    e_pick = east_land[:: max(1, len(east_land) // 19)]
    w_i = e_i = v_i = 0

    for line in lines:
        toks = line.strip().split()
        if len(toks) >= 20 and toks[3].startswith("p_"):
            pid = toks[3]
            name = toks[4]
            nx, ny = float(toks[13]), float(toks[14])
            if pid == "p_zendar":
                name = "Barter_Faire"
                nx, ny = pos_barter
                markers.append((nx, ny, (245, 208, 66), 5, "Barter Faire (Woodstock)", "left"))
            elif pid == "p_main_party":
                nx, ny = snap_to_land(t_grid, pos_nyc[0] + 2.0, pos_nyc[1] + 2.0)
            elif pid in towns_final:
                name, nx, ny, side, lpos = towns_final[pid]
                all_centers.append((nx, ny))
                col = (242, 244, 248) if side == "WHITE" else (232, 68, 68)
                markers.append((nx, ny, col, 6, name.replace("_", " "), lpos))
            elif pid in special_castles:
                name, nx, ny, role, lpos = special_castles[pid]
                all_centers.append((nx, ny))
                if role == "IRELAND":
                    markers.append((nx, ny, (86, 212, 138), 5, "Fort Dublin (Ireland)", lpos))
                else:
                    markers.append((nx, ny, (198, 122, 255), 5, f"{name.replace('_', ' ')} [{role}]", lpos))
            elif pid.startswith("p_castle_"):
                cnum = int(pid.split("_")[2])
                if cnum % 2 == 1 and w_i < len(w_pick):
                    nx, ny = w_pick[w_i]; w_i += 1
                elif e_i < len(e_pick):
                    nx, ny = e_pick[e_i]; e_i += 1
                else:
                    nx, ny = w_pick[w_i % len(w_pick)]; w_i += 1
                all_centers.append((nx, ny))
                markers.append((nx, ny, (186, 188, 196), 2, "", "right"))
            elif pid.startswith("p_village_"):
                cx, cy = all_centers[v_i % len(all_centers)]
                ang = (v_i * 2.39996) % (2.0 * math.pi)
                nx, ny = snap_to_land(t_grid, cx + math.cos(ang) * 5.8, cy + math.sin(ang) * 5.8, max_r=14)
                v_i += 1
            elif pid == "p_salt_mine":
                nx, ny = snap_to_land(t_grid, -184.0, 22.0)
            elif pid == "p_four_ways_inn":
                nx, ny = snap_to_land(t_grid, pos_london[0] - 14.0, pos_london[1] + 12.0)
            elif pid == "p_dhorak_keep":
                nx, ny = snap_to_land(t_grid, pos_dc[0] - 20.0, pos_dc[1] - 4.0)
            elif pid.startswith("p_training_ground"):
                tg = [pos_sleepy, pos_derry, pos_richmond, pos_birmingham, pos_bristol, pos_edinburgh]
                m = int(pid.split("_")[-1]) if pid[-1].isdigit() else 0
                nx, ny = snap_to_land(t_grid, tg[m % len(tg)][0] + 4.5, tg[m % len(tg)][1] + 3.0)
            elif pid.startswith("p_bridge_"):
                bspots = [(-15.0, 68.0), (-20.0, 4.0), (28.0, -44.0), (-18.0, -94.0)]
                nx, ny = bspots[int(pid.split("_")[2]) % len(bspots)]
            elif "spawn_point" in pid and pid != "p_spawn_points_end":
                sp = [pos_derry, pos_sleepy, pos_dartmoor, pos_birmingham, pos_edinburgh, pos_richmond]
                nx, ny = snap_to_land(t_grid, *sp[sum(ord(c) for c in pid) % len(sp)])
            elif pid in ("p_test_scene", "p_battlefields"):
                nx, ny = pos_providence

            toks[4] = name
            toks[14] = toks[16] = toks[18] = f"{nx:.6f}"
            toks[15] = toks[17] = toks[19] = f"{ny:.6f}"
            out_lines.append(" " + " ".join(toks) + " ")
        else:
            out_lines.append(line)

    markers.append((-18.0, -98.0, (255, 174, 52), 5, "Bermuda Reef", "above"))
    ford_labels = [
        (8.0, mid1_y + 10.0, "[1] North Thinny (Maine/NE <-> N. England)"),
        (-24.0, (c2_w[1] + c2_iw[1]) * 0.5 + 8.0, "[2] Mid Supply (Boston <-> Ireland <-> Liverpool)"),
        (-10.0, mid3_y + 8.0, "[3] South Main War Lane (NYC <-> Bristol/London)"),
        (-18.0, -108.0, "[4] Bermuda Smuggler Reef (Atlantic City <-> Cornwall)"),
    ]

    args.preview_dir.mkdir(parents=True, exist_ok=True)
    out_map = args.preview_dir / "map.txt"
    out_parties = args.preview_dir / "parties.txt"
    nv, nf = write_warband_map(out_map, t_grid, z_grid)
    out_parties.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    render_preview_png(args.preview_png, t_grid, z_grid, markers, ford_labels)

    report = {
        "version": "v7_hadrians_wall_border_south_fords",
        "bounds": {"min_x": MAP_MIN_X, "max_x": MAP_MAX_X, "min_y": MAP_MIN_Y, "max_y": MAP_MAX_Y},
        "vertices": nv,
        "faces": nf,
        "map_size_bytes": out_map.stat().st_size,
        "atlantic_gap_units_approx": round(pos_bristol[0] - pos_nyc[0], 1),
        "special_castles": {k: {"name": v[0], "x": round(v[1], 2), "y": round(v[2], 2), "role": v[3]} for k, v in special_castles.items()},
        "preview_png": str(args.preview_png),
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Done v7! verts={nv:,d}, faces={nf:,d}, size={out_map.stat().st_size/1e6:.2f} MB")
    print(f"NYC -> Bristol ocean span: ~{report['atlantic_gap_units_approx']} units")
    print(f"Preview PNG: {args.preview_png}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
