#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Precise read-only scanner for Mount & Blade / Warband scripts.txt.

Parses a scripts.txt file statement-by-statement (not line-by-line), because
Warband writes the entire body of one script as a single line of space-separated
tokens. Each statement has the form:

    <opcode> <param_count> [param_1 ... param_N]

Core AST evaluation, modifier decoding, and statement-block parsing are
provided by tools/opcode_common.py.
"""

import csv
import hashlib
import json
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

try:
    from tools.opcode_common import (
        ExpressionEvaluator,
        MAX_EXPECTED_PARAM_COUNT as _MAX_EXPECTED_PARAM_COUNT,
        MODIFIER_MASK as _MODIFIER_MASK,
        NEG_FLAG as NEG,
        THIS_OR_NEXT_FLAG as THIS_OR_NEXT,
        compute_sha256,
        extract_base_opcode as _extract_base_opcode,
        load_known_opcodes as _load_known_opcodes,
        parse_statement_block,
        strip_inline_comment as _strip_inline_comment,
    )
except ImportError:
    from opcode_common import (
        ExpressionEvaluator,
        MAX_EXPECTED_PARAM_COUNT as _MAX_EXPECTED_PARAM_COUNT,
        MODIFIER_MASK as _MODIFIER_MASK,
        NEG_FLAG as NEG,
        THIS_OR_NEXT_FLAG as THIS_OR_NEXT,
        compute_sha256,
        extract_base_opcode as _extract_base_opcode,
        load_known_opcodes as _load_known_opcodes,
        parse_statement_block,
        strip_inline_comment as _strip_inline_comment,
    )


def _make_result(
    file_success=False,
    structure_success=True,
    opcode_identification_status="ok",
    semantic_compatibility_status="ok",
    declared_script_count=0,
    discovered_script_count=0,
    successful_script_count=0,
    failed_script_count=0,
    declared_statement_total=0,
    successful_statement_total=0,
    base_usage=None,
    raw_usage=None,
    modifier_usage=None,
    errors=None,
    warnings=None,
    scripts=None,
    sha256=None,
):
    """Build a structured result dictionary with stable defaults."""
    return {
        "file_success": file_success,
        "structure_success": structure_success,
        "opcode_identification_status": opcode_identification_status,
        "semantic_compatibility_status": semantic_compatibility_status,
        "declared_script_count": declared_script_count,
        "discovered_script_count": discovered_script_count,
        "successful_script_count": successful_script_count,
        "failed_script_count": failed_script_count,
        "declared_statement_total": declared_statement_total,
        "successful_statement_total": successful_statement_total,
        "base_usage": base_usage if base_usage is not None else {},
        "raw_usage": raw_usage if raw_usage is not None else {},
        "modifier_usage": (
            modifier_usage
            if modifier_usage is not None
            else {"neg": 0, "this_or_next": 0}
        ),
        "errors": errors if errors is not None else [],
        "warnings": warnings if warnings is not None else [],
        "scripts": scripts if scripts is not None else [],
        "sha256": sha256,
    }


def scan_rtw_scripts(
    scripts_filepath, known_opcodes=None, capture_statement_details=False
):
    """
    Scan a scripts.txt file and return opcode usage statistics.

    Args:
        scripts_filepath: path to scripts.txt.
        known_opcodes: optional set of opcode values considered valid.
            None = no filtering (backward compatible, all opcodes counted).
            set() = no opcodes known (all flagged as unknown but still counted).
            {101, 102} = only these opcodes are valid.
        capture_statement_details: whether to include per-statement detail lists.

    Returns:
        dict: structured result with file-level and script-level statistics.
        None: on fatal error (file not found, empty, unreadable).
    """
    file_structure_success = True
    file_opcode_identification_status = "ok"
    file_semantic_compatibility_status = "ok"
    declared_script_count = 0
    discovered_script_count = 0
    successful_script_count = 0
    failed_script_count = 0
    declared_statement_total = 0
    successful_statement_total = 0
    base_usage = {}
    raw_usage = {}
    modifier_usage = {"neg": 0, "this_or_next": 0}
    errors = []
    warnings = []
    script_results = []
    sha256_hex = None

    try:
        with open(scripts_filepath, "rb") as fb:
            raw_bytes = fb.read()
        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()

        with open(scripts_filepath, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except FileNotFoundError:
        print(f"Error: File not found at {scripts_filepath}")
        return None
    except Exception as e:
        print(f"Error reading file: {e}")
        return None

    if not lines:
        print("Error: scripts.txt is empty.")
        return None

    if lines[0].strip() != "scriptsfile version 1":
        warnings.append(f"Unexpected scriptsfile version: {lines[0].strip()!r}")

    try:
        declared_script_count = int(lines[1].strip())
    except (IndexError, ValueError) as e:
        print(f"Error: Could not read script count from line 2: {e}")
        return None

    line_idx = 2
    while line_idx < len(lines):
        line = lines[line_idx].strip()
        if not line:
            line_idx += 1
            continue

        first_token = line.split(maxsplit=1)[0]
        is_header = not first_token.lstrip("-").replace(".", "", 1).isdigit()

        if not is_header:
            warnings.append(
                f"Line {line_idx + 1}: expected script header, "
                f"found statement token {first_token!r}"
            )
            line_idx += 1
            continue

        discovered_script_count += 1
        script_name = first_token
        script_start_line = line_idx + 1
        line_idx += 1

        # Skip any blank lines between header and body
        body_line = None
        while line_idx < len(lines):
            candidate = lines[line_idx].strip()
            if candidate:
                body_line = candidate
                break
            line_idx += 1

        if body_line is None:
            script_results.append({
                "script_id": script_name,
                "declared_statement_count": 0,
                "parsed_statement_count": 0,
                "success": False,
                "structure_success": False,
                "opcode_identification_status": "ok",
                "semantic_compatibility_status": "ok",
                "positioning": {
                    "start_line": script_start_line,
                    "end_line": line_idx,
                },
                "errors": [
                    f"Script {script_name!r} at line {line_idx}: no body line found (EOF)"
                ],
                "warnings": [],
                "base_usage": {},
                "raw_usage": {},
                "modifier_usage": {"neg": 0, "this_or_next": 0},
                "statements": [],
            })
            failed_script_count += 1
            file_structure_success = False
            line_idx += 1
            continue

        tokens = _strip_inline_comment(body_line).split()
        block = parse_statement_block(
            tokens,
            start_idx=0,
            known_opcodes=known_opcodes,
            capture_statement_details=capture_statement_details,
            max_param_count=_MAX_EXPECTED_PARAM_COUNT,
            consume_all_remaining=True,
            context_label=f"Script {script_name!r}, line {line_idx + 1}",
        )

        script_structure_success = block["structure_success"]
        script_id_status = block["opcode_identification_status"]
        script_sem_status = block["semantic_compatibility_status"]
        script_success = (
            script_structure_success
            and script_id_status == "ok"
            and not block["errors"]
        )

        script_results.append({
            "script_id": script_name,
            "declared_statement_count": block["declared_count"],
            "parsed_statement_count": block["parsed_count"],
            "success": script_success,
            "structure_success": script_structure_success,
            "opcode_identification_status": script_id_status,
            "semantic_compatibility_status": script_sem_status,
            "positioning": {
                "start_line": script_start_line,
                "end_line": line_idx,
            },
            "errors": block["errors"],
            "warnings": [],
            "base_usage": block["base_usage"],
            "raw_usage": block["raw_usage"],
            "modifier_usage": block["modifier_usage"],
            "statements": block["statements"],
        })

        if script_structure_success:
            for op, cnt in block["base_usage"].items():
                base_usage[op] = base_usage.get(op, 0) + cnt
            for op, cnt in block["raw_usage"].items():
                raw_usage[op] = raw_usage.get(op, 0) + cnt
            modifier_usage["neg"] += block["modifier_usage"]["neg"]
            modifier_usage["this_or_next"] += block["modifier_usage"]["this_or_next"]
            successful_script_count += 1
            declared_statement_total += block["declared_count"]
            successful_statement_total += block["parsed_count"]
        else:
            failed_script_count += 1
            file_structure_success = False

        if script_id_status == "unknown_opcode":
            file_opcode_identification_status = "unknown_opcode"
        if script_sem_status != "ok":
            file_semantic_compatibility_status = script_sem_status

        line_idx += 1

    if discovered_script_count != declared_script_count:
        errors.append(
            f"Declared script count {declared_script_count} does not match "
            f"discovered script count {discovered_script_count}"
        )
        file_structure_success = False

    for script in script_results:
        if script["errors"]:
            errors.extend(script["errors"])
        if script["warnings"]:
            warnings.extend(script["warnings"])

    final_file_success = (
        file_structure_success
        and file_opcode_identification_status == "ok"
        and not bool(errors)
    )

    return _make_result(
        file_success=final_file_success,
        structure_success=file_structure_success,
        opcode_identification_status=file_opcode_identification_status,
        semantic_compatibility_status=file_semantic_compatibility_status,
        declared_script_count=declared_script_count,
        discovered_script_count=discovered_script_count,
        successful_script_count=successful_script_count,
        failed_script_count=failed_script_count,
        declared_statement_total=declared_statement_total,
        successful_statement_total=successful_statement_total,
        base_usage=base_usage,
        raw_usage=raw_usage,
        modifier_usage=modifier_usage,
        errors=errors,
        warnings=warnings,
        scripts=script_results,
        sha256=sha256_hex,
    )


def _calculate_sha256(filepath):
    """Calculate the SHA-256 hash of a file (None on error)."""
    try:
        return compute_sha256(filepath)
    except FileNotFoundError:
        return None
    except Exception as e:
        print(f"Error calculating SHA256 for {filepath}: {e}")
        return None


def _generate_json_report(data, output_path):
    """Generate a JSON report."""
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        print(f"JSON report generated at {output_path}")
    except Exception as e:
        print(f"Error generating JSON report: {e}")


def _generate_csv_report(data, output_path):
    """Generate a CSV report for script-level data."""
    if not data or "scripts" not in data or not data["scripts"]:
        print("No script data to generate CSV report.")
        return

    try:
        with open(output_path, "w", newline="", encoding="utf-8") as csvfile:
            fieldnames = [
                "script_id",
                "declared_statement_count",
                "parsed_statement_count",
                "success",
                "structure_success",
                "opcode_identification_status",
                "semantic_compatibility_status",
                "start_line",
                "end_line",
                "errors",
                "warnings",
                "base_usage",
                "raw_usage",
                "modifier_usage",
            ]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            for script in data["scripts"]:
                writer.writerow({
                    "script_id": script["script_id"],
                    "declared_statement_count": script["declared_statement_count"],
                    "parsed_statement_count": script["parsed_statement_count"],
                    "success": script["success"],
                    "structure_success": script["structure_success"],
                    "opcode_identification_status": script["opcode_identification_status"],
                    "semantic_compatibility_status": script["semantic_compatibility_status"],
                    "start_line": script["positioning"]["start_line"],
                    "end_line": script["positioning"]["end_line"],
                    "errors": "; ".join(script["errors"]),
                    "warnings": "; ".join(script["warnings"]),
                    "base_usage": json.dumps(script["base_usage"]),
                    "raw_usage": json.dumps(script["raw_usage"]),
                    "modifier_usage": json.dumps(script["modifier_usage"]),
                })
        print(f"CSV report generated at {output_path}")
    except Exception as e:
        print(f"Error generating CSV report: {e}")


if __name__ == "__main__":
    print("This script is intended to be imported and used, not run directly.")
    print("To run tests, execute tools/test_scanner.py")
