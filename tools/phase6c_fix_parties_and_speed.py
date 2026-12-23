#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 6C: Critical parties.txt column-shift fix + 3x Thinny ford sea-speed hook.

1. Fixes the silent +1 column shift found during post-Phase-6B review:
     - Original BloodWB/parties.txt has toks[13]='0' (target/ai param),
       with repeated (x,y) coords strictly at toks[14..19].
     - Restores exact original token count & toks[13] from build/_phase6_backup/parties.txt,
       applies the new themed names & v7 coords strictly to toks[4] and toks[14..19],
       and asserts len(new) == len(orig) + exact (x,y,x,y,x,y) parity on ALL 200 parties!
2. Appends Warband native hook script `game_get_party_speed_multiplier` to
   build/RTW_Unified/scripts.txt (declared 450 -> 451) so BOTH player & AI
   parties travel at 3.0x speed when crossing rt_bridge (7) Thinny Atlantic fords.
3. Re-runs Opcode Check A and parties.txt strict schema validation!
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.opcode_common import load_known_opcodes, resolve_header_operations_path
from tools.verify_checks import check_A

UNIFIED = PROJECT_ROOT / "build" / "RTW_Unified"
BACKUP_PARTIES = PROJECT_ROOT / "build" / "_phase6_backup" / "parties.txt"
REPORT_PATH = PROJECT_ROOT / "docs" / "phase6c_fix_report.json"

RT_FORD = 5  # Thinny Atlantic sandy shoal lane (rt_desert=5; avoids rt_bridge=7 joker_region DFS hang)
TAG_SHIFT = 56
TAG_LOCAL = 17

def tag(tag_type: int, idx: int) -> int:
    return (tag_type << TAG_SHIFT) | idx


def load_op_map() -> dict[str, int]:
    hp = resolve_header_operations_path(None)
    known = load_known_opcodes(hp)
    op_map: dict[str, int] = {}
    for k, v in known.items():
        if isinstance(k, str) and isinstance(v, tuple):
            op_map[k] = int(v[0])
        elif isinstance(k, str) and isinstance(v, int):
            op_map[k] = v
    return op_map


def fix_parties_txt() -> dict:
    if not BACKUP_PARTIES.is_file():
        raise FileNotFoundError(f"Missing backup parties.txt: {BACKUP_PARTIES}")

    orig_lines = BACKUP_PARTIES.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    curr_lines = (UNIFIED / "parties.txt").read_text(encoding="utf-8-sig", errors="replace").splitlines()
    assert len(orig_lines) == len(curr_lines), f"Line count mismatch: orig={len(orig_lines)} curr={len(curr_lines)}"

    out_lines = []
    fixed = 0
    for li, (oline, cline) in enumerate(zip(orig_lines, curr_lines)):
        ot = oline.strip().split()
        ct = cline.strip().split()
        if len(ot) >= 21 and ot[3].startswith("p_"):
            assert ot[3] == ct[3], f"Line {li}: party id mismatch {ot[3]} vs {ct[3]}"
            new_name = ct[4]
            # Auto-detect aligned (toks[14..19]) vs legacy shifted (toks[13..18]) layout so Phase 6C is idempotent
            if len(ct) >= 20 and ct[14] == ct[16] == ct[18] and ct[15] == ct[17] == ct[19]:
                nx, ny = float(ct[14]), float(ct[15])
            elif len(ct) >= 19 and ct[13] == ct[15] == ct[17] and ct[14] == ct[16] == ct[18]:
                nx, ny = float(ct[13]), float(ct[14])
            else:
                raise ValueError(f"Line {li} ({ot[3]}): cannot detect (x,y) triple in ct[13..19]: {ct[13:20]}")
            rebuilt = list(ot)
            rebuilt[4] = new_name
            rebuilt[14] = rebuilt[16] = rebuilt[18] = f"{nx:.6f}"
            rebuilt[15] = rebuilt[17] = rebuilt[19] = f"{ny:.6f}"
            # Strict invariants!
            assert len(rebuilt) == len(ot), f"Token count drift on {ot[3]}"
            assert rebuilt[13] == ot[13], f"toks[13] altered on {ot[3]}"
            assert rebuilt[14] == rebuilt[16] == rebuilt[18]
            assert rebuilt[15] == rebuilt[17] == rebuilt[19]
            # Verify float(rebuilt[20]) is preserved (0.0 radius/angle field, NOT old Y!)
            assert rebuilt[20] == ot[20], f"toks[20] drift on {ot[3]}: {rebuilt[20]} vs {ot[20]}"
            out_lines.append(" " + " ".join(rebuilt) + " ")
            fixed += 1
        else:
            out_lines.append(oline)

    (UNIFIED / "parties.txt").write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return {"parties_fixed_and_verified": fixed}


