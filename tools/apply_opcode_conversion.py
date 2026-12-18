#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply single-pass non-chained opcode conversion to scripts.txt and verify round-trip."""

import argparse
from collections import Counter
import json
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

try:
    from tools.opcode_common import (
        MODIFIER_MASK,
        compute_sha256,
        extract_base_opcodes_from_parsed,
        load_changed_mappings as load_identification_table,
        parse_scripts_txt_structured as parse_scripts_txt,
        reconstruct_scripts_txt,
    )
except ImportError:
    from opcode_common import (
        MODIFIER_MASK,
        compute_sha256,
        extract_base_opcodes_from_parsed,
        load_changed_mappings as load_identification_table,
        parse_scripts_txt_structured as parse_scripts_txt,
        reconstruct_scripts_txt,
    )


def apply_conversion(parsed, mappings, modifier_mask=MODIFIER_MASK):
    """
    Apply opcode conversion to parsed scripts.

    Only converts tokens in opcode position (first token of each statement).
    Does NOT convert parameter tokens.
    Does NOT do chained conversion - looks up each original base opcode once.
    """
    changes = []

    for script in parsed["scripts"]:
        tokens = script["tokens"]
        if not tokens:
            continue

        token_idx = 1  # Skip declared_count at index 0
        stmt_idx = 0

        while token_idx < len(tokens) and stmt_idx < script["declared_count"]:
            raw_opcode = int(tokens[token_idx])
            base_opcode = raw_opcode & ~modifier_mask

            if token_idx + 1 < len(tokens):
                param_count = int(tokens[token_idx + 1])
            else:
                param_count = 0

            if base_opcode in mappings:
                new_base = mappings[base_opcode]
                new_raw = (raw_opcode & modifier_mask) | new_base

                changes.append({
                    "script_name": script["name"],
                    "statement_index": stmt_idx,
                    "token_index": token_idx,
                    "old_raw": raw_opcode,
                    "old_base": base_opcode,
                    "new_raw": new_raw,
                    "new_base": new_base,
                    "modifiers": raw_opcode & modifier_mask,
                })
                tokens[token_idx] = str(new_raw)

            token_idx += 2 + param_count
            stmt_idx += 1

        new_body = " ".join(tokens)
        if script["body_line"].endswith(" "):
            new_body += " "
        script["body_line"] = new_body
        script["tokens"] = tokens

    return parsed, changes


def build_arg_parser():
    parser = argparse.ArgumentParser(
        description="Apply single-pass opcode conversion to scripts.txt with round-trip verification."
    )
    parser.add_argument("input_scripts", help="Path to input scripts.txt")
    parser.add_argument("identification_table", help="Path to opcode_identification_table.json")
    parser.add_argument("output_scripts", help="Path to output converted scripts.txt")
    parser.add_argument("report_json", help="Path to output conversion report JSON")
    parser.add_argument(
        "--expected-sha256",
        default=None,
        help="Optional expected SHA-256 of input scripts.txt (aborts on mismatch if provided)",
    )
    return parser


def main(argv=None):
    args = build_arg_parser().parse_args(argv)

    input_path = args.input_scripts
    table_path = args.identification_table
    output_path = args.output_scripts
    report_path = args.report_json

    input_sha256 = compute_sha256(input_path)
    print(f"Input SHA-256: {input_sha256}")
    if args.expected_sha256:
        print(f"Expected:      {args.expected_sha256}")
        match = input_sha256 == args.expected_sha256
        print(f"Match: {match}")
        if not match:
            print("ERROR: Input file SHA-256 mismatch!")
            return 1

    mappings = load_identification_table(table_path)
    print(f"\nAll changed mappings from table: {mappings}")

    parsed = parse_scripts_txt(input_path)
    print(f"\nParsed {len(parsed['scripts'])} scripts")
    print(f"Declared script count: {parsed['script_count']}")

    total_ops = sum(s["declared_count"] for s in parsed["scripts"])
    print(f"Total declared operations: {total_ops}")

    used_base_opcodes = set(extract_base_opcodes_from_parsed(parsed))
    filtered_mappings = {k: v for k, v in mappings.items() if k in used_base_opcodes}
    print(f"\nFiltered mappings (only used opcodes): {filtered_mappings}")
    print(f"Used base opcodes in source: {len(used_base_opcodes)} unique")

    parsed, changes = apply_conversion(parsed, filtered_mappings, MODIFIER_MASK)
    affected_scripts = set(c["script_name"] for c in changes)

    print(f"\nChanges made: {len(changes)}")
    print(f"Affected scripts: {len(affected_scripts)}")

    old_base_counter = Counter(c["old_base"] for c in changes)
    new_base_counter = Counter(c["new_base"] for c in changes)
    print(f"Old base opcode counts: {dict(old_base_counter)}")
    print(f"New base opcode counts: {dict(new_base_counter)}")

    out_dir = os.path.dirname(os.path.abspath(output_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    reconstruct_scripts_txt(parsed, output_path)

    output_sha256 = compute_sha256(output_path)
    print(f"\nOutput SHA-256: {output_sha256}")

    # Round-trip test: reverse mapping must reproduce original SHA-256
    reverse_mappings = {v: k for k, v in filtered_mappings.items()}
    parsed_output = parse_scripts_txt(output_path)
    parsed_output, _ = apply_conversion(parsed_output, reverse_mappings, MODIFIER_MASK)

    roundtrip_path = output_path + ".roundtrip"
    reconstruct_scripts_txt(parsed_output, roundtrip_path)
    roundtrip_sha256 = compute_sha256(roundtrip_path)
    os.remove(roundtrip_path)

    print(f"Round-trip SHA-256: {roundtrip_sha256}")
    print(f"Round-trip matches original: {roundtrip_sha256 == input_sha256}")

    report = {
        "input": {
            "path": input_path,
            "sha256": input_sha256,
            "script_count": parsed["script_count"],
            "total_operations": total_ops,
        },
        "mappings_applied": filtered_mappings,
        "changes": changes,
        "summary": {
            "total_token_changes": len(changes),
            "affected_scripts_count": len(affected_scripts),
            "affected_scripts": sorted(affected_scripts),
            "old_base_counts": dict(old_base_counter),
            "new_base_counts": dict(new_base_counter),
        },
        "output": {
            "path": output_path,
            "sha256": output_sha256,
        },
        "roundtrip": {
            "sha256": roundtrip_sha256,
            "matches_original": roundtrip_sha256 == input_sha256,
        },
    }

    report_dir = os.path.dirname(os.path.abspath(report_path))
    if report_dir:
        os.makedirs(report_dir, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"\nReport saved to: {report_path}")
    return 0 if roundtrip_sha256 == input_sha256 else 1


if __name__ == "__main__":
    sys.exit(main())
