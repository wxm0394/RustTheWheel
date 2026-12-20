#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 2.6: Strip cross-BRF duplicate entries from splatterhouse.brf.

All 21 cross-BRF duplicates detected in docs/phase2_asset_report.json live in
splatterhouse.brf (loaded last) and duplicate entries already present in
my_textures.brf, my_materials.brf, blood.brf, and bloodyhands.brf.
Backs up original splatterhouse.brf once to build/_phase2_backup/Resource/,
writes deduplicated splatterhouse.brf, and verifies 0 duplicates across all 24 BRFs.
"""

from __future__ import annotations

import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.phase2_merge_assets import (
    DEFAULT_BACKUP,
    DEFAULT_REPORT,
    DEFAULT_RTW_BUILD,
    parse_brf,
    serialize_brf,
)


def main() -> int:
    res_dir = DEFAULT_RTW_BUILD / "Resource"
    splat_path = res_dir / "splatterhouse.brf"
    backup_path = DEFAULT_BACKUP / "Resource" / "splatterhouse.brf"

    if not splat_path.is_file():
        print(f"ERROR: Missing {splat_path}")
        return 1

    if not backup_path.is_file():
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(splat_path, backup_path)
        print(f"Backed up original splatterhouse.brf -> {backup_path}")

    other_names: dict[str, set[str]] = defaultdict(set)
    for p in sorted(res_dir.glob("*.brf")):
        if p.name.casefold() == "splatterhouse.brf":
            continue
        for sec in parse_brf(p.read_bytes()):
            tag = sec["tag"]
            if tag in ("rfver", "end"):
                continue
            for name, _ in sec["entries"]:
                other_names[tag].add(name.casefold())

    secs = parse_brf(backup_path.read_bytes())
    removed: dict[str, list[str]] = defaultdict(list)
    new_secs = []
    for sec in secs:
        tag = sec["tag"]
        if tag in ("rfver", "end"):
            new_secs.append(sec)
            continue
        kept_entries = []
        seen_local = set()
        for name, raw in sec["entries"]:
            key = name.casefold()
            if key in other_names[tag] or key in seen_local:
                removed[tag].append(name)
                continue
            seen_local.add(key)
            kept_entries.append((name, raw))
        new_secs.append({"tag": tag, "raw_tag": sec.get("raw_tag", tag), "entries": kept_entries})

    out_bytes = serialize_brf(new_secs)
    verify_secs = parse_brf(out_bytes)
    splat_path.write_bytes(out_bytes)

    print(f"Updated splatterhouse.brf: {backup_path.stat().st_size:,d} B -> {len(out_bytes):,d} B")
    for tag, names in sorted(removed.items()):
        print(f"  Removed {len(names)} duplicate {tag}(s): {names}")
    print(f"  Remaining sections: { {s['tag']: len(s['entries']) for s in verify_secs if s['tag'] not in ('rfver', 'end')} }")

    seen_all: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for p in sorted(res_dir.glob("*.brf")):
        for sec in parse_brf(p.read_bytes()):
            tag = sec["tag"]
            if tag in ("rfver", "end"):
                continue
            for name, _ in sec["entries"]:
                seen_all[tag][name.casefold()].append(f"{p.name}:{name}")

    cross_dups = {}
    for tag, nmap in seen_all.items():
        dups = {k: v for k, v in sorted(nmap.items()) if len(v) > 1}
        if dups:
            cross_dups[tag] = dups

    if DEFAULT_REPORT.is_file():
        rep = json.loads(DEFAULT_REPORT.read_text(encoding="utf-8"))
        rep["brf"]["cross_brf_duplicates"] = cross_dups
        rep["brf"]["splatterhouse_dedup_removed"] = dict(removed)
        DEFAULT_REPORT.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    if cross_dups:
        print(f"FAIL: Remaining cross-BRF duplicates: {cross_dups}")
        return 1
    print("PASS: Zero cross-BRF duplicates across all 24 local BRF files!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
