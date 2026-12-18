#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate JSON and CSV reports from scan_rtw_opcodes.py.

Accepts CLI arguments --input (scripts.txt path), --output-dir (output directory),
and optional --header (header_operations.py path for known-opcode checking).
All output is isolated in the specified output directory.
"""

import argparse
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

try:
    from tools.opcode_common import (
        compute_sha256,
        load_valid_base_opcodes,
    )
    from tools.scan_rtw_opcodes import (
        _generate_csv_report,
        _generate_json_report,
        scan_rtw_scripts,
    )
except ImportError:
    from opcode_common import (
        compute_sha256,
        load_valid_base_opcodes,
    )
    from scan_rtw_opcodes import (
        _generate_csv_report,
        _generate_json_report,
        scan_rtw_scripts,
    )


def _calculate_sha256(filepath):
    """Calculate SHA-256 hash of a file (None on error)."""
    try:
        return compute_sha256(filepath)
    except FileNotFoundError:
        return None
    except Exception as e:
        print(f"Error calculating SHA256 for {filepath}: {e}")
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Generate JSON and CSV reports from scan_rtw_opcodes.py"
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Path to the scripts.txt file to scan",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory to save output reports",
    )
    parser.add_argument(
        "--header",
        default=None,
        help="Optional header_operations.py path to validate known opcodes",
    )
    args = parser.parse_args(argv)

    scripts_filepath = args.input
    output_dir = args.output_dir
    os.makedirs(output_dir, exist_ok=True)

    if not os.path.exists(scripts_filepath):
        print(f"Error: {scripts_filepath} not found")
        return 1

    file_sha256 = _calculate_sha256(scripts_filepath)
    if file_sha256 is None:
        print(f"Error: Could not calculate SHA256 for {scripts_filepath}")
        return 1

    known_opcodes = None
    table_source = "not_checked"
    table_hash = "not_checked"
    table_count = "not_checked"

    if args.header:
        if not os.path.exists(args.header):
            print(f"Error: header_operations.py not found at {args.header}")
            return 1
        known_opcodes = load_valid_base_opcodes(args.header)
        table_source = os.path.abspath(args.header)
        table_hash = _calculate_sha256(args.header)
        table_count = len(known_opcodes)

    print(f"Scanning {scripts_filepath}...")
    print(f"  SHA256: {file_sha256}")

    result = scan_rtw_scripts(
        scripts_filepath,
        known_opcodes=known_opcodes,
        capture_statement_details=True,
    )
    if result is None:
        return 1

    report_metadata = {
        "source_path": os.path.abspath(scripts_filepath),
        "source_sha256": file_sha256,
        "scan_tool_version": "scan_rtw_opcodes.py",
        "scan_command": (
            f"generate_reports.py --input {scripts_filepath} --output-dir {output_dir}"
            + (f" --header {args.header}" if args.header else "")
        ),
        "known_opcode_table_source": table_source,
        "known_opcode_table_hash": table_hash,
        "known_opcode_table_count": table_count,
    }

    result_with_meta = dict(result)
    result_with_meta.update(report_metadata)

    json_output_path = os.path.join(output_dir, "scan_results.json")
    _generate_json_report(result_with_meta, json_output_path)

    csv_output_path = os.path.join(output_dir, "scan_results.csv")
    _generate_csv_report(result_with_meta, csv_output_path)

    print("\nScan completed!")
    print(f"  File success: {result['file_success']}")
    print(f"  Structure success: {result['structure_success']}")
    print(f"  Opcode identification status: {result['opcode_identification_status']}")
    print(f"  Semantic compatibility status: {result['semantic_compatibility_status']}")
    print(f"  Declared scripts: {result['declared_script_count']}")
    print(f"  Discovered scripts: {result['discovered_script_count']}")
    print(f"  Successful scripts: {result['successful_script_count']}")
    print(f"  Failed scripts: {result['failed_script_count']}")
    print(f"  Declared statements: {result['declared_statement_total']}")
    print(f"  Successful statements: {result['successful_statement_total']}")
    print(f"  SHA256: {result['sha256']}")

    if not result["file_success"]:
        print("Error: File scan failed")
        return 1
    if not result["structure_success"]:
        print("Warning: Structural issues detected in scan")
        return 2
    if result["opcode_identification_status"] != "ok":
        print(f"Warning: Opcode identification status is {result['opcode_identification_status']}")
        return 3
    if result["semantic_compatibility_status"] != "ok":
        print(f"Warning: Semantic compatibility status is {result['semantic_compatibility_status']}")
        return 4

    return 0


if __name__ == "__main__":
    sys.exit(main())
