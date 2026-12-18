#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unified Route B Decompiler CLI: RustTheWheel 1.011 TXT -> Warband 1.174 module_*.py.

Decompiles all 24 RTW data & bytecode modules across 3 dependency tiers:
  Tier 1 (Leaf data):  variables, strings, skills, music, meshes, sounds,
                       factions, quests, particle_systems, scenes
  Tier 2 (Entities):   map_icons, items, troops, party_templates, parties,
                       scene_props
  Tier 3 (Logic):      tableau_materials, presentations, scripts,
                       mission_templates, game_menus, simple_triggers,
                       triggers, dialogs

By default writes into an isolated staging directory (tools/output/rtw_decompiled)
and syntax-checks every generated .py file with ast.parse(). Pass --apply-to-port
(or --output-dir rtw_port) to write directly into the rtw_port/ Warband 1.174
Module System workspace for full compilation via ./rtw_port/build_module.sh.
"""

import argparse
import ast
import json
import os
import shutil
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

try:
    from tools.decompile_common import RTWSymbolTable, StatementBlockDecompiler
    from tools.decompile_tier1 import TIER1_DECOMPILERS
    from tools.decompile_tier2 import TIER2_DECOMPILERS
    from tools.decompile_tier3 import TIER3_DECOMPILERS
except ImportError:
    from decompile_common import RTWSymbolTable, StatementBlockDecompiler
    from decompile_tier1 import TIER1_DECOMPILERS
    from decompile_tier2 import TIER2_DECOMPILERS
    from decompile_tier3 import TIER3_DECOMPILERS

TIER_MAP = {
    1: TIER1_DECOMPILERS,
    2: TIER2_DECOMPILERS,
    3: TIER3_DECOMPILERS,
}

ALL_MODULE_NAMES = (
    list(TIER1_DECOMPILERS.keys())
    + list(TIER2_DECOMPILERS.keys())
    + list(TIER3_DECOMPILERS.keys())
)


def _syntax_check_py(filepath):
    """Verify generated Python file parses cleanly via ast.parse."""
    with open(filepath, "r", encoding="utf-8") as f:
        source = f.read()
    ast.parse(source, filename=filepath)
    return True


def run_decompilation(
    mod_dir,
    output_dir,
    tiers=(1, 2, 3),
    modules=None,
    header_path=None,
    id_table_path=None,
    warband_ms_dir=None,
    apply_to_port=None,
):
    """Execute selected decompilers and return structured report dict."""
    if not os.path.isdir(mod_dir):
        raise FileNotFoundError(f"Source mod directory not found: {mod_dir}")

    os.makedirs(output_dir, exist_ok=True)

    print(f"Loading RTW symbol tables from: {mod_dir}")
    symbols = RTWSymbolTable(mod_dir, warband_ms_dir=warband_ms_dir)
    block_decompiler = StatementBlockDecompiler(
        symbols,
        header_path=header_path,
        id_table_path=id_table_path,
    )
    print(f"Using target header: {block_decompiler.header_path}")
    print(f"Active opcode migrations: {block_decompiler.changed_mappings}\n")

    # Determine ordered list of (tier_num, module_name, fn)
    selected = []
    requested_set = set(modules) if modules else None
    for tier_num in sorted(set(tiers)):
        for mod_name, fn in TIER_MAP[tier_num].items():
            if requested_set is None or mod_name in requested_set:
                selected.append((tier_num, mod_name, fn))

    if requested_set:
        unknown = requested_set - {m for _, m, _ in selected}
        if unknown:
            raise ValueError(
                f"Unknown module name(s): {sorted(unknown)}. "
                f"Valid modules: {', '.join(ALL_MODULE_NAMES)}"
            )

    results = []
    all_ok = True
    for tier_num, mod_name, fn in selected:
        if tier_num == 1:
            res = fn(mod_dir, output_dir, symbols=symbols)
        else:
            res = fn(mod_dir, output_dir, symbols=symbols, block_decompiler=block_decompiler)

        py_path = res["output"]
        syntax_ok = _syntax_check_py(py_path)
        count_match = res["declared"] == res["parsed"]
        mod_ok = syntax_ok and count_match
        if not mod_ok:
            all_ok = False
        res["tier"] = tier_num
        res["syntax_ok"] = syntax_ok
        res["count_match"] = count_match
        results.append(res)

        tag = "OK" if mod_ok else "WARN"
        print(
            f"[{tag:4s}] T{tier_num} {mod_name:18s} "
            f"declared={res['declared']:5d} parsed={res['parsed']:5d} "
            f"-> {os.path.basename(py_path)}"
        )

    copied_files = []
    if apply_to_port:
        if not all_ok:
            raise RuntimeError(
                "Refusing to apply to rtw_port because one or more modules had count/syntax mismatches."
            )
        os.makedirs(apply_to_port, exist_ok=True)
        for res in results:
            src_py = res["output"]
            dst_py = os.path.join(apply_to_port, os.path.basename(src_py))
            if os.path.abspath(src_py) != os.path.abspath(dst_py):
                shutil.copy2(src_py, dst_py)
                copied_files.append(dst_py)
        # Also copy variables.txt if generated
        var_txt = os.path.join(output_dir, "variables.txt")
        if os.path.exists(var_txt):
            dst_var = os.path.join(apply_to_port, "variables.txt")
            if os.path.abspath(var_txt) != os.path.abspath(dst_var):
                shutil.copy2(var_txt, dst_var)
                copied_files.append(dst_var)
        print(f"\nApplied {len(copied_files)} generated file(s) to: {apply_to_port}")

    report = {
        "mod_dir": os.path.abspath(mod_dir),
        "output_dir": os.path.abspath(output_dir),
        "applied_to_port": os.path.abspath(apply_to_port) if apply_to_port else None,
        "header_path": block_decompiler.header_path,
        "changed_mappings": {str(k): v for k, v in sorted(block_decompiler.changed_mappings.items())},
        "all_ok": all_ok,
        "modules_decompiled": len(results),
        "bytecode_stats": block_decompiler.stats,
        "modules": results,
    }
    report_path = os.path.join(output_dir, "decompile_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print("\n=== Bytecode Decompilation Summary ===")
    print(f"  Statement blocks decompiled:  {block_decompiler.stats['blocks_decompiled']}")
    print(f"  Statements decompiled:        {block_decompiler.stats['statements_decompiled']}")
    print(f"  Opcodes migrated (1.011->1.174): {block_decompiler.stats['opcodes_migrated']}")
    print(f"  Local-var fallback blocks:    {block_decompiler.stats['local_fallback_blocks']}")
    if block_decompiler.stats["missing_warband_anims"]:
        print(f"  RTW anims not in 1.174:       {block_decompiler.stats['missing_warband_anims']}")
    print(f"  Report saved to:              {report_path}")
    return report


def build_arg_parser():
    parser = argparse.ArgumentParser(
        description="Route B Decompiler: RustTheWheel 1.011 TXT -> Warband 1.174 Module System Python source."
    )
    parser.add_argument(
        "--mod-dir",
        default="investigation/rtw_original/RustTheWheel",
        help="Directory containing RTW 1.011 original .txt files",
    )
    parser.add_argument(
        "--output-dir",
        default="tools/output/rtw_decompiled",
        help="Staging directory for generated module_*.py files",
    )
    parser.add_argument(
        "--tiers",
        nargs="+",
        type=int,
        choices=(1, 2, 3),
        default=[1, 2, 3],
        help="Dependency tiers to decompile (default: 1 2 3)",
    )
    parser.add_argument(
        "--modules",
        nargs="+",
        default=None,
        help="Optional subset of module names to decompile (e.g. strings items troops)",
    )
    parser.add_argument(
        "--header",
        default=None,
        help="Path to Warband 1.174 header_operations.py (auto-detected if omitted)",
    )
    parser.add_argument(
        "--id-table",
        default="docs/opcode_identification_table.json",
        help="Path to opcode_identification_table.json",
    )
    parser.add_argument(
        "--warband-ms-dir",
        default="rtw_port",
        help="Warband 1.174 Module System directory (used to verify anim_* names)",
    )
    parser.add_argument(
        "--apply-to-port",
        nargs="?",
        const="rtw_port",
        default=None,
        help="Copy syntax-verified generated files into rtw_port/ (or specified directory)",
    )
    return parser


def main(argv=None):
    args = build_arg_parser().parse_args(argv)
    id_table = args.id_table if (args.id_table and os.path.exists(args.id_table)) else None
    wb_dir = args.warband_ms_dir if (args.warband_ms_dir and os.path.isdir(args.warband_ms_dir)) else None
    report = run_decompilation(
        mod_dir=args.mod_dir,
        output_dir=args.output_dir,
        tiers=args.tiers,
        modules=args.modules,
        header_path=args.header,
        id_table_path=id_table,
        warband_ms_dir=wb_dir,
        apply_to_port=args.apply_to_port,
    )
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
