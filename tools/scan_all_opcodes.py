#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Universal multi-TXT opcode scanner, lossless converter, and verifier for
Mount & Blade 1.011 -> Warband 1.174 migrations.

Covers ALL 11 TXT files that can embed Module System statement blocks:
  1. scripts.txt            (scriptsfile version 1)
  2. triggers.txt           (triggersfile version 1)
  3. simple_triggers.txt    (simple_triggers_file version 1)
  4. mission_templates.txt  (missionsfile version 1)
  5. menus.txt              (menusfile version 1)
  6. conversation.txt       (dialogsfile version 1 [1.011] & version 2 [1.174])
  7. presentations.txt      (presentationsfile version 1)
  8. tableau_materials.txt  (no version line)
  9. scene_props.txt        (scene_propsfile version 1)
 10. item_kinds1.txt        (itemsfile version 2 [1.011] & version 3 [1.174])
 11. map_icons.txt          (map_icons_file version 1)

Key guarantees:
  * Statement-level parsing via tools/opcode_common.py (never touches parameter tokens).
  * Single-pass non-chained opcode conversion preserving NEG/THIS_OR_NEXT modifier bits.
  * Lossless span-based token replacement preserving original whitespace & line endings
    byte-for-byte, guaranteeing exact SHA-256 round-trip restoration on every file.
