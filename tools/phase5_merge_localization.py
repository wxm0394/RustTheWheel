#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 5: Localization fusion for build/RTW_Unified/.

1. Copies BloodWB languages/ (cn_s/ 13 CSVs, cns/ 13 CSVs, en/hints.csv with all 9
   hidden-chest/artifact riddles & faction lore clues) into build/RTW_Unified/languages/.
2. Appends clean Simplified Chinese entries for:
   - All 16 newly injected RTW-only items (item_kinds.csv, singular + _pl)
   - All 6 Splatterhouse MP clans + mp_factions_end (factions.csv)
3. Scans build/RTW_Unified/ compiled TXT tables against cn_s/*.csv and writes
   docs/phase5_localization_report.json with exact coverage percentages.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BLOODWB = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/BloodWB")
UNIFIED = PROJECT_ROOT / "build" / "RTW_Unified"
REPORT_PATH = PROJECT_ROOT / "docs" / "phase5_localization_report.json"

NEW_ITEM_ZH: dict[str, str] = {
    "itm_opium": "焦 油 ",
    "itm_lighter": "打 火 机 ",
    "itm_shovel2": "铁 铲 ",
    "itm_pitchfork2": "干 草 叉 ",
    "itm_m1a1": "军 用 步 枪 (30发 )",
    "itm_balaklava": "巴 拉 克 拉 瓦 头 套 ",
    "itm_fatiguehelmet": "作 战 头 盔 ",
    "itm_bloodyarmor": "血 染 长 裤 ",
    "itm_bloodyshoes": "血 染 战 靴 ",
    "itm_bloodygloves": "血 染 双 手 ",
    "itm_aviators": "飞 行 员 墨 镜 ",
    "itm_blackcap": "黑 色 鸭 舌 帽 ",
    "itm_swatmask": "狙 击 手 面 罩 ",
    "itm_swatarmor": "狙 击 手 护 甲 ",
    "itm_swatshoes": "狙 击 手 战 靴 ",
    "itm_swatgloves": "狙 击 手 手 套 ",
}

NEW_FACTION_ZH: dict[str, str] = {
    "fac_mp_clan_flesh": "血 肉 氏 族 ",
    "fac_mp_clan_gristle": "软 骨 氏 族 ",
    "fac_mp_clan_teeth": "獠 牙 氏 族 ",
    "fac_mp_clan_blood": "鲜 血 氏 族 ",
    "fac_mp_clan_bone": "骸 骨 氏 族 ",
    "fac_mp_clan_claws": "利 爪 氏 族 ",
}


def read_csv_keys(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    keys = set()
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if "|" in line:
            keys.add(line.split("|", 1)[0].strip())
    return keys


def append_missing_entries(csv_path: Path, entries: dict[str, str]) -> int:
    if not csv_path.is_file():
        return 0
    existing = read_csv_keys(csv_path)
    to_add = []
    for k, v in entries.items():
        if k not in existing:
            to_add.append(f"{k}|{v}")
    if not to_add:
        return 0
    raw = csv_path.read_text(encoding="utf-8-sig", errors="replace")
    sep = "\n" if raw.endswith("\n") or not raw else "\n"
    csv_path.write_text(raw + sep + "\n".join(to_add) + "\n", encoding="utf-8")
    return len(to_add)


def extract_txt_ids(path: Path, prefix: str, faction_mode: bool = False) -> list[str]:
    lines = [l.strip() for l in path.read_text(encoding="utf-8-sig", errors="replace").splitlines() if l.strip()]
    if faction_mode:
        out = []
        n = int(lines[1].split()[0])
        i = 2
        while i < len(lines) and len(out) < n:
            parts = lines[i].split()
            out.append(parts[1] if parts[0] == "0" and len(parts) > 1 and parts[1].startswith("fac_") else parts[0])
            i += 2
        return out
    return [l.split()[0] for l in lines[2:] if l.split()[0].startswith(prefix)]


def main() -> int:
    src_lang = BLOODWB / "languages"
    dst_lang = UNIFIED / "languages"
    if dst_lang.exists():
        shutil.rmtree(dst_lang)
    shutil.copytree(src_lang, dst_lang)
    print(f"Copied BloodWB languages/ -> {dst_lang} (incl. cn_s, cns, en/hints.csv with 9 clues)")

    # Expand item entries with _pl plural keys
    item_entries = {}
    for k, v in NEW_ITEM_ZH.items():
        item_entries[k] = v
        item_entries[f"{k}_pl"] = v

    added_stats = {}
    for sub in ("cn_s", "cns"):
        a_itm = append_missing_entries(dst_lang / sub / "item_kinds.csv", item_entries)
        a_fac = append_missing_entries(dst_lang / sub / "factions.csv", NEW_FACTION_ZH)
        added_stats[sub] = {"items_added": a_itm, "factions_added": a_fac}
        print(f"  [{sub}] Added {a_itm} RTW item keys + {a_fac} MP clan faction keys")

    # Coverage check against cn_s
    checks = [
        ("factions", "factions.txt", "fac_", "factions.csv", True),
        ("items", "item_kinds1.txt", "itm_", "item_kinds.csv", False),
        ("troops", "troops.txt", "trp_", "troops.csv", False),
        ("party_templates", "party_templates.txt", "pt_", "party_templates.csv", False),
    ]
    coverage = {}
    for label, txt_name, prefix, csv_name, fac_mode in checks:
        ids = extract_txt_ids(UNIFIED / txt_name, prefix, faction_mode=fac_mode)
        csv_keys = read_csv_keys(dst_lang / "cn_s" / csv_name)
        present = [x for x in ids if x in csv_keys]
        missing = [x for x in ids if x not in csv_keys and not x.endswith("_end")]
        pct = round(100.0 * len(present) / max(1, len(ids)), 1)
        coverage[label] = {
            "total": len(ids),
            "translated": len(present),
            "coverage_pct": pct,
            "missing_count": len(missing),
            "missing_sample": missing[:15],
        }
        print(f"  [cn_s coverage] {label:16s}: {len(present):4d}/{len(ids):4d} ({pct:5.1f}%) | missing(excl *_end)={len(missing)}")

    report = {
        "languages_dir": str(dst_lang),
        "added_entries": added_stats,
        "cn_s_coverage": coverage,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved localization report to: {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
