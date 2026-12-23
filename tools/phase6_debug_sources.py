#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Debug utility: dump exact town anchor coords + raw PNG thumbnails of both
1860s Old America 1.5 and Viking Conquest maps so Phase 6 v2 uses
100% isotropic scaling, exact rotation, and zero clipped coastlines.
"""

from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.phase6_generate_thinny_map import (
    MODULES_ROOT,
    RT_WATER,
    TERRAIN_COLORS,
    parse_warband_map,
    rasterize_source_region,
)


def dump_towns(label: str, parties_path: Path, rotate_180: bool = False) -> None:
    lines = parties_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    print(f"\n=== {label} town anchors (rotate_180={rotate_180}) ===")
    for line in lines:
        toks = line.strip().split()
        if len(toks) >= 16 and toks[3].startswith("p_town_"):
            x, y = float(toks[13]), float(toks[14])
            if rotate_180:
                x, y = -x, -y
            print(f"  {toks[3]:10s} {toks[4]:32s} x={x:8.2f} y={y:8.2f}")


def save_raw_png(out_png: Path, t_grid: list[list[int]], scale: int = 2) -> None:
    res = len(t_grid)
    W = H = res * scale
    buf = bytearray(W * H * 3)
    for gy in range(res):
        iy0 = (res - 1 - gy) * scale
        for gx in range(res):
            r, g, b = TERRAIN_COLORS.get(t_grid[gy][gx], (88, 124, 72))
            # Draw faint grid every 10% of image to read coordinates easily
            if gx % (res // 10) == 0 or gy % (res // 10) == 0:
                r, g, b = min(255, r + 35), min(255, g + 35), min(255, b + 35)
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
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    out_png.write_bytes(png)


def main() -> int:
    # 1. 1860s Old America 1.5 (unrotated first, print bounds & towns)
    p_1860 = MODULES_ROOT / "1860s Old America 1.5"
    dump_towns("1860s Old America 1.5 (raw)", p_1860 / "parties.txt", rotate_180=False)
    v1, f1 = parse_warband_map(p_1860 / "map.txt", rotate_180=False)
    xs = [p[0] for p in v1]
    ys = [p[1] for p in v1]
    box1 = (min(xs), max(xs), min(ys), max(ys))
    print(f"1860s raw map bounds: x=[{box1[0]:.1f}, {box1[1]:.1f}], y=[{box1[2]:.1f}, {box1[3]:.1f}]")
    g1, _ = rasterize_source_region(v1, f1, box1, res=240)
    out1 = PROJECT_ROOT / "docs" / "debug_raw_1860s.png"
    save_raw_png(out1, g1, scale=2)
    print(f"Saved: {out1}")

    # 2. Viking Conquest
    p_vc = MODULES_ROOT / "Viking Conquest"
    dump_towns("Viking Conquest (raw)", p_vc / "parties.txt", rotate_180=False)
    v2, f2 = parse_warband_map(p_vc / "map.txt", rotate_180=False)
    xs2 = [p[0] for p in v2]
    ys2 = [p[1] for p in v2]
    box2 = (min(xs2), max(xs2), min(ys2), max(ys2))
    print(f"VC raw map bounds: x=[{box2[0]:.1f}, {box2[1]:.1f}], y=[{box2[2]:.1f}, {box2[3]:.1f}]")
    g2, _ = rasterize_source_region(v2, f2, box2, res=240)
    out2 = PROJECT_ROOT / "docs" / "debug_raw_vc.png"
    save_raw_png(out2, g2, scale=2)
    print(f"Saved: {out2}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
