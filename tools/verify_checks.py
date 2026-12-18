#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verification checks A and B for scripts.txt opcode conversion."""

import argparse
import json
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

try:
    from tools.opcode_common import (
        DEFAULT_RTW_SCRIPTS_SHA256,
        compute_sha256,
        extract_base_opcodes_from_parsed,
        load_known_opcodes,
        parse_scripts_txt_structured,
        reconstruct_scripts_txt,
        resolve_header_operations_path,
    )
    from tools.scan_rtw_opcodes import scan_rtw_scripts
except ImportError:
    from opcode_common import (
        DEFAULT_RTW_SCRIPTS_SHA256,
        compute_sha256,
        extract_base_opcodes_from_parsed,
        load_known_opcodes,
        parse_scripts_txt_structured,
        reconstruct_scripts_txt,
        resolve_header_operations_path,
    )
    from scan_rtw_opcodes import scan_rtw_scripts


def check_A(
    candidate_path="output_scripts.txt",
    header_path=None,
    output_dir="verification_results",
):
    """Check A: Target opcode full set identification & structural integrity."""
    print("=== Check A: Target opcode full set identification ===")

    resolved_header = resolve_header_operations_path(header_path)
    target_header_sha256 = compute_sha256(resolved_header)
    print(f"Target header path:   {resolved_header}")
    print(f"Target header SHA-256: {target_header_sha256}")

    known_opcodes = load_known_opcodes(resolved_header)
    valid_base_opcodes = {opcode for _, (opcode, _) in known_opcodes.items()}
    print(f"Valid base opcode count in target: {len(valid_base_opcodes)}")

    parsed = parse_scripts_txt_structured(candidate_path)
    actual_scripts = len(parsed["scripts"])
    total_ops = sum(s["declared_count"] for s in parsed["scripts"])
    print(f"Candidate path:            {candidate_path}")
    print(f"Candidate parsed scripts:  {actual_scripts}")
    print(f"Candidate total operations: {total_ops}")

    used_base_opcodes = extract_base_opcodes_from_parsed(parsed)
    used_set = set(used_base_opcodes)

    unknown_opcodes = used_set - valid_base_opcodes
    unknown_counts = {
        op: used_base_opcodes.count(op) for op in sorted(unknown_opcodes)
    }
    print(f"Unknown opcodes (used but not in target): {unknown_counts}")

    # Pass valid_base_opcodes (set of ints) so scanner validates opcode IDs properly
    scan_result = scan_rtw_scripts(
        candidate_path,
        known_opcodes=valid_base_opcodes,
        capture_statement_details=False,
    )
    structure_errors = sum(
        1
        for script in scan_result.get("scripts", [])
        if not script.get("structure_success", True)
    )
    print(f"Structural errors: {structure_errors}")
    print(
        f"Scanner opcode identification status: "
        f"{scan_result.get('opcode_identification_status')}"
    )

    os.makedirs(output_dir, exist_ok=True)
    result = {
        "candidate_path": candidate_path,
        "target_header_path": resolved_header,
        "target_header_sha256": target_header_sha256,
        "valid_base_opcode_count": len(valid_base_opcodes),
        "candidate_scripts": actual_scripts,
        "candidate_operations": total_ops,
        "unknown_opcodes": unknown_counts,
        "structure_errors": structure_errors,
        "scanner_file_success": scan_result.get("file_success", False),
    }
    check_a_path = os.path.join(output_dir, "check_A.json")
    with open(check_a_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    status = (
        "FAIL"
        if (unknown_counts or structure_errors > 0 or not scan_result.get("file_success"))
        else "PASS"
    )
    print(f"Check A: {status}")
    return status, result


def check_B(
    candidate_path="output_scripts.txt",
    report_path="conversion_report.json",
    expected_sha256=None,
    output_dir="verification_results",
):
    """Check B: Per-change-list point restoration & SHA-256 equivalence."""
    print("\n=== Check B: Per-change-list point restoration ===")

    with open(report_path, "r", encoding="utf-8") as f:
        report = json.load(f)

    changes = report["changes"]
    print(f"Report path: {report_path}")
    print(f"Total changes in report: {len(changes)}")

    if expected_sha256 is None:
        expected_sha256 = report.get("input", {}).get(
            "sha256", DEFAULT_RTW_SCRIPTS_SHA256
        )

    parsed = parse_scripts_txt_structured(candidate_path)
    script_map = {s["name"]: i for i, s in enumerate(parsed["scripts"])}

    restored_count = 0
    for change in changes:
        script_name = change["script_name"]
        token_index = change["token_index"]
        old_raw = change["old_raw"]
        new_raw = change["new_raw"]

        if script_name not in script_map:
            print(f"ERROR: Script {script_name} not found in candidate")
            return "FAIL", {}

        script = parsed["scripts"][script_map[script_name]]
        tokens = script["tokens"]

        if token_index >= len(tokens):
            print(f"ERROR: token_index {token_index} out of bounds for {script_name}")
            return "FAIL", {}

        actual_raw = int(tokens[token_index])
        if actual_raw != new_raw:
            print(
                f"ERROR: Expected new_raw {new_raw} at token_index {token_index} "
                f"in {script_name}, found {actual_raw}"
            )
            return "FAIL", {}

        tokens[token_index] = str(old_raw)
        restored_count += 1

        new_body = " ".join(tokens)
        if script["body_line"].endswith(" "):
            new_body += " "
        script["body_line"] = new_body
        script["tokens"] = tokens

    print(f"Restored {restored_count} positions")

    os.makedirs(output_dir, exist_ok=True)
    restored_path = os.path.join(output_dir, "restored_scripts.txt")
    reconstruct_scripts_txt(parsed, restored_path)

    restored_sha256 = compute_sha256(restored_path)
    print(f"Restored file SHA-256: {restored_sha256}")
    print(f"Expected SHA-256:      {expected_sha256}")
    print(f"Match: {restored_sha256 == expected_sha256}")

    result = {
        "candidate_path": candidate_path,
        "report_path": report_path,
        "restored_path": restored_path,
        "restored_positions": restored_count,
        "restored_sha256": restored_sha256,
        "expected_sha256": expected_sha256,
        "matches": restored_sha256 == expected_sha256,
    }
    check_b_path = os.path.join(output_dir, "check_B.json")
    with open(check_b_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    status = "PASS" if restored_sha256 == expected_sha256 else "FAIL"
    print(f"Check B: {status}")
    return status, result


def build_arg_parser():
    parser = argparse.ArgumentParser(
        description="Run verification Check A (target opcode coverage) and Check B (point-by-point restoration)."
    )
    parser.add_argument(
        "--candidate",
        default="output_scripts.txt",
        help="Path to converted candidate scripts.txt (default: output_scripts.txt)",
    )
    parser.add_argument(
        "--report",
        default="conversion_report.json",
        help="Path to conversion report JSON for Check B (default: conversion_report.json)",
    )
    parser.add_argument(
        "--header",
        default=None,
        help="Path to target Warband 1.174 header_operations.py (auto-detected if omitted)",
    )
    parser.add_argument(
        "--expected-sha256",
        default=None,
        help="Expected SHA-256 of original scripts.txt (defaults to report['input']['sha256'])",
    )
    parser.add_argument(
        "--output-dir",
        default="verification_results",
        help="Directory to write check_A.json, check_B.json, and restored_scripts.txt",
    )
    parser.add_argument(
        "--check",
        choices=("all", "A", "B"),
        default="all",
        help="Which check(s) to run (default: all)",
    )
    return parser


def main(argv=None):
    args = build_arg_parser().parse_args(argv)
    print("Running verification checks...\n")

    statuses = []
    result_A = {}
    result_B = {}
    status_A = "SKIPPED"
    status_B = "SKIPPED"

    if args.check in ("all", "A"):
        status_A, result_A = check_A(
            candidate_path=args.candidate,
            header_path=args.header,
            output_dir=args.output_dir,
        )
        statuses.append(status_A)

    if args.check in ("all", "B"):
        status_B, result_B = check_B(
            candidate_path=args.candidate,
            report_path=args.report,
            expected_sha256=args.expected_sha256,
            output_dir=args.output_dir,
        )
        statuses.append(status_B)

    print("\n=== SUMMARY ===")
    if status_A != "SKIPPED":
        print(f"A: {status_A}")
        print(f"  Target header: {result_A.get('target_header_path', 'N/A')}")
        print(f"  Target header SHA-256: {result_A.get('target_header_sha256', 'N/A')}")
        print(
            f"  Actual scripts/ops: "
            f"{result_A.get('candidate_scripts', 'N/A')}/{result_A.get('candidate_operations', 'N/A')}"
        )
        print(f"  Unknown opcodes: {result_A.get('unknown_opcodes', 'N/A')}")
        print(f"  Result file: {os.path.join(args.output_dir, 'check_A.json')}")

    if status_B != "SKIPPED":
        print(f"\nB: {status_B}")
        print(f"  Actual restored positions: {result_B.get('restored_positions', 'N/A')}")
        print(f"  Restored file SHA-256: {result_B.get('restored_sha256', 'N/A')}")
        print(f"  Result file: {os.path.join(args.output_dir, 'check_B.json')}")

    return 0 if all(s == "PASS" for s in statuses) else 1


if __name__ == "__main__":
    sys.exit(main())