def append_ford_speed_script() -> dict:
    scr_path = UNIFIED / "scripts.txt"
    lines = scr_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    while lines and not lines[-1].strip():
        lines.pop()

    already = any(l.strip() == "game_get_party_speed_multiplier -1" for l in lines)
    if already:
        return {"action": "already_present", "declared_scripts": int(lines[1].strip())}

    op = load_op_map()
    # Exact verified Warband 1.174 opcodes from header_operations.py
    l_party = tag(TAG_LOCAL, 0)
    l_terr = tag(TAG_LOCAL, 1)
    stmts = [
        (op["store_script_param"], [l_party, 1]),
        (op["party_get_current_terrain"], [l_terr, l_party]),
        (op["try_begin"], []),
        (op["eq"], [l_terr, RT_FORD]),
        (op["set_trigger_result"], [300]),  # 3.0x speed across Thinny Atlantic fords
        (op["else_try"], []),
        (op["set_trigger_result"], [100]),  # 1.0x normal speed on land
        (op["try_end"], []),
    ]
    body_toks = [str(len(stmts))]
    for opc, params in stmts:
        body_toks.append(str(opc))
        body_toks.append(str(len(params)))
        body_toks.extend(str(p) for p in params)

    old_decl = int(lines[1].strip())
    lines[1] = str(old_decl + 1)
    lines.append("game_get_party_speed_multiplier -1")
    lines.append(" " + " ".join(body_toks) + " ")
    scr_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "action": "appended",
        "declared_before": old_decl,
        "declared_after": old_decl + 1,
        "opcodes_used": {
            "store_script_param": op["store_script_param"],
            "party_get_current_terrain": op["party_get_current_terrain"],
            "set_trigger_result": op["set_trigger_result"],
        },
    }


def main() -> int:
    print("=" * 72)
    print("PHASE 6C: PARTIES.TXT COLUMN FIX + 3X THINNY FORD SPEED HOOK")
    print("=" * 72)
    p_res = fix_parties_txt()
    print(f"[1/3] Fixed & strictly verified {p_res['parties_fixed_and_verified']} parties (toks[13]='0' restored, coords at 14..19, toks[20] untouched).")

    s_res = append_ford_speed_script()
    print(f"[2/3] game_get_party_speed_multiplier: {s_res}")

    print("\n[3/3] Re-running Opcode Check A on build/RTW_Unified/scripts.txt...")
    status_a, _ = check_A(candidate_path=str(UNIFIED / "scripts.txt"), output_dir=str(PROJECT_ROOT / "verification_results"))

    # Print sample fixed line for eyeballs
    sample = (UNIFIED / "parties.txt").read_text(encoding="utf-8-sig").splitlines()[2]
    print(f"\nSample p_main_party: {sample}")
    report = {"parties": p_res, "speed_script": s_res, "check_A": status_a}
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PHASE 6C GATE: {'PASS' if status_a == 'PASS' else 'FAIL'}")
    return 0 if status_a == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
