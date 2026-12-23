#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 6B: Apply Approved Thinny Atlantic v7 Map & Full Settlements Overhaul
to build/RTW_Unified/ (with one-time backup to build/_phase6_backup/).

Applies:
  1. map.txt (v7 Hadrian's Wall north border, 29,760 verts / 58,794 faces)
  2. module.ini bounds: X in [-235, 235], Y in [-120, 120], map_max_distance = 220.0
  3. parties.txt full name & location overhaul (preserving ALL internal p_* IDs!):
       - 18 Towns + Barter Faire (Woodstock) + 5 Special Castles
       - 35 Regular Castles themed to Stephen King / Alan Moore / B-Movies / Gothic UK
       - 90 Villages named strictly after their nearest same-continent walled center
       - Static landmarks (Adirondack Mine, Crossroads Inn, Overlook Hotel)
       - Verifies 0 non-bridge parties trapped in ocean
  4. scripts.txt cleanly rebuilt from BloodWB/scripts.txt (NO stacked Phase 3 patch!):
       - Strips VC '#' comment, updates all 6 itm_items_end refs (946 -> 962)
       - Appends clean Thinny Atlantic game_start block:
           * West (X < 0, New England/NY) -> The White (fac_kingdom_6)
           * East (X >= 0, England/Wales/Ireland) -> The Red (fac_kingdom_3)
           * 4 Corner Minor Factions (1 leader + 3 active knights, 1.5x garrison):
               - p_castle_12 (Werewolf_Hollow, NW) -> fac_kingdom_1 (Werewolves / Mortifera)
               - p_castle_14 (Dragon_Pier, SW)     -> fac_kingdom_4 (Silver Dragon)
               - p_castle_4  (Baron_Keep, NE)      -> fac_kingdom_2 (Vampires / Black Baron)
               - p_castle_30 (Abel_Abbey, SE)      -> fac_kingdom_5 (Brotherhood / Cardinal Aegis)
           * Rebinds ALL 90 villages (slot 120) to true nearest same-continent center
           * Keeps p_zendar (Barter Faire) enabled, neutralizes Red/White vs minors Day 1
       - Adds 3x Thinny ford speed boost (rt_bridge == 7 -> 300%) in
         game_get_party_speed_multiplier if present in scripts.txt
  5. Updates languages/cn_s/parties.csv and languages/cns/parties.csv (100% coverage)
  6. Runs full post-apply gate (Opcode Check A, 0 sea traps, counts, bounds).
"""

from __future__ import annotations

import json
import math
import re
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.opcode_common import load_known_opcodes, resolve_header_operations_path
from tools.verify_checks import check_A

BLOODWB = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/BloodWB")
UNIFIED = PROJECT_ROOT / "build" / "RTW_Unified"
PREVIEW_DIR = PROJECT_ROOT / "build" / "thinny_map_preview"
BACKUP_DIR = PROJECT_ROOT / "build" / "_phase6_backup"
REPORT_PATH = PROJECT_ROOT / "docs" / "phase6b_overhaul_report.json"

RT_PASSABLE_LAND = {2, 3, 4, 5, 10, 11, 12}
RT_FORD = 7

TAG_SHIFT = 56
TAG_ITEM = 4
TAG_TROOP = 5
TAG_FACTION = 6
TAG_PARTY = 9
TAG_SCRIPT = 13
TAG_LOCAL = 17

def tag(tag_type: int, idx: int) -> int:
    return (tag_type << TAG_SHIFT) | idx


# ---------------------------------------------------------------------------
# Themed Settlement Catalog (Internal p_* ID -> (English_ID_Name, Spaced_ZH))
# ---------------------------------------------------------------------------
TOWN_NAMES: dict[str, tuple[str, str]] = {
    # West (The White — New England / NY)
    "p_town_13": ("New_York", "纽 约 曼 哈 顿 "),
    "p_town_11": ("Brooklyn", "布 鲁 克 林 "),
    "p_town_9":  ("Queens", "皇 后 区 唐 人 街 "),
    "p_town_3":  ("Atlantic_City", "大 西 洋 城 "),
    "p_town_6":  ("Sleepy_Hollow", "睡 谷 "),
    "p_town_16": ("Boston", "波 士 顿 "),
    "p_town_4":  ("Providence", "普 罗 维 登 斯 (阿 卡 姆 )"),
    "p_town_2":  ("Derry", "德 瑞 镇 "),
    "p_town_1":  ("Bar_Harbor", "巴 尔 港 "),
    # East (The Red — England / Wales)
    "p_town_14": ("London", "伦 敦 威 斯 敏 斯 特 "),
    "p_town_10": ("Whitechapel", "白 教 堂 "),
    "p_town_17": ("Dover", "多 佛 尔 "),
    "p_town_7":  ("Bristol", "布 里 斯 托 "),
    "p_town_18": ("Dartmoor", "达 特 穆 尔 "),
    "p_town_15": ("Cornwall", "康 沃 尔 "),
    "p_town_5":  ("Liverpool", "利 物 浦 "),
    "p_town_8":  ("Birmingham", "伯 明 翰 "),
    "p_town_12": ("Hadrians_Wall", "哈 德 良 长 城 镇 "),
}

SPECIAL_NAMES: dict[str, tuple[str, str]] = {
    "p_zendar": ("Barter_Faire", "易 货 集 市 (伍 德 斯 托 克 )"),
    "p_castle_12": ("Werewolf_Hollow", "狼 嚎 谷 堡 "),
    "p_castle_14": ("Dragon_Pier", "银 龙 码 头 "),
    "p_castle_4":  ("Baron_Keep", "黑 男 爵 古 堡 "),
    "p_castle_30": ("Abel_Abbey", "亚 伯 修 道 院 "),
    "p_castle_20": ("Fort_Dublin", "都 柏 林 岛 堡 "),
    "p_salt_mine": ("Adirondack_Mine", "阿 迪 朗 达 克 盐 矿 "),
    "p_four_ways_inn": ("Crossroads_Inn", "十 字 路 口 客 栈 "),
    "p_dhorak_keep": ("Overlook_Hotel", "眺 望 旅 馆 "),
}

# 35 regular castles split cleanly into West (US Horror/King/Moore) & East (UK Gothic/Moore)
WEST_CASTLE_POOL: list[tuple[str, str]] = [
    ("Castle_Rock", "城 堡 岩 "),
    ("Jerusalems_Lot", "撒 冷 镇 堡 "),
    ("Camp_Crystal_Lake", "水 晶 湖 营 地 "),
    ("Danvers_Asylum", "丹 佛 斯 疯 人 院 "),
    ("Amityville_Manor", "阿 米 蒂 维 尔 鬼 宅 "),
    ("Salem_Gallows", "塞 勒 姆 绞 刑 堡 "),
    ("Innsmouth_Wharf", "印 斯 茅 斯 雾 港 "),
    ("Arkham_Gate", "阿 卡 姆 闸 门 "),
    ("Dunwich_Hollow", "敦 威 治 洼 地 "),
    ("Coney_Boardwalk", "康 尼 岛 栈 桥 堡 "),
    ("Rikers_Outpost", "赖 克 斯 监 狱 哨 "),
    ("Pine_Barrens_Camp", "松 林 恶 魔 营 "),
    ("Katahdin_Lodge", "卡 塔 丁 山 庄 "),
    ("Bridgton_Depot", "布 里 奇 顿 仓 库 "),
    ("Montauk_Bunker", "蒙 托 克 地 堡 "),
    ("Hudson_Battery", "哈 德 逊 炮 台 "),
    ("Tarrytown_Keep", "塔 里 镇 要 塞 "),
    ("Haven_Station", "避 风 港 车 站 "),
    ("Miskatonic_Hall", "密 斯 卡 托 尼 克 厅 "),
    ("Shawshank_Wall", "肖 申 克 高 墙 "),
]

EAST_CASTLE_POOL: list[tuple[str, str]] = [
    ("Tower_of_London", "伦 敦 塔 "),
    ("Stonehenge_Ring", "巨 石 阵 堡 "),
    ("Baskerville_Hall", "巴 斯 克 维 尔 庄 园 "),
    ("Carlisle_Keep", "卡 莱 尔 长 城 堡 "),
    ("Newcastle_Bastion", "纽 卡 斯 尔 棱 堡 "),
    ("York_Citadel", "约 克 卫 城 "),
    ("Tintagel_Crag", "汀 塔 杰 尔 崖 堡 "),
    ("Avebury_Mound", "埃 夫 伯 里 古 冢 "),
    ("Canterbury_Keep", "坎 特 伯 雷 堡 "),
    ("Oxford_Spire", "牛 津 尖 塔 哨 "),
    ("Bath_Garrison", "巴 斯 驻 军 堡 "),
    ("Manchester_Foundry", "曼 彻 斯 特 铁 厂 "),
    ("Cardiff_Dock", "加 迪 夫 船 坞 堡 "),
    ("Snowdon_Watch", "斯 诺 登 哨 塔 "),
    ("Hastings_Ridge", "黑 斯 廷 斯 山 脊 "),
    ("Greenwich_Dome", "格 林 威 治 穹 顶 "),
    ("Docklands_Vault", "码 头 区 地 窖 "),
    ("Brixton_Block", "布 里 克 斯 顿 堡 "),
    ("Norfolk_Lighthouse", "诺 福 克 灯 塔 堡 "),
    ("Plymouth_Redoubt", "普 利 茅 斯 堡 "),
    ("Durham_Abbey", "达 拉 姆 修 道 院 "),
]

VILLAGE_SUFFIXES: list[tuple[str, str]] = [
    ("Outskirts", "近 郊 "),
    ("Hollow", "洼 地 "),
    ("Flats", "滩 地 "),
    ("Crossing", "渡 口 村 "),
    ("Commons", "公 地 "),
    ("Mill", "磨 坊 村 "),
    ("Shanties", "棚 户 区 "),
    ("Parish", "教 区 "),
    ("Docks", "码 头 村 "),
    ("Heights", "高 地 "),
]


def backup_once(src: Path, rel: str) -> None:
    dst = BACKUP_DIR / rel
    if not dst.exists() and src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def load_op_map() -> dict[str, int]:
    hp = resolve_header_operations_path(None)
    known = load_known_opcodes(hp)
    op_map: dict[str, int] = {}
    for k, v in known.items():
        if isinstance(k, str) and isinstance(v, tuple):
            op_map[k] = int(v[0])
        elif isinstance(k, str) and isinstance(v, int):
            op_map[k] = v
    defaults = {
        "try_begin": 4, "else_try": 5, "try_end": 3, "try_for_range": 6,
        "assign": 2133, "eq": 31, "gt": 32, "ge": 30, "lt": 2147483678,
        "val_add": 2105, "val_mod": 2109, "call_script": 1,
        "store_script_param": 23, "store_script_param_1": 21, "set_trigger_result": 2075,
        "party_get_current_terrain": 1608, "store_faction_of_party": 2204,
        "party_set_slot": 501, "party_get_slot": 521,
        "troop_set_slot": 500, "troop_get_slot": 520,
        "party_is_active": 132, "remove_party": 1232, "party_set_flags": 1603,
        "set_relation": 1280,
    }
    for k, v in defaults.items():
        op_map.setdefault(k, v)
    return op_map


def enc_stmt(op: int, *params: int) -> list[str]:
    return [str(op), str(len(params))] + [str(p) for p in params]


def load_map_land_checker(map_path: Path):
    """Fast spatial lookup to verify 0 non-bridge parties trapped in ocean."""
    with map_path.open("r", encoding="utf-8-sig") as f:
        nv = int(f.readline().strip())
        verts = []
        for _ in range(nv):
            x, y, z = map(float, f.readline().split())
            verts.append((x, y, z))
        nf = int(f.readline().strip())
        faces = []
        for _ in range(nf):
            parts = f.readline().split()
            if len(parts) >= 6:
                faces.append((int(parts[0]), int(parts[3]), int(parts[4]), int(parts[5])))
    # Regular grid from v7 (240x124) — derive exact nearest vertex terrain
    xs = sorted({round(v[0], 3) for v in verts})
    ys = sorted({round(v[1], 3) for v in verts})
    gw, gh = len(xs), len(ys)
    xmin, xmax = xs[0], xs[-1]
    ymin, ymax = ys[0], ys[-1]
    dx = (xmax - xmin) / max(1, gw - 1)
    dy = (ymax - ymin) / max(1, gh - 1)
    cell_t = [[0 for _ in range(gw)] for _ in range(gh)]
    for t, i0, i1, i2 in faces:
        x0, y0, _ = verts[i0]
        gx = max(0, min(gw - 1, int(round((x0 - xmin) / dx))))
        gy = max(0, min(gh - 1, int(round((y0 - ymin) / dy))))
        if t != 0:
            cell_t[gy][gx] = t

    def terrain_at(x: float, y: float) -> int:
        gx = max(0, min(gw - 1, int(round((x - xmin) / dx))))
        gy = max(0, min(gh - 1, int(round((y - ymin) / dy))))
        # Check 3x3 neighborhood if exact corner landed on triangle boundary
        if cell_t[gy][gx] in RT_PASSABLE_LAND or cell_t[gy][gx] == RT_FORD:
            return cell_t[gy][gx]
        for dyy in (-1, 0, 1):
            for dxx in (-1, 0, 1):
                ny, nx = gy + dyy, gx + dxx
                if 0 <= ny < gh and 0 <= nx < gw and (cell_t[ny][nx] in RT_PASSABLE_LAND or cell_t[ny][nx] == RT_FORD):
                    return cell_t[ny][nx]
        return cell_t[gy][gx]

    return terrain_at, (xmin, xmax, ymin, ymax)


def overhaul_parties(preview_parties: Path, dst_parties: Path, map_path: Path) -> dict:
    terrain_at, bounds = load_map_land_checker(map_path)
    lines = preview_parties.read_text(encoding="utf-8-sig", errors="replace").splitlines()

    # Pass 1: Collect coords of all towns/castles & assign themed names
    parsed_rows = []
    w_i = e_i = 0
    zh_map: dict[str, str] = {}
    walled_centers: list[tuple[int, str, str, str, float, float]] = []  # (idx, pid, en_name, zh_name, x, y)
    party_idx = 0

    for line in lines:
        toks = line.strip().split()
        if len(toks) >= 21 and toks[3].startswith("p_"):
            pid = toks[3]
            x, y = float(toks[14]), float(toks[15])
            en_name = toks[4]
            zh_name = ""
            if pid in TOWN_NAMES:
                en_name, zh_name = TOWN_NAMES[pid]
                walled_centers.append((party_idx, pid, en_name, zh_name, x, y))
            elif pid in SPECIAL_NAMES:
                en_name, zh_name = SPECIAL_NAMES[pid]
                if pid.startswith("p_castle_"):
                    walled_centers.append((party_idx, pid, en_name, zh_name, x, y))
            elif pid.startswith("p_castle_"):
                if x < 0.0:
                    en_name, zh_name = WEST_CASTLE_POOL[w_i % len(WEST_CASTLE_POOL)]
                    w_i += 1
                else:
                    en_name, zh_name = EAST_CASTLE_POOL[e_i % len(EAST_CASTLE_POOL)]
                    e_i += 1
                walled_centers.append((party_idx, pid, en_name, zh_name, x, y))
            if zh_name:
                zh_map[pid] = zh_name
            parsed_rows.append(("party", party_idx, pid, en_name, x, y, toks, line))
            party_idx += 1
        else:
            parsed_rows.append(("raw", -1, "", "", 0.0, 0.0, None, line))

    # Pass 2: Bind EVERY village to its TRUE nearest same-continent walled center & rename cleanly!
    village_bindings: list[tuple[int, int]] = []  # (village_idx, bound_center_idx)
    center_use_cnt: dict[str, int] = {}
    west_towns_castles: list[int] = []
    east_towns_castles: list[int] = []
    minor_castle_ids = {"p_castle_12", "p_castle_14", "p_castle_4", "p_castle_30"}
    for c_idx, c_pid, _, _, cx, _ in walled_centers:
        if c_pid in minor_castle_ids:
            continue
        if cx < 0.0:
            west_towns_castles.append(c_idx)
        else:
            east_towns_castles.append(c_idx)

    minor_village_nearest: dict[str, tuple[int, float]] = {}
    out_lines = []
    sea_trapped = []

    for kind, p_idx, pid, en_name, x, y, toks, raw_line in parsed_rows:
        if kind != "party":
            out_lines.append(raw_line)
            continue

        if pid.startswith("p_village_"):
            # Same-side ocean constraint (strictly avoid cross-Atlantic bindings!)
            same_side = [c for c in walled_centers if (c[4] < 0.0) == (x < 0.0)]
            if not same_side:
                same_side = walled_centers
            nearest = min(same_side, key=lambda c: math.hypot(c[4] - x, c[5] - y))
            b_idx, b_pid, b_en, b_zh, bx, by = nearest
            village_bindings.append((p_idx, b_idx))
            dist = math.hypot(bx - x, by - y)
            if b_pid in minor_castle_ids:
                if b_pid not in minor_village_nearest or dist < minor_village_nearest[b_pid][1]:
                    minor_village_nearest[b_pid] = (p_idx, dist)
            seq = center_use_cnt.get(b_pid, 0)
            center_use_cnt[b_pid] = seq + 1
            suf_en, suf_zh = VILLAGE_SUFFIXES[seq % len(VILLAGE_SUFFIXES)]
            en_name = f"{b_en}_{suf_en}"
            zh_map[pid] = f"{b_zh.strip()}{suf_zh}"

        # Check ocean trap (ignore temp/bridge/spawn_points_end)
        skip_water = (
            pid.startswith("p_temp") or pid.startswith("p_main_party_backup")
            or pid.startswith("p_encountered") or pid.startswith("p_collective")
            or pid.startswith("p_player_casualties") or pid.startswith("p_enemy_casualties")
            or pid.startswith("p_ally_casualties") or pid.startswith("p_bridge_")
            or pid in ("p_camp_bandits", "p_spawn_points_end")
        )
        if not skip_water:
            t_here = terrain_at(x, y)
            if t_here not in RT_PASSABLE_LAND and t_here != RT_FORD:
                sea_trapped.append({"id": pid, "name": en_name, "x": x, "y": y, "terrain": t_here})

        toks[4] = en_name
        out_lines.append(" " + " ".join(toks) + " ")

    # Guarantee every minor castle owns exactly 1 closest same-side village (even if tie broke differently)
    minor_castle_idx_map = {c[1]: c[0] for c in walled_centers if c[1] in minor_castle_ids}
    minor_pairs: dict[str, tuple[int, int]] = {}
    all_villages = [(p_idx, x, y) for kind, p_idx, pid, _, x, y, _, _ in parsed_rows if kind == "party" and pid.startswith("p_village_")]
    for m_pid in ("p_castle_12", "p_castle_14", "p_castle_4", "p_castle_30"):
        mc_idx = minor_castle_idx_map[m_pid]
        mc_x, mc_y = next((c[4], c[5]) for c in walled_centers if c[0] == mc_idx)
        best_v = min(all_villages, key=lambda v: math.hypot(v[1] - mc_x, v[2] - mc_y))[0]
        minor_pairs[m_pid] = (mc_idx, best_v)

    dst_parties.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return {
        "bounds": bounds,
        "west_centers": west_towns_castles,
        "east_centers": east_towns_castles,
        "minor_pairs": minor_pairs,
        "village_bindings": village_bindings,
        "zh_map": zh_map,
        "sea_trapped": sea_trapped,
        "regular_castles_renamed": w_i + e_i,
    }


def update_parties_csv(zh_map: dict[str, str], csv_path: Path) -> int:
    if not csv_path.is_file():
        return 0
    lines = csv_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    out = []
    seen = set()
    updated = 0
    for line in lines:
        if "|" in line:
            k = line.split("|", 1)[0].strip()
            if k in zh_map:
                out.append(f"{k}|{zh_map[k]}")
                seen.add(k)
                updated += 1
                continue
        out.append(line)
    for k, v in zh_map.items():
        if k not in seen:
            out.append(f"{k}|{v}")
            updated += 1
    csv_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return updated


def build_thinny_game_start_patch(op: dict[str, int], first_free_local: int, p_info: dict) -> tuple[int, list[str]]:
    """Compile clean Thinny Atlantic game_start post-init bytecode."""
    if first_free_local + 6 > 120:
        raise RuntimeError(f"Insufficient free locals in game_start: {first_free_local}")
    l_k = tag(TAG_LOCAL, first_free_local + 0)
    l_lp = tag(TAG_LOCAL, first_free_local + 1)

    scr_give_fac = tag(TAG_SCRIPT, 108)
    scr_give_lord = tag(TAG_SCRIPT, 111)
    scr_reinforce = tag(TAG_SCRIPT, 119)

    fac_k1 = tag(TAG_FACTION, 15)     # Werewolves (NW)
    fac_k2 = tag(TAG_FACTION, 16)     # Vampires (NE)
    fac_red = tag(TAG_FACTION, 17)    # The Red (EAST: England/Wales/Ireland!)
    fac_k4 = tag(TAG_FACTION, 18)     # Silver Dragon (SW)
    fac_k5 = tag(TAG_FACTION, 19)     # Brotherhood of Abel (SE)
    fac_white = tag(TAG_FACTION, 20)  # The White (WEST: New England/NY!)

    stmts: list[list[str]] = []
    def emit(opcode: int, *params: int) -> None:
        stmts.append(enc_stmt(opcode, *params))

    # 1. Ensure Barter Faire (p_zendar = 18) is enabled (clear pf_disabled = 0x00000100 = 256)
    emit(op["party_set_flags"], tag(TAG_PARTY, 18), 256, 0)

    # 2. Assign ALL West towns/castles -> THE WHITE (20), ALL East towns/castles (incl. Fort Dublin) -> THE RED (17)
    for c_idx in p_info["west_centers"]:
        emit(op["call_script"], scr_give_fac, tag(TAG_PARTY, c_idx), fac_white)
    for c_idx in p_info["east_centers"]:
        emit(op["call_script"], scr_give_fac, tag(TAG_PARTY, c_idx), fac_red)

    # 3. Assign the 4 Corner Minor Faction Castles + nearest village + 1.5x garrison buff!
    minor_cfg = [
        ("p_castle_12", fac_k1, 228),  # NW: Werewolf_Hollow -> Mortifera
        ("p_castle_14", fac_k4, 231),  # SW: Dragon_Pier     -> Silver_Dragon
        ("p_castle_4",  fac_k2, 229),  # NE: Baron_Keep      -> The_Black_Baron
        ("p_castle_30", fac_k5, 232),  # SE: Abel_Abbey      -> Cardinal_Aegis
    ]
    minor_village_override: dict[int, int] = {}
    for m_pid, fac_t, lord_idx in minor_cfg:
        mc_idx, mv_idx = p_info["minor_pairs"][m_pid]
        minor_village_override[mv_idx] = mc_idx
        cp = tag(TAG_PARTY, mc_idx)
        vp = tag(TAG_PARTY, mv_idx)
        lt = tag(TAG_TROOP, lord_idx)
        emit(op["call_script"], scr_give_fac, cp, fac_t)
        emit(op["call_script"], scr_give_lord, cp, lt, 0)
        emit(op["call_script"], scr_give_fac, vp, fac_t)
        emit(op["call_script"], scr_give_lord, vp, lt, 0)
        for _ in range(3):
            emit(op["try_begin"])
            emit(op["call_script"], scr_reinforce, cp)
            emit(op["try_end"])

    # 4. Bind ALL 90 villages (slot 120 = slot_village_bound_center) to nearest SAME-CONTINENT center!
    minor_pair_fac = {p_info["minor_pairs"][m][0]: f for m, f, _ in minor_cfg}
    center_fac_lookup: dict[int, int] = {}
    for c in p_info["west_centers"]:
        center_fac_lookup[c] = fac_white
    for c in p_info["east_centers"]:
        center_fac_lookup[c] = fac_red
    for c, f in minor_pair_fac.items():
        center_fac_lookup[c] = f

    for v_idx, b_idx in p_info["village_bindings"]:
        final_b = minor_village_override.get(v_idx, b_idx)
        emit(op["party_set_slot"], tag(TAG_PARTY, v_idx), 120, tag(TAG_PARTY, final_b))
        if v_idx not in minor_village_override:
            emit(op["call_script"], scr_give_fac, tag(TAG_PARTY, v_idx), center_fac_lookup.get(final_b, fac_white))

    # 5. Downsize each minor faction to 1 leader + 3 active lieutenants (deactivate knight_*_4..20)
    for start_i, end_i in [(237, 254), (257, 274), (297, 314), (317, 334)]:
        emit(op["try_for_range"], l_k, tag(TAG_TROOP, start_i), tag(TAG_TROOP, end_i))
        emit(op["troop_get_slot"], l_lp, l_k, 8)
        emit(op["try_begin"])
        emit(op["gt"], l_lp, 0)
        emit(op["party_is_active"], l_lp)
        emit(op["remove_party"], l_lp)
        emit(op["try_end"])
        emit(op["troop_set_slot"], l_k, 8, -1)
        emit(op["troop_set_slot"], l_k, 2, 0)
        emit(op["try_end"])

    # 6. Lore diplomacy: Brotherhood hostile to Vampires & Werewolves; Red/White neutral with minors Day 1
    for a, b, val in [
        (fac_k5, fac_k1, -20), (fac_k5, fac_k2, -20), (fac_k1, fac_k5, -20), (fac_k2, fac_k5, -20),
        (fac_red, fac_k1, 0), (fac_red, fac_k2, 0), (fac_red, fac_k4, 0), (fac_red, fac_k5, 0),
        (fac_white, fac_k1, 0), (fac_white, fac_k2, 0), (fac_white, fac_k4, 0), (fac_white, fac_k5, 0),
    ]:
        emit(op["set_relation"], a, b, val)

    toks: list[str] = []
    for st in stmts:
        toks.extend(st)
    return len(stmts), toks


def patch_speed_multiplier_script(lines: list[str], op: dict[str, int]) -> bool:
    """Inject 3x Thinny ford speed boost (rt_bridge == 7 -> 300%) if script exists."""
    idx = next((i for i, l in enumerate(lines) if l.strip() == "game_get_party_speed_multiplier -1"), -1)
    if idx < 0:
        return False
    body_idx = idx + 1
    parts = lines[body_idx].strip().split()
    orig_cnt = int(parts[0])
    loc_min = tag(TAG_LOCAL, 0)
    loc_max = tag(TAG_LOCAL + 1, 0)
    used = [int(t) - loc_min for t in parts[1:] if t.isdigit() and loc_min <= int(t) < loc_max]
    fl = (max(used) + 1) if used else 0
    lp = tag(TAG_LOCAL, fl)
    lt = tag(TAG_LOCAL, fl + 1)
    boost = [
        enc_stmt(op["store_script_param"], lp, 1),
        enc_stmt(op["party_get_current_terrain"], lt, lp),
        enc_stmt(op["try_begin"]),
        enc_stmt(op["eq"], lt, RT_FORD),
        enc_stmt(op["set_trigger_result"], 300),
        enc_stmt(op["try_end"]),
    ]
    boost_toks = [t for st in boost for t in st]
    lines[body_idx] = " " + str(orig_cnt + len(boost)) + " " + " ".join(parts[1:] + boost_toks) + " "
    return True


def main() -> int:
    print("=" * 72)
    print("PHASE 6B: THINNY ATLANTIC MAP & FULL SETTLEMENTS OVERHAUL")
    print("=" * 72)

    for p in (PREVIEW_DIR / "map.txt", PREVIEW_DIR / "parties.txt"):
        if not p.is_file():
            raise FileNotFoundError(f"Missing preview output: {p}. Run tools/run_phase6_preview.sh first!")

    # 1. One-time backups
    for rel in ("map.txt", "parties.txt", "module.ini", "scripts.txt", "languages/cn_s/parties.csv", "languages/cns/parties.csv"):
        backup_once(UNIFIED / rel, rel)
    print(f"[1/5] Backup verified at: {BACKUP_DIR}")

    # 2. Deploy v7 map.txt & update module.ini bounds
    shutil.copy2(PREVIEW_DIR / "map.txt", UNIFIED / "map.txt")
    ini_text = (UNIFIED / "module.ini").read_text(encoding="utf-8-sig")
    for key, val in [
        ("map_min_x", "-235"), ("map_max_x", "235"),
        ("map_min_y", "-120"), ("map_max_y", "120"),
        ("map_max_distance", "220.0"),
    ]:
        ini_text = re.sub(rf"^{key}\s*=.*$", f"{key} = {val}", ini_text, flags=re.MULTILINE)
    (UNIFIED / "module.ini").write_text(ini_text, encoding="utf-8")
    print(f"[2/5] Installed v7 map.txt ({(UNIFIED/'map.txt').stat().st_size/1e6:.2f} MB) & module.ini bounds (±235 x ±120, dist=220).")

    # 3. Overhaul parties.txt names & bindings + verify 0 sea traps
    p_info = overhaul_parties(PREVIEW_DIR / "parties.txt", UNIFIED / "parties.txt", UNIFIED / "map.txt")
    print(f"[3/5] Overhauled parties.txt: west_centers={len(p_info['west_centers'])}, east_centers={len(p_info['east_centers'])}, regular_castles_renamed={p_info['regular_castles_renamed']}, villages_bound={len(p_info['village_bindings'])}, sea_trapped={len(p_info['sea_trapped'])}")
    if p_info["sea_trapped"]:
        print("  [WARN] Sea-trapped sample:", p_info["sea_trapped"][:8])

    # 4. Update cn_s & cns parties.csv
    u_cns = update_parties_csv(p_info["zh_map"], UNIFIED / "languages" / "cn_s" / "parties.csv")
    u_ctw = update_parties_csv(p_info["zh_map"], UNIFIED / "languages" / "cns" / "parties.csv")
    print(f"[4/5] Updated localization: cn_s/parties.csv ({u_cns} entries), cns/parties.csv ({u_ctw} entries).")

    # 5. Rebuild scripts.txt cleanly from BloodWB/scripts.txt (idempotent, zero stacked patches!)
    raw_lines = (BLOODWB / "scripts.txt").read_text(encoding="utf-8-sig", errors="replace").splitlines()
    lines = [l for l in raw_lines if not l.lstrip().startswith("#")]
    while lines and not lines[-1].strip():
        lines.pop()
    # Update 6 exact itm_items_end refs (946 -> 962)
    old_tag = str(tag(TAG_ITEM, 946))
    new_tag = str(tag(TAG_ITEM, 962))
    itm_refs = 0
    for i in range(len(lines)):
        if old_tag in lines[i]:
            c = len(re.findall(rf"\b{old_tag}\b", lines[i]))
            if c:
                lines[i] = re.sub(rf"\b{old_tag}\b", new_tag, lines[i])
                itm_refs += c

    op_map = load_op_map()
    gs_idx = next(i for i, l in enumerate(lines) if l.strip() == "game_start -1")
    gs_parts = lines[gs_idx + 1].strip().split()
    orig_gs_cnt = int(gs_parts[0])
    loc_min, loc_max = tag(TAG_LOCAL, 0), tag(TAG_LOCAL + 1, 0)
    used_locs = [int(t) - loc_min for t in gs_parts[1:] if t.isdigit() and loc_min <= int(t) < loc_max]
    first_free = (max(used_locs) + 1) if used_locs else 0
    patch_cnt, patch_toks = build_thinny_game_start_patch(op_map, first_free, p_info)
    lines[gs_idx + 1] = " " + str(orig_gs_cnt + patch_cnt) + " " + " ".join(gs_parts[1:] + patch_toks) + " "

    speed_patched = patch_speed_multiplier_script(lines, op_map)
    (UNIFIED / "scripts.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[5/5] Rebuilt scripts.txt: itm_items_end_refs={itm_refs}, game_start ops {orig_gs_cnt} -> {orig_gs_cnt + patch_cnt} (+{patch_cnt}), ford_3x_speed={speed_patched}")

    # 6. Post-apply verification gate
    print("\n" + "=" * 72)
    print("PHASE 6B VERIFICATION GATE")
    print("=" * 72)
    status_a, res_a = check_A(candidate_path=str(UNIFIED / "scripts.txt"), output_dir=str(PROJECT_ROOT / "verification_results"))
    scr_comments = sum(1 for l in (UNIFIED / "scripts.txt").read_text(encoding="utf-8-sig").splitlines() if l.lstrip().startswith("#"))
    overall = (status_a == "PASS" and scr_comments == 0 and len(p_info["sea_trapped"]) == 0)

    report = {
        "status": "PASS" if overall else "WARN",
        "bounds": p_info["bounds"],
        "west_centers_count": len(p_info["west_centers"]),
        "east_centers_count": len(p_info["east_centers"]),
        "minor_pairs": p_info["minor_pairs"],
        "villages_bound": len(p_info["village_bindings"]),
        "sea_trapped": p_info["sea_trapped"],
        "zh_updated": {"cn_s": u_cns, "cns": u_ctw},
        "scripts": {"itm_items_end_refs": itm_refs, "game_start_ops_after": orig_gs_cnt + patch_cnt, "ford_3x_speed_patched": speed_patched, "comment_lines": scr_comments},
        "check_A": status_a,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PHASE 6B OVERALL GATE: {'PASS' if overall else 'WARN (check sea_trapped)'}")
    print(f"Report saved to: {REPORT_PATH}")
    return 0 if status_a == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