"""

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
        load_changed_mappings,
        load_identification_table,
        load_valid_base_opcodes,
        parse_statement_block,
        read_lines_preserving_endings,
        replace_token_spans,
        resolve_header_operations_path,
    )
except ImportError:
    from opcode_common import (
        MODIFIER_MASK,
        compute_sha256,
        load_changed_mappings,
        load_identification_table,
        load_valid_base_opcodes,
        parse_statement_block,
        read_lines_preserving_endings,
        replace_token_spans,
        resolve_header_operations_path,
    )

# Canonical list of all 11 bytecode-bearing TXT files in M&B 1.011 / Warband 1.174
BYTECODE_TXT_FILES = (
    "scripts.txt",
    "triggers.txt",
    "simple_triggers.txt",
    "mission_templates.txt",
    "menus.txt",
    "conversation.txt",
    "presentations.txt",
    "tableau_materials.txt",
    "scene_props.txt",
    "item_kinds1.txt",
    "map_icons.txt",
)

FILENAME_TO_TYPE = {
    "scripts.txt": "scripts",
    "triggers.txt": "triggers",
    "simple_triggers.txt": "simple_triggers",
    "mission_templates.txt": "mission_templates",
    "menus.txt": "menus",
    "conversation.txt": "conversation",
    "presentations.txt": "presentations",
    "tableau_materials.txt": "tableau_materials",
    "scene_props.txt": "scene_props",
    "item_kinds1.txt": "item_kinds1",
    "map_icons.txt": "map_icons",
}


def detect_file_type(filepath):
    """Infer file type from basename."""
    basename = os.path.basename(filepath).lower()
    if basename in FILENAME_TO_TYPE:
        return FILENAME_TO_TYPE[basename]
    raise ValueError(
        f"Cannot auto-detect bytecode TXT type for {basename!r}. "
        f"Expected one of: {', '.join(BYTECODE_TXT_FILES)}"
    )


def _next_nonempty(lines, idx):
    """Advance to the next non-empty line, returning (line_idx, stripped_text)."""
    n = len(lines)
    while idx < n:
        text = lines[idx].strip()
        if text:
            return idx, text
        idx += 1
    return n, None


def _tokenize_line(raw_line):
    """Split a compiled Warband TXT line into whitespace tokens (preserving literal '#')."""
    return raw_line.split()


class _FileScanAccumulator:
    """Collects per-file scan metrics, errors, and exact opcode token coordinates."""

    def __init__(self, filepath, file_type, lines, line_ending, known_opcodes=None):
        self.filepath = filepath
        self.file_type = file_type
        self.lines = lines
        self.line_ending = line_ending
        self.known_opcodes = known_opcodes

        self.format_version = None
        self.declared_entries = 0
        self.discovered_entries = 0
        self.total_blocks = 0
        self.declared_statements = 0
        self.parsed_statements = 0
        self.structure_success = True
        self.opcode_identification_status = "ok"
        self.errors = []
        self.warnings = []
        self.base_usage = {}
        self.raw_usage = {}
        self.modifier_usage = {"neg": 0, "this_or_next": 0}
        self.unknown_opcodes = {}
        # Exact coordinates for lossless conversion:
        # dicts with line_idx, line_number, token_index, entry_id, block_name,
        # statement_index, raw_opcode, base_opcode
        self.opcode_locations = []

    def parse_block(
        self,
        line_idx,
        tokens,
        start_idx,
        entry_id,
        block_name,
        consume_all_remaining=False,
    ):
        """Parse one statement block at tokens[start_idx] and merge results."""
        self.total_blocks += 1
        block = parse_statement_block(
            tokens,
            start_idx=start_idx,
            known_opcodes=self.known_opcodes,
            capture_statement_details=False,
            consume_all_remaining=consume_all_remaining,
            context_label=f"{self.file_type}:{entry_id}[{block_name}] line {line_idx + 1}",
        )
        self.declared_statements += block["declared_count"]
        self.parsed_statements += block["parsed_count"]

        if block["errors"]:
            self.errors.extend(block["errors"])
        if not block["structure_success"]:
            self.structure_success = False
            return block

        if block["opcode_identification_status"] == "unknown_opcode":
            self.opcode_identification_status = "unknown_opcode"

        for op, cnt in block["base_usage"].items():
            self.base_usage[op] = self.base_usage.get(op, 0) + cnt
            if self.known_opcodes is not None and op not in self.known_opcodes:
                self.unknown_opcodes[op] = self.unknown_opcodes.get(op, 0) + cnt
        for op, cnt in block["raw_usage"].items():
            self.raw_usage[op] = self.raw_usage.get(op, 0) + cnt
        self.modifier_usage["neg"] += block["modifier_usage"]["neg"]
        self.modifier_usage["this_or_next"] += block["modifier_usage"]["this_or_next"]

        for stmt_idx, tok_idx, raw_op, base_op in block["opcode_positions"]:
            self.opcode_locations.append({
                "line_idx": line_idx,
                "line_number": line_idx + 1,
                "token_index": tok_idx,
                "entry_id": entry_id,
                "block_name": block_name,
                "statement_index": stmt_idx,
                "raw_opcode": raw_op,
                "base_opcode": base_op,
            })
        return block

    def finalize(self, sha256_hex, id_table_mappings=None):
        """Build final structured scan report dictionary."""
        if self.discovered_entries != self.declared_entries:
            self.errors.append(
                f"{self.file_type}: declared entry count {self.declared_entries} "
                f"!= discovered entry count {self.discovered_entries}"
            )
            self.structure_success = False

        changed_hits = []
        removed_hits = []
        if id_table_mappings:
            for loc in self.opcode_locations:
                entry = id_table_mappings.get(str(loc["base_opcode"]))
                if not entry:
                    continue
                status = entry.get("status")
                if status == "changed":
                    changed_hits.append({
                        **loc,
                        "old_name": (entry.get("old_names") or [f"opcode_{loc['base_opcode']}"])[0],
                        "new_value": entry.get("new_value"),
                        "new_name": (entry.get("new_names") or [f"opcode_{entry.get('new_value')}"])[0],
                    })
                elif status == "removed":
                    removed_hits.append({
                        **loc,
                        "old_name": (entry.get("old_names") or [f"opcode_{loc['base_opcode']}"])[0],
                    })

        file_success = (
            self.structure_success
            and self.opcode_identification_status == "ok"
            and not self.errors
        )

        return {
            "file_path": self.filepath,
            "file_name": os.path.basename(self.filepath),
            "file_type": self.file_type,
            "format_version": self.format_version,
            "sha256": sha256_hex,
            "file_success": file_success,
            "structure_success": self.structure_success,
            "opcode_identification_status": self.opcode_identification_status,
            "declared_entries": self.declared_entries,
            "discovered_entries": self.discovered_entries,
            "total_blocks": self.total_blocks,
            "declared_statements": self.declared_statements,
            "parsed_statements": self.parsed_statements,
            "unique_base_opcodes": len(self.base_usage),
            "base_usage": {str(k): v for k, v in sorted(self.base_usage.items())},
            "raw_usage": {str(k): v for k, v in sorted(self.raw_usage.items())},
            "modifier_usage": self.modifier_usage,
            "unknown_opcodes": {str(k): v for k, v in sorted(self.unknown_opcodes.items())},
            "changed_opcode_hit_count": len(changed_hits),
            "changed_opcode_summary": dict(
                Counter(str(h["base_opcode"]) for h in changed_hits)
            ),
            "changed_opcode_hits": changed_hits,
            "removed_opcode_hit_count": len(removed_hits),
            "removed_opcode_summary": dict(
                Counter(str(h["base_opcode"]) for h in removed_hits)
            ),
            "removed_opcode_hits": removed_hits,
            "errors": self.errors,
            "warnings": self.warnings,
        }


def _parse_version_and_count(acc, expected_prefix, has_version=True):
    """Parse file version header (if present) and declared entry count."""
    lines = acc.lines
    idx = 0
    if has_version:
        idx, line = _next_nonempty(lines, idx)
        if line is None:
            acc.errors.append(f"{acc.file_type}: file is empty")
            acc.structure_success = False
            return idx
        if not line.startswith(expected_prefix):
            acc.warnings.append(
                f"{acc.file_type}: unexpected header {line!r} (expected prefix {expected_prefix!r})"
            )
        parts = line.split()
        try:
            acc.format_version = int(parts[-1])
        except (IndexError, ValueError):
            acc.format_version = None
        idx += 1

    idx, count_line = _next_nonempty(lines, idx)
    if count_line is None:
        acc.errors.append(f"{acc.file_type}: missing declared entry count")
        acc.structure_success = False
        return idx
    try:
        acc.declared_entries = int(count_line)
    except ValueError:
        acc.errors.append(f"{acc.file_type}: invalid entry count {count_line!r}")
        acc.structure_success = False
        return len(lines)
    return idx + 1


def _parse_scripts(acc):
    idx = _parse_version_and_count(acc, "scriptsfile version", has_version=True)
    lines = acc.lines
    while idx < len(lines):
        idx, header = _next_nonempty(lines, idx)
        if header is None:
            break
        script_name = header.split(maxsplit=1)[0]
        acc.discovered_entries += 1
        idx += 1

        idx, body = _next_nonempty(lines, idx)
        if body is None:
            acc.errors.append(f"scripts:{script_name}: missing body line (EOF)")
            acc.structure_success = False
            break
        tokens = _tokenize_line(lines[idx])
        acc.parse_block(idx, tokens, 0, script_name, "body", consume_all_remaining=True)
        idx += 1


def _parse_triggers(acc):
    idx = _parse_version_and_count(acc, "triggersfile version", has_version=True)
    lines = acc.lines
    while idx < len(lines):
        idx, line = _next_nonempty(lines, idx)
        if line is None:
            break
        entry_id = f"trigger_{acc.discovered_entries}"
        acc.discovered_entries += 1
        tokens = _tokenize_line(lines[idx])
        if len(tokens) < 5:
            acc.errors.append(f"triggers:{entry_id} line {idx + 1}: too few tokens ({len(tokens)})")
            acc.structure_success = False
            idx += 1
            continue
        cond = acc.parse_block(idx, tokens, 3, entry_id, "conditions", consume_all_remaining=False)
        if cond["structure_success"]:
            acc.parse_block(
                idx, tokens, cond["next_idx"], entry_id, "consequences", consume_all_remaining=True
            )
        idx += 1


def _parse_simple_triggers(acc):
    idx = _parse_version_and_count(acc, "simple_triggers_file version", has_version=True)
    lines = acc.lines
    while idx < len(lines):
        idx, line = _next_nonempty(lines, idx)
        if line is None:
            break
        entry_id = f"simple_trigger_{acc.discovered_entries}"
        acc.discovered_entries += 1
        tokens = _tokenize_line(lines[idx])
        if len(tokens) < 2:
            acc.errors.append(f"simple_triggers:{entry_id} line {idx + 1}: too few tokens")
            acc.structure_success = False
            idx += 1
            continue
        acc.parse_block(idx, tokens, 1, entry_id, "consequences", consume_all_remaining=True)
        idx += 1


def _parse_mission_templates(acc):
    idx = _parse_version_and_count(acc, "missionsfile version", has_version=True)
    lines = acc.lines
    while idx < len(lines):
        idx, header = _next_nonempty(lines, idx)
        if header is None:
            break
        mst_id = header.split(maxsplit=1)[0]
        acc.discovered_entries += 1
        # Description is always on the line immediately following header (may be blank)
        idx += 2

        # Spawn groups count line: '<num_groups> <group0...>' or '0 <num_triggers>'
        idx, grp_line = _next_nonempty(lines, idx)
        if grp_line is None:
            acc.errors.append(f"mission_templates:{mst_id}: unexpected EOF before spawn groups")
            acc.structure_success = False
            break
        grp_tokens = grp_line.split()
        try:
            num_groups = int(grp_tokens[0])
        except ValueError:
            acc.errors.append(
                f"mission_templates:{mst_id} line {idx + 1}: invalid group count {grp_tokens[0]!r}"
            )
            acc.structure_success = False
            break

        if num_groups == 0:
            if len(grp_tokens) >= 2:
                num_triggers = int(grp_tokens[1])
                idx += 1
            else:
                idx += 1
                idx, trig_cnt_line = _next_nonempty(lines, idx)
                if trig_cnt_line is None:
                    acc.errors.append(f"mission_templates:{mst_id}: EOF before trigger count")
                    acc.structure_success = False
                    break
                num_triggers = int(trig_cnt_line.split()[0])
                idx += 1
        else:
            # Group 0 is on grp_line; skip remaining num_groups - 1 group lines
            idx += 1
            for _ in range(num_groups - 1):
                idx, g_line = _next_nonempty(lines, idx)
                if g_line is None:
                    acc.errors.append(f"mission_templates:{mst_id}: EOF inside spawn groups")
                    acc.structure_success = False
                    return
                idx += 1
            idx, trig_cnt_line = _next_nonempty(lines, idx)
            if trig_cnt_line is None:
                acc.errors.append(f"mission_templates:{mst_id}: EOF before trigger count")
                acc.structure_success = False
                break
            try:
                num_triggers = int(trig_cnt_line.split()[0])
            except ValueError:
                acc.errors.append(
                    f"mission_templates:{mst_id} line {idx + 1}: invalid trigger count {trig_cnt_line!r}"
                )
                acc.structure_success = False
                break
            idx += 1

        for t_i in range(num_triggers):
            idx, trig_line = _next_nonempty(lines, idx)
            if trig_line is None:
                acc.errors.append(f"mission_templates:{mst_id}: EOF at trigger {t_i}")
                acc.structure_success = False
                return
            tokens = _tokenize_line(lines[idx])
            if len(tokens) < 5:
                acc.errors.append(
                    f"mission_templates:{mst_id} trigger {t_i} line {idx + 1}: too few tokens"
                )
                acc.structure_success = False
                idx += 1
                continue
            cond = acc.parse_block(
                idx, tokens, 3, f"{mst_id}:trigger_{t_i}", "conditions", consume_all_remaining=False
            )
            if cond["structure_success"]:
                acc.parse_block(
                    idx,
                    tokens,
                    cond["next_idx"],
                    f"{mst_id}:trigger_{t_i}",
                    "consequences",
                    consume_all_remaining=True,
                )
            idx += 1


def _parse_menus(acc):
    idx = _parse_version_and_count(acc, "menusfile version", has_version=True)
    lines = acc.lines
    while idx < len(lines):
        idx, header = _next_nonempty(lines, idx)
        if header is None:
            break
        tokens = _tokenize_line(lines[idx])
        if len(tokens) < 6:
            acc.errors.append(f"menus line {idx + 1}: malformed menu header")
            acc.structure_success = False
            idx += 1
            continue
        menu_id = tokens[0]
        acc.discovered_entries += 1

        # Header format: menu_<id> <flags> <text> <mesh> <cond_block> <num_items>
        cond = acc.parse_block(idx, tokens, 4, menu_id, "menu_conditions", consume_all_remaining=False)
        if not cond["structure_success"] or cond["next_idx"] >= len(tokens):
            acc.errors.append(f"menus:{menu_id} line {idx + 1}: missing menu item count")
            acc.structure_success = False
            idx += 1
            continue
        try:
            num_items = int(tokens[cond["next_idx"]])
        except ValueError:
            acc.errors.append(
                f"menus:{menu_id} line {idx + 1}: invalid menu item count {tokens[cond['next_idx']]!r}"
            )
            acc.structure_success = False
            idx += 1
            continue
        if cond["next_idx"] + 1 != len(tokens):
            acc.errors.append(
                f"menus:{menu_id} line {idx + 1}: trailing tokens after menu item count"
            )
            acc.structure_success = False
        idx += 1

        if num_items == 0:
            continue

        idx, items_line = _next_nonempty(lines, idx)
        if items_line is None:
            acc.errors.append(f"menus:{menu_id}: EOF before {num_items} menu items")
            acc.structure_success = False
            break
        item_tokens = _tokenize_line(lines[idx])
        pos = 0
        ok = True
        for item_i in range(num_items):
            if pos >= len(item_tokens):
                acc.errors.append(
                    f"menus:{menu_id} line {idx + 1}: truncated at menu item {item_i}/{num_items}"
                )
                acc.structure_success = False
                ok = False
                break
            mno_id = item_tokens[pos]
            pos += 1
            item_cond = acc.parse_block(
                idx,
                item_tokens,
                pos,
                f"{menu_id}:{mno_id}",
                "option_conditions",
                consume_all_remaining=False,
            )
            if not item_cond["structure_success"]:
                ok = False
                break
            pos = item_cond["next_idx"]
            if pos >= len(item_tokens):
                acc.errors.append(
                    f"menus:{menu_id}:{mno_id} line {idx + 1}: missing option text"
                )
                acc.structure_success = False
                ok = False
                break
            pos += 1  # skip option_text token
            item_cons = acc.parse_block(
                idx,
                item_tokens,
                pos,
                f"{menu_id}:{mno_id}",
                "option_consequences",
                consume_all_remaining=False,
            )
            if not item_cons["structure_success"]:
                ok = False
                break
            pos = item_cons["next_idx"]
            if pos >= len(item_tokens):
                acc.errors.append(
                    f"menus:{menu_id}:{mno_id} line {idx + 1}: missing door_name token"
                )
                acc.structure_success = False
                ok = False
                break
            pos += 1  # skip door_name token
        if ok and pos != len(item_tokens):
            acc.errors.append(
                f"menus:{menu_id} line {idx + 1}: {len(item_tokens) - pos} unexpected trailing tokens in menu items"
            )
            acc.structure_success = False
        idx += 1


def _parse_conversation(acc):
    idx = _parse_version_and_count(acc, "dialogsfile version", has_version=True)
    version = acc.format_version or 1
    lines = acc.lines
    while idx < len(lines):
        idx, line = _next_nonempty(lines, idx)
        if line is None:
            break
        tokens = _tokenize_line(lines[idx])
        if len(tokens) < 7:
            acc.errors.append(f"conversation line {idx + 1}: too few tokens ({len(tokens)})")
            acc.structure_success = False
            idx += 1
            continue
        dialog_id = tokens[0]
        entry_id = f"{dialog_id}#{acc.discovered_entries}"
        acc.discovered_entries += 1

        # Format: <dialog_id> <speaker> <input_state> <cond_block> <text> <output_state> <cons_block> [<voice_over>]
        cond = acc.parse_block(idx, tokens, 3, entry_id, "conditions", consume_all_remaining=False)
        if not cond["structure_success"]:
            idx += 1
            continue
        pos = cond["next_idx"]
        if pos + 2 >= len(tokens):
            acc.errors.append(
                f"conversation:{entry_id} line {idx + 1}: missing text/output_state/consequences"
            )
            acc.structure_success = False
            idx += 1
            continue
        pos += 2  # skip <text> and <output_state>

        cons = acc.parse_block(
            idx,
            tokens,
            pos,
            entry_id,
            "consequences",
            consume_all_remaining=(version < 2),
        )
        if cons["structure_success"] and version >= 2:
            remaining = len(tokens) - cons["next_idx"]
            if remaining not in (0, 1):
                acc.errors.append(
                    f"conversation:{entry_id} line {idx + 1}: expected voice_over token, "
                    f"found {remaining} trailing tokens"
                )
                acc.structure_success = False
        idx += 1


def _parse_simple_trigger_children(acc, lines, idx, parent_id, num_triggers):
    """Parse num_triggers child lines of '<check_interval> <stmt_block>'."""
    for t_i in range(num_triggers):
        idx, trig_line = _next_nonempty(lines, idx)
        if trig_line is None:
            acc.errors.append(f"{acc.file_type}:{parent_id}: EOF at trigger {t_i}/{num_triggers}")
            acc.structure_success = False
            return idx
        tokens = _tokenize_line(lines[idx])
        if len(tokens) < 2:
            acc.errors.append(
                f"{acc.file_type}:{parent_id} trigger {t_i} line {idx + 1}: too few tokens"
            )
            acc.structure_success = False
            idx += 1
            continue
        acc.parse_block(
            idx, tokens, 1, f"{parent_id}:trigger_{t_i}", "consequences", consume_all_remaining=True
        )
        idx += 1
    return idx


def _parse_presentations(acc):
    idx = _parse_version_and_count(acc, "presentationsfile version", has_version=True)
    lines = acc.lines
    while idx < len(lines):
        idx, header = _next_nonempty(lines, idx)
        if header is None:
            break
        tokens = header.split()
        if len(tokens) < 4:
            acc.errors.append(f"presentations line {idx + 1}: malformed header {header!r}")
            acc.structure_success = False
            idx += 1
            continue
        prsnt_id = tokens[0]
        num_triggers = int(tokens[3])
        acc.discovered_entries += 1
        idx = _parse_simple_trigger_children(acc, lines, idx + 1, prsnt_id, num_triggers)


def _parse_tableau_materials(acc):
    idx = _parse_version_and_count(acc, "", has_version=False)
    lines = acc.lines
    while idx < len(lines):
        idx, line = _next_nonempty(lines, idx)
        if line is None:
            break
        tokens = _tokenize_line(lines[idx])
        if len(tokens) < 10:
            acc.errors.append(f"tableau_materials line {idx + 1}: too few tokens ({len(tokens)})")
            acc.structure_success = False
            idx += 1
            continue
        tab_id = tokens[0]
        acc.discovered_entries += 1
        acc.parse_block(idx, tokens, 9, tab_id, "operations", consume_all_remaining=True)
        idx += 1


def _parse_scene_props(acc):
    idx = _parse_version_and_count(acc, "scene_propsfile version", has_version=True)
    lines = acc.lines
    while idx < len(lines):
        idx, header = _next_nonempty(lines, idx)
        if header is None:
            break
        tokens = header.split()
        if len(tokens) < 6:
            acc.errors.append(f"scene_props line {idx + 1}: malformed header {header!r}")
            acc.structure_success = False
            idx += 1
            continue
        spr_id = tokens[0]
        num_triggers = int(tokens[5])
        acc.discovered_entries += 1
        idx = _parse_simple_trigger_children(acc, lines, idx + 1, spr_id, num_triggers)


def _parse_item_kinds1(acc):
    idx = _parse_version_and_count(acc, "itemsfile version", has_version=True)
    version = acc.format_version or 2
    lines = acc.lines
    while idx < len(lines):
        idx, item_line = _next_nonempty(lines, idx)
        if item_line is None:
            break
        tokens = item_line.split()
        item_id = tokens[0]
        acc.discovered_entries += 1
        idx += 1

        # Version 3 (Warband) adds faction list before trigger count
        if version >= 3:
            idx, fac_cnt_line = _next_nonempty(lines, idx)
            if fac_cnt_line is None:
                acc.errors.append(f"item_kinds1:{item_id}: EOF before faction count")
                acc.structure_success = False
                break
            try:
                num_factions = int(fac_cnt_line.split()[0])
            except ValueError:
                acc.errors.append(
                    f"item_kinds1:{item_id} line {idx + 1}: invalid faction count {fac_cnt_line!r}"
                )
                acc.structure_success = False
                break
            idx += 1
            if num_factions > 0:
                idx, fac_ids_line = _next_nonempty(lines, idx)
                if fac_ids_line is None:
                    acc.errors.append(f"item_kinds1:{item_id}: EOF before faction IDs")
                    acc.structure_success = False
                    break
                idx += 1

        idx, trig_cnt_line = _next_nonempty(lines, idx)
        if trig_cnt_line is None:
            acc.errors.append(f"item_kinds1:{item_id}: EOF before trigger count")
            acc.structure_success = False
            break
        try:
            num_triggers = int(trig_cnt_line.split()[0])
        except ValueError:
            acc.errors.append(
                f"item_kinds1:{item_id} line {idx + 1}: invalid trigger count {trig_cnt_line!r}"
            )
            acc.structure_success = False
            break
        idx = _parse_simple_trigger_children(acc, lines, idx + 1, item_id, num_triggers)


def _parse_map_icons(acc):
    idx = _parse_version_and_count(acc, "map_icons_file version", has_version=True)
    lines = acc.lines
    while idx < len(lines):
        idx, header = _next_nonempty(lines, idx)
        if header is None:
            break
        tokens = header.split()
        if len(tokens) < 9:
            acc.errors.append(f"map_icons line {idx + 1}: malformed header {header!r}")
            acc.structure_success = False
            idx += 1
            continue
        icon_id = tokens[0]
        num_triggers = int(tokens[8])
        acc.discovered_entries += 1
        idx = _parse_simple_trigger_children(acc, lines, idx + 1, icon_id, num_triggers)


_PARSERS = {
    "scripts": _parse_scripts,
    "triggers": _parse_triggers,
    "simple_triggers": _parse_simple_triggers,
    "mission_templates": _parse_mission_templates,
    "menus": _parse_menus,
    "conversation": _parse_conversation,
    "presentations": _parse_presentations,
    "tableau_materials": _parse_tableau_materials,
    "scene_props": _parse_scene_props,
    "item_kinds1": _parse_item_kinds1,
    "map_icons": _parse_map_icons,
}


def scan_txt_file(filepath, file_type=None, known_opcodes=None, id_table_mappings=None):
    """
    Scan a single bytecode-bearing TXT file and return (report_dict, accumulator).
    """
    resolved_type = file_type or detect_file_type(filepath)
    if resolved_type not in _PARSERS:
        raise ValueError(f"Unsupported file_type: {resolved_type!r}")

    sha256_hex = compute_sha256(filepath)
    lines, line_ending = read_lines_preserving_endings(filepath)
    acc = _FileScanAccumulator(
        filepath=filepath,
        file_type=resolved_type,
        lines=lines,
        line_ending=line_ending,
        known_opcodes=known_opcodes,
    )
    _PARSERS[resolved_type](acc)
    report = acc.finalize(sha256_hex, id_table_mappings=id_table_mappings)
    return report, acc


def convert_txt_file(input_path, mappings, output_path, file_type=None, verify_roundtrip=True):
    """
    Losslessly apply single-pass non-chained opcode mappings to any of the 11
    bytecode-bearing TXT files using span-based token replacement.

    Preserves every space, blank line, and CRLF/LF line ending byte-for-byte.
    """
    resolved_type = file_type or detect_file_type(input_path)
    scan_report, acc = scan_txt_file(input_path, file_type=resolved_type)
    if not scan_report["structure_success"]:
        raise RuntimeError(
            f"Refusing to convert structurally invalid file {input_path}: "
            + "; ".join(scan_report["errors"][:5])
        )

    # Filter mappings to opcodes actually present in this file
    used_bases = {loc["base_opcode"] for loc in acc.opcode_locations}
    active_mappings = {k: v for k, v in mappings.items() if k in used_bases}

    # Group replacements per line_idx
    per_line_replacements = {}
    changes = []
    for loc in acc.opcode_locations:
        base_op = loc["base_opcode"]
        if base_op not in active_mappings:
            continue
        raw_op = loc["raw_opcode"]
        modifiers = raw_op & MODIFIER_MASK
        new_base = active_mappings[base_op]
        new_raw = modifiers | new_base

        line_idx = loc["line_idx"]
        tok_idx = loc["token_index"]
        per_line_replacements.setdefault(line_idx, {})[tok_idx] = str(new_raw)
        changes.append({
            "entry_id": loc["entry_id"],
            "block_name": loc["block_name"],
            "line_idx": line_idx,
            "line_number": loc["line_number"],
            "statement_index": loc["statement_index"],
            "token_index": tok_idx,
            "old_raw": raw_op,
            "old_base": base_op,
            "new_raw": new_raw,
            "new_base": new_base,
            "modifiers": modifiers,
        })

    out_lines = list(acc.lines)
    for line_idx, repls in per_line_replacements.items():
        out_lines[line_idx] = replace_token_spans(out_lines[line_idx], repls)

    out_dir = os.path.dirname(os.path.abspath(output_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(output_path, "w", encoding="utf-8", newline="") as f:
        f.writelines(out_lines)

    output_sha256 = compute_sha256(output_path)

    # Point-by-point round-trip verification
    roundtrip_sha256 = None
    roundtrip_matches = None
    if verify_roundtrip:
        restored_lines = list(out_lines)
        restore_per_line = {}
        for ch in changes:
            restore_per_line.setdefault(ch["line_idx"], {})[ch["token_index"]] = str(ch["old_raw"])
        for line_idx, repls in restore_per_line.items():
            restored_lines[line_idx] = replace_token_spans(restored_lines[line_idx], repls)
        roundtrip_path = output_path + ".roundtrip"
        with open(roundtrip_path, "w", encoding="utf-8", newline="") as f:
            f.writelines(restored_lines)
        roundtrip_sha256 = compute_sha256(roundtrip_path)
        os.remove(roundtrip_path)
        roundtrip_matches = roundtrip_sha256 == scan_report["sha256"]

    return {
        "file_name": os.path.basename(input_path),
        "file_type": resolved_type,
        "input_path": input_path,
        "output_path": output_path,
        "input_sha256": scan_report["sha256"],
        "output_sha256": output_sha256,
        "declared_entries": scan_report["declared_entries"],
        "total_blocks": scan_report["total_blocks"],
        "declared_statements": scan_report["declared_statements"],
        "mappings_applied": {str(k): v for k, v in sorted(active_mappings.items())},
        "total_token_changes": len(changes),
        "old_base_counts": dict(Counter(str(c["old_base"]) for c in changes)),
        "new_base_counts": dict(Counter(str(c["new_base"]) for c in changes)),
        "changes": changes,
        "roundtrip": {
            "sha256": roundtrip_sha256,
            "matches_original": roundtrip_matches,
        },
    }


def verify_converted_file(converted_path, file_record, valid_base_opcodes):
    """
    Run Check A (100% target opcode coverage + structural validity) and Check B
    (point-by-point restoration == original SHA-256) on a converted TXT file.
    """
    file_type = file_record["file_type"]
    scan_report, acc = scan_txt_file(
        converted_path, file_type=file_type, known_opcodes=valid_base_opcodes
    )
    check_a_pass = (
        scan_report["structure_success"]
        and scan_report["opcode_identification_status"] == "ok"
        and not scan_report["unknown_opcodes"]
        and not scan_report["errors"]
    )

    # Check B: verify each recorded change exists at exact (line_idx, token_index)
    # and restoring every point reproduces input_sha256
    lines = list(acc.lines)
    restore_errors = []
    restore_per_line = {}
    for ch in file_record.get("changes", []):
        line_idx = ch["line_idx"]
        tok_idx = ch["token_index"]
        expected_new = ch["new_raw"]
        old_raw = ch["old_raw"]
        if line_idx < 0 or line_idx >= len(lines):
            restore_errors.append(f"line_idx {line_idx} out of bounds")
            continue
        tokens = _tokenize_line(lines[line_idx])
        if tok_idx < 0 or tok_idx >= len(tokens):
            restore_errors.append(f"line {line_idx + 1} token_index {tok_idx} out of bounds")
            continue
        actual_raw = int(tokens[tok_idx])
        if actual_raw != expected_new:
            restore_errors.append(
                f"line {line_idx + 1} token {tok_idx}: expected {expected_new}, found {actual_raw}"
            )
            continue
        restore_per_line.setdefault(line_idx, {})[tok_idx] = str(old_raw)

    restored_sha256 = None
    check_b_pass = False
    if not restore_errors:
        for line_idx, repls in restore_per_line.items():
            lines[line_idx] = replace_token_spans(lines[line_idx], repls)
        tmp_path = converted_path + ".verify_restore.roundtrip"
        with open(tmp_path, "w", encoding="utf-8", newline="") as f:
            f.writelines(lines)
        restored_sha256 = compute_sha256(tmp_path)
        os.remove(tmp_path)
        check_b_pass = restored_sha256 == file_record["input_sha256"]

    return {
        "file_name": file_record["file_name"],
        "file_type": file_type,
        "check_A": {
            "status": "PASS" if check_a_pass else "FAIL",
            "structure_success": scan_report["structure_success"],
            "unknown_opcodes": scan_report["unknown_opcodes"],
            "declared_entries": scan_report["declared_entries"],
            "declared_statements": scan_report["declared_statements"],
            "errors": scan_report["errors"],
        },
        "check_B": {
            "status": "PASS" if check_b_pass else "FAIL",
            "restored_positions": len(file_record.get("changes", [])),
            "expected_sha256": file_record["input_sha256"],
            "restored_sha256": restored_sha256,
            "restore_errors": restore_errors,
        },
    }


def _resolve_target_files(mod_dir, requested_files=None):
    """Return list of existing bytecode TXT paths inside mod_dir."""
    names = requested_files if requested_files else BYTECODE_TXT_FILES
    resolved = []
    for name in names:
        path = name if os.path.isabs(name) else os.path.join(mod_dir, name)
        if os.path.exists(path):
            resolved.append(path)
        elif requested_files:
            raise FileNotFoundError(f"Requested TXT file not found: {path}")
    return resolved


def _write_markdown_scan_summary(summary, md_path):
    """Write a human-readable Markdown summary table of the multi-TXT scan."""
    lines = [
        "# Full-Mod Bytecode Opcode Scan Report",
        "",
        f"- **Mod directory:** `{summary['mod_dir']}`",
        f"- **Target header:** `{summary.get('header_path') or 'not_checked'}`",
        f"- **Identification table:** `{summary.get('id_table_path') or 'not_provided'}`",
        f"- **Files scanned:** {summary['totals']['files_scanned']}",
        f"- **Total entries:** {summary['totals']['declared_entries']}",
        f"- **Total statement blocks:** {summary['totals']['total_blocks']}",
        f"- **Total statements:** {summary['totals']['declared_statements']}",
        f"- **Total changed-opcode hits:** {summary['totals']['changed_opcode_hits']}",
        f"- **Total removed-opcode hits:** {summary['totals']['removed_opcode_hits']}",
        f"- **All files structurally valid:** {summary['totals']['all_structure_success']}",
        "",
        "| File | Ver | Entries | Blocks | Statements | Structure | Unknown Ops | Changed Hits | Removed Hits |",
        "|---|---:|---:|---:|---:|:---:|---:|---:|---:|",
    ]
    for rep in summary["files"]:
        ver = rep["format_version"] if rep["format_version"] is not None else "-"
        struct = "OK" if rep["structure_success"] else "FAIL"
        unk = sum(rep["unknown_opcodes"].values())
        chg = rep["changed_opcode_hit_count"]
        rem = rep["removed_opcode_hit_count"]
        lines.append(
            f"| `{rep['file_name']}` | {ver} | {rep['declared_entries']} | "
            f"{rep['total_blocks']} | {rep['declared_statements']} | {struct} | "
            f"{unk} | {chg} | {rem} |"
        )
    lines.append("")

    changed_files = [r for r in summary["files"] if r["changed_opcode_hit_count"] > 0]
    if changed_files:
        lines.append("## Files Requiring Opcode Conversion")
        lines.append("")
        for rep in changed_files:
            lines.append(f"### `{rep['file_name']}` ({rep['changed_opcode_hit_count']} hits)")
            lines.append(f"- Breakdown by old base opcode: `{rep['changed_opcode_summary']}`")
            lines.append("")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def cmd_scan(args):
    known_opcodes = None
    resolved_header = None
    if args.header is not None:
        resolved_header = resolve_header_operations_path(args.header or None)
        known_opcodes = load_valid_base_opcodes(resolved_header)

    id_table_mappings = None
    if args.id_table:
        id_table_mappings = load_identification_table(args.id_table).get("mappings", {})

    targets = _resolve_target_files(args.mod_dir, args.files)
    if not targets:
        print(f"Error: No bytecode TXT files found in {args.mod_dir}")
        return 1

    file_reports = []
    aggregate_base = Counter()
    for path in targets:
        rep, _ = scan_txt_file(
            path,
            known_opcodes=known_opcodes,
            id_table_mappings=id_table_mappings,
        )
        file_reports.append(rep)
        for op_str, cnt in rep["base_usage"].items():
            aggregate_base[op_str] += cnt
        status_tag = "OK" if rep["structure_success"] else "FAIL"
        print(
            f"[{status_tag:4s}] {rep['file_name']:22s} "
            f"entries={rep['declared_entries']:4d} "
            f"blocks={rep['total_blocks']:5d} "
            f"stmts={rep['declared_statements']:6d} "
            f"unknown={sum(rep['unknown_opcodes'].values()):3d} "
            f"changed={rep['changed_opcode_hit_count']:3d} "
            f"removed={rep['removed_opcode_hit_count']:3d}"
        )

    summary = {
        "mod_dir": os.path.abspath(args.mod_dir),
        "header_path": resolved_header,
        "id_table_path": args.id_table,
        "totals": {
            "files_scanned": len(file_reports),
            "declared_entries": sum(r["declared_entries"] for r in file_reports),
            "total_blocks": sum(r["total_blocks"] for r in file_reports),
            "declared_statements": sum(r["declared_statements"] for r in file_reports),
            "parsed_statements": sum(r["parsed_statements"] for r in file_reports),
            "unique_base_opcodes": len(aggregate_base),
            "unknown_opcode_hits": sum(
                sum(r["unknown_opcodes"].values()) for r in file_reports
            ),
            "changed_opcode_hits": sum(r["changed_opcode_hit_count"] for r in file_reports),
            "removed_opcode_hits": sum(r["removed_opcode_hit_count"] for r in file_reports),
            "all_structure_success": all(r["structure_success"] for r in file_reports),
            "all_file_success": all(r["file_success"] for r in file_reports),
        },
        "aggregate_base_usage": dict(sorted(aggregate_base.items(), key=lambda kv: int(kv[0]))),
        "files": file_reports,
    }

    if args.output_dir:
        os.makedirs(args.output_dir, exist_ok=True)
        json_path = os.path.join(args.output_dir, "scan_all_summary.json")
        md_path = os.path.join(args.output_dir, "scan_all_summary.md")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        _write_markdown_scan_summary(summary, md_path)
        print(f"\nReports written to: {json_path} and {md_path}")

    return 0 if summary["totals"]["all_structure_success"] else 1


def cmd_convert(args):
    mappings = load_changed_mappings(args.id_table)
    targets = _resolve_target_files(args.mod_dir, args.files)
    if not targets:
        print(f"Error: No bytecode TXT files found in {args.mod_dir}")
        return 1

    os.makedirs(args.output_dir, exist_ok=True)
    records = []
    all_roundtrip_ok = True
    for path in targets:
        out_path = os.path.join(args.output_dir, os.path.basename(path))
        rec = convert_txt_file(path, mappings, out_path, verify_roundtrip=True)
        records.append(rec)
        rt_ok = bool(rec["roundtrip"]["matches_original"])
        if not rt_ok:
            all_roundtrip_ok = False
        print(
            f"[{'OK' if rt_ok else 'FAIL':4s}] {rec['file_name']:22s} "
            f"changes={rec['total_token_changes']:4d} "
            f"mappings={rec['mappings_applied']} "
            f"roundtrip={rt_ok}"
        )

    full_report = {
        "mod_dir": os.path.abspath(args.mod_dir),
        "output_dir": os.path.abspath(args.output_dir),
        "identification_table": args.id_table,
        "table_changed_mappings": {str(k): v for k, v in sorted(mappings.items())},
        "totals": {
            "files_processed": len(records),
            "files_modified": sum(1 for r in records if r["total_token_changes"] > 0),
            "total_token_changes": sum(r["total_token_changes"] for r in records),
            "all_roundtrip_match": all_roundtrip_ok,
        },
        "files": records,
    }
    report_path = os.path.join(args.output_dir, "conversion_all_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(full_report, f, indent=2, ensure_ascii=False)
    print(f"\nConversion report saved to: {report_path}")
    return 0 if all_roundtrip_ok else 1


def cmd_verify(args):
    resolved_header = resolve_header_operations_path(args.header)
    valid_base_opcodes = load_valid_base_opcodes(resolved_header)
    with open(args.report, "r", encoding="utf-8") as f:
        conv_report = json.load(f)

    results = []
    all_pass = True
    for rec in conv_report["files"]:
        converted_path = os.path.join(args.converted_dir, rec["file_name"])
        res = verify_converted_file(converted_path, rec, valid_base_opcodes)
        results.append(res)
        ok = res["check_A"]["status"] == "PASS" and res["check_B"]["status"] == "PASS"
        if not ok:
            all_pass = False
        print(
            f"[{'PASS' if ok else 'FAIL':4s}] {res['file_name']:22s} "
            f"CheckA={res['check_A']['status']} (unk={len(res['check_A']['unknown_opcodes'])}) "
            f"CheckB={res['check_B']['status']} (restored={res['check_B']['restored_positions']})"
        )

    summary = {
        "converted_dir": os.path.abspath(args.converted_dir),
        "header_path": resolved_header,
        "header_sha256": compute_sha256(resolved_header),
        "all_pass": all_pass,
        "files": results,
    }
    if args.output:
        out_dir = os.path.dirname(os.path.abspath(args.output))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        print(f"\nVerification summary saved to: {args.output}")

    return 0 if all_pass else 1


def build_arg_parser():
    parser = argparse.ArgumentParser(
        description="Multi-TXT bytecode opcode scanner, converter, and verifier (all 11 M&B/Warband TXT files)."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_scan = subparsers.add_parser("scan", help="Scan bytecode TXT files for opcode usage & migration hits")
    p_scan.add_argument("--mod-dir", required=True, help="Directory containing mod .txt files")
    p_scan.add_argument(
        "--header",
        nargs="?",
        const="",
        default=None,
        help="Validate against target header_operations.py (pass without value to auto-detect 1.174 header)",
    )
    p_scan.add_argument(
        "--id-table",
        default=None,
        help="Optional docs/opcode_identification_table.json to highlight changed/removed opcodes",
    )
    p_scan.add_argument("--output-dir", default=None, help="Optional directory to write JSON & Markdown reports")
    p_scan.add_argument("--files", nargs="+", default=None, help="Optional subset of TXT filenames to scan")
    p_scan.set_defaults(func=cmd_scan)

    p_conv = subparsers.add_parser("convert", help="Losslessly convert changed opcodes across all bytecode TXT files")
    p_conv.add_argument("--mod-dir", required=True, help="Directory containing source mod .txt files")
    p_conv.add_argument("--id-table", required=True, help="Path to opcode_identification_table.json")
    p_conv.add_argument("--output-dir", required=True, help="Directory to write converted .txt files and report")
    p_conv.add_argument("--files", nargs="+", default=None, help="Optional subset of TXT filenames to convert")
    p_conv.set_defaults(func=cmd_convert)

    p_ver = subparsers.add_parser("verify", help="Verify converted TXT files (Check A + Check B)")
    p_ver.add_argument("--converted-dir", required=True, help="Directory containing converted .txt files")
    p_ver.add_argument("--report", required=True, help="Path to conversion_all_report.json")
    p_ver.add_argument("--header", default=None, help="Target Warband 1.174 header_operations.py (auto-detected if omitted)")
    p_ver.add_argument("--output", default=None, help="Optional path to save verification summary JSON")
    p_ver.set_defaults(func=cmd_verify)

    return parser


def main(argv=None):
    args = build_arg_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
