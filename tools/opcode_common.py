#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shared core utilities for Mount & Blade 1.011 -> Warband 1.174 opcode tooling.

Centralizes:
  * Modifier bit constants (NEG_FLAG, THIS_OR_NEXT_FLAG, MODIFIER_MASK)
  * Safe AST constant evaluator (ExpressionEvaluator, evaluate_expression)
  * header_operations.py path resolution and opcode table loading
  * Statement-block parsing and lossless span-based token replacement
  * Structured scripts.txt parsing and reconstruction
  * SHA-256 hashing and identification table loading
"""

import ast
import hashlib
import json
import os
import re

# Modifier bit definitions from Mount & Blade / Warband header_operations.py
NEG_FLAG = 0x80000000
THIS_OR_NEXT_FLAG = 0x40000000
NEG = NEG_FLAG
THIS_OR_NEXT = THIS_OR_NEXT_FLAG
MODIFIER_MASK = NEG_FLAG | THIS_OR_NEXT_FLAG

# Maximum plausible parameter count for a single operation.
MAX_EXPECTED_PARAM_COUNT = 100

# Repository root directory (parent of tools/)
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Canonical search order for Warband 1.174 header_operations.py
DEFAULT_HEADER_CANDIDATES_1174 = (
    "module_system_1174/header_operations.py",
    "rtw_port/header_operations.py",
    "Native_1174/module_system/header_operations.py",
    "module_system_1174/module_system/header_operations.py",
)

# Known SHA-256 of RTW original scripts.txt (reference default)
DEFAULT_RTW_SCRIPTS_SHA256 = (
    "d667feb4c11fb45f838f436a068164ece76e3fb3c06d162c8174d8c3e20f2e88"
)

_TOKEN_RE = re.compile(r"\S+")


def compute_sha256(filepath):
    """Compute the SHA-256 hex digest of a file."""
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def resolve_header_operations_path(explicit_path=None, project_root=None):
    """
    Resolve a valid Warband 1.174 header_operations.py path.

    If explicit_path is given, verifies it exists (checking as-is and relative
    to project_root). Otherwise searches DEFAULT_HEADER_CANDIDATES_1174 against
    CWD first, then project_root.
    """
    root = project_root or PROJECT_ROOT

    if explicit_path:
        if os.path.exists(explicit_path):
            return explicit_path
        candidate = os.path.join(root, explicit_path)
        if os.path.exists(candidate):
            return candidate
        raise FileNotFoundError(f"header_operations.py not found: {explicit_path}")

    for rel in DEFAULT_HEADER_CANDIDATES_1174:
        if os.path.exists(rel):
            return rel
    for rel in DEFAULT_HEADER_CANDIDATES_1174:
        candidate = os.path.join(root, rel)
        if os.path.exists(candidate):
            return candidate

    raise FileNotFoundError(
        "Could not locate Warband 1.174 header_operations.py. Checked: "
        + ", ".join(DEFAULT_HEADER_CANDIDATES_1174)
    )


class ExpressionEvaluator(ast.NodeVisitor):
    """
    Evaluates a Python AST node to a constant value.
    Supports constants, names (variables), binary operations, and unary operations.
    Rejects unsupported node types with explicit errors.
    """

    def __init__(self, constants):
        self.constants = constants
        self.evaluated_value = None

    def evaluate(self, node):
        self.visit(node)
        return self.evaluated_value

    def _require_value(self, value, message):
        if value is None:
            raise ValueError(message)
        return value

    def visit_Constant(self, node):
        self.evaluated_value = node.value

    def visit_Name(self, node):
        if node.id in self.constants:
            self.evaluated_value = self.constants[node.id]
        else:
            raise NameError(f"Undefined constant: {node.id}")

    # Reject unsupported AST node types
    def visit_Call(self, node):
        raise TypeError(
            f"Unsupported AST node: function call "
            f"({node.func.id if hasattr(node.func, 'id') else node.func})"
        )

    def visit_Attribute(self, node):
        raise TypeError(f"Unsupported AST node: attribute access ({node.attr})")

    def visit_Subscript(self, node):
        raise TypeError(f"Unsupported AST node: subscript ({node.slice})")

    def visit_IfExp(self, node):
        raise TypeError("Unsupported AST node: ternary expression")

    def generic_visit(self, node):
        raise TypeError(f"Unsupported AST node: {type(node).__name__}")

    def visit_BinOp(self, node):
        left_value = self._require_value(
            ExpressionEvaluator(self.constants).evaluate(node.left),
            "Left operand could not be evaluated",
        )
        right_value = self._require_value(
            ExpressionEvaluator(self.constants).evaluate(node.right),
            "Right operand could not be evaluated",
        )

        if isinstance(node.op, ast.Add):
            self.evaluated_value = left_value + right_value
        elif isinstance(node.op, ast.Sub):
            self.evaluated_value = left_value - right_value
        elif isinstance(node.op, ast.Mult):
            self.evaluated_value = left_value * right_value
        elif isinstance(node.op, ast.Div):
            self.evaluated_value = left_value / right_value
        elif isinstance(node.op, ast.Mod):
            self.evaluated_value = left_value % right_value
        elif isinstance(node.op, ast.LShift):
            self.evaluated_value = left_value << right_value
        elif isinstance(node.op, ast.RShift):
            self.evaluated_value = left_value >> right_value
        elif isinstance(node.op, ast.BitOr):
            self.evaluated_value = left_value | right_value
        elif isinstance(node.op, ast.BitAnd):
            self.evaluated_value = left_value & right_value
        elif isinstance(node.op, ast.BitXor):
            self.evaluated_value = left_value ^ right_value
        else:
            raise TypeError(f"Unsupported binary operator: {type(node.op).__name__}")

    def visit_UnaryOp(self, node):
        operand_value = self._require_value(
            ExpressionEvaluator(self.constants).evaluate(node.operand),
            "Operand could not be evaluated",
        )

        if isinstance(node.op, ast.USub):
            self.evaluated_value = -operand_value
        elif isinstance(node.op, ast.UAdd):
            self.evaluated_value = +operand_value
        elif isinstance(node.op, ast.Invert):
            self.evaluated_value = ~operand_value
        else:
            raise TypeError(f"Unsupported unary operator: {type(node.op).__name__}")


def evaluate_expression(expression_str, known_constants, filepath="", line_num=0):
    """Evaluate a Python expression string safely using AST."""
    try:
        node = ast.parse(expression_str, mode="eval")
        return ExpressionEvaluator(known_constants).evaluate(node.body)
    except (ValueError, TypeError, NameError) as e:
        return f"ERROR: {e} in {filepath}:{line_num} - '{expression_str}'"
    except Exception as e:
        return f"UNEXPECTED ERROR: {e} in {filepath}:{line_num} - '{expression_str}'"


def load_known_opcodes(header_operations_path):
    """
    Parse header_operations.py using AST to extract opcode definitions.

    Returns a dict mapping opcode_name -> (opcode_value, param_count).
    Param count is extracted from inline comments in the format:
    # (opcode_name,param1,param2),
    """
    known_constants = {
        "neg": NEG_FLAG,
        "this_or_next": THIS_OR_NEXT_FLAG,
    }
    result = {}

    with open(header_operations_path, "r", encoding="utf-8") as f:
        content = f.read()

    lines = content.splitlines()
    tree = ast.parse(content, filename=header_operations_path)

    for node in tree.body:
        if isinstance(node, ast.Assign):
            if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                var_name = node.targets[0].id

                if isinstance(node.value, (ast.List, ast.Tuple)):
                    continue

                try:
                    value = ExpressionEvaluator(known_constants).evaluate(node.value)
                    if isinstance(value, (int, float)):
                        param_count = 0
                        if hasattr(node, "lineno") and node.lineno <= len(lines):
                            line = lines[node.lineno - 1]
                            comment_start = line.find("#")
                            if comment_start != -1:
                                comment = line[comment_start:]
                                match = re.search(r"\(([^)]+)\)", comment)
                                if match:
                                    parts = [p.strip() for p in match.group(1).split(",")]
                                    if len(parts) > 1:
                                        param_count = len(parts) - 1
                                    elif len(parts) == 1 and parts[0]:
                                        param_count = 0

                        known_constants[var_name] = value
                        result[var_name] = (int(value), param_count)
                except Exception:
                    pass

    return result


def load_valid_base_opcodes(header_operations_path):
    """Return the set of integer base opcode values defined in header_operations.py."""
    known = load_known_opcodes(header_operations_path)
    valid = set()
    for _, (opcode_val, _) in known.items():
        base_opcode, _, _ = extract_base_opcode(opcode_val)
        valid.add(opcode_val)
        valid.add(base_opcode)
    return valid


def load_identification_table(table_path):
    """Load the full opcode identification table JSON."""
    with open(table_path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_changed_mappings(table_path):
    """Load identification table and extract old_value -> new_value for 'changed' opcodes."""
    table = load_identification_table(table_path)
    mappings = {}
    for _, mapping in table.get("mappings", {}).items():
        if mapping.get("status") == "changed":
            mappings[mapping["old_value"]] = mapping["new_value"]
    return mappings


def extract_base_opcode(raw_opcode):
    """
    Extract the base opcode and modifier flags from a raw opcode integer.

    Returns (base_opcode, has_neg, has_this_or_next).
    """
    flags = raw_opcode & MODIFIER_MASK
    has_neg = bool(flags & NEG_FLAG)
    has_this_or_next = bool(flags & THIS_OR_NEXT_FLAG)
    base_opcode = raw_opcode & ~MODIFIER_MASK
    return base_opcode, has_neg, has_this_or_next


def strip_inline_comment(line):
    """Strip an inline '#' comment from a line."""
    hash_pos = line.find("#")
    if hash_pos != -1:
        return line[:hash_pos]
    return line


def parse_statement_block(
    tokens,
    start_idx=0,
    known_opcodes=None,
    capture_statement_details=False,
    max_param_count=MAX_EXPECTED_PARAM_COUNT,
    consume_all_remaining=False,
    context_label="",
):
    """
    Parse a single Mount & Blade statement block from a token list.

    Expected token layout starting at start_idx:
        <declared_count> [<raw_opcode> <param_count> <p1> ... <pN>] * declared_count

    Args:
        tokens: list of string tokens.
        start_idx: index of the declared statement count token.
        known_opcodes: optional set of valid integer base opcodes (None = no check).
        capture_statement_details: whether to populate the 'statements' list.
        max_param_count: sanity ceiling for param_count.
        consume_all_remaining: if True (e.g. scripts.txt body line), keep parsing
            until tokens are exhausted so trailing garbage tokens are flagged.
            If False (embedded block inside triggers/menus/dialogs), stop after
            declared_count statements and return next_idx for subsequent fields.
        context_label: human-readable prefix for error messages.

    Returns:
        dict with parsing statistics, errors, next_idx, and opcode_positions.
    """
    prefix = f"{context_label}: " if context_label else ""
    n_tokens = len(tokens)

    structure_success = True
    opcode_identification_status = "ok"
    semantic_compatibility_status = "ok"
    errors = []
    base_usage = {}
    raw_usage = {}
    modifier_usage = {"neg": 0, "this_or_next": 0}
    statements = []
    opcode_positions = []

    if start_idx >= n_tokens:
        errors.append(f"{prefix}missing declared statement count (EOF)")
        return {
            "next_idx": start_idx,
            "declared_count": 0,
            "parsed_count": 0,
            "structure_success": False,
            "opcode_identification_status": opcode_identification_status,
            "semantic_compatibility_status": semantic_compatibility_status,
            "errors": errors,
            "base_usage": base_usage,
            "raw_usage": raw_usage,
            "modifier_usage": modifier_usage,
            "statements": statements,
            "opcode_positions": opcode_positions,
        }

    try:
        declared_count = int(tokens[start_idx])
    except ValueError:
        errors.append(
            f"{prefix}invalid declared statement count token {tokens[start_idx]!r}"
        )
        return {
            "next_idx": start_idx,
            "declared_count": 0,
            "parsed_count": 0,
            "structure_success": False,
            "opcode_identification_status": opcode_identification_status,
            "semantic_compatibility_status": semantic_compatibility_status,
            "errors": errors,
            "base_usage": base_usage,
            "raw_usage": raw_usage,
            "modifier_usage": modifier_usage,
            "statements": statements,
            "opcode_positions": opcode_positions,
        }

    if declared_count < 0:
        errors.append(f"{prefix}illegal negative statement count {declared_count}")
        return {
            "next_idx": start_idx + 1,
            "declared_count": declared_count,
            "parsed_count": 0,
            "structure_success": False,
            "opcode_identification_status": opcode_identification_status,
            "semantic_compatibility_status": semantic_compatibility_status,
            "errors": errors,
            "base_usage": base_usage,
            "raw_usage": raw_usage,
            "modifier_usage": modifier_usage,
            "statements": statements,
            "opcode_positions": opcode_positions,
        }

    t = start_idx + 1
    statement_index = 0

    while (t < n_tokens) if consume_all_remaining else (statement_index < declared_count):
        if t >= n_tokens:
            errors.append(
                f"{prefix}truncated statement block "
                f"(declared {declared_count} statements, only {statement_index} available)"
            )
            structure_success = False
            break

        statement_index += 1
        opcode_token_idx = t

        try:
            opcode = int(tokens[t])
        except ValueError:
            errors.append(
                f"{prefix}statement {statement_index}: "
                f"invalid opcode token {tokens[t]!r} (expected integer opcode)"
            )
            structure_success = False
            break

        base_opcode, has_neg, has_this_or_next = extract_base_opcode(opcode)

        if opcode & MODIFIER_MASK:
            raw_usage[opcode] = raw_usage.get(opcode, 0) + 1
            base_usage[base_opcode] = base_usage.get(base_opcode, 0) + 1
            if has_neg:
                modifier_usage["neg"] += 1
            if has_this_or_next:
                modifier_usage["this_or_next"] += 1
        else:
            base_usage[base_opcode] = base_usage.get(base_opcode, 0) + 1

        stmt_detail = {
            "statement_index": statement_index,
            "token_index": opcode_token_idx,
            "raw_opcode": opcode,
            "base_opcode": base_opcode,
            "modifier_neg": has_neg,
            "modifier_this_or_next": has_this_or_next,
            "param_count": 0,
            "parameters": [],
        }
        if capture_statement_details:
            statements.append(stmt_detail)

        t += 1
        if t >= n_tokens:
            errors.append(
                f"{prefix}statement {statement_index}: "
                f"truncated statement after opcode {opcode} (missing parameter count)"
            )
            structure_success = False
            break

        try:
            param_count = int(tokens[t])
        except ValueError:
            errors.append(
                f"{prefix}statement {statement_index}: "
                f"invalid parameter count token {tokens[t]!r} after opcode {opcode}"
            )
            structure_success = False
            break

        if param_count < 0:
            errors.append(
                f"{prefix}statement {statement_index}: "
                f"illegal negative parameter count {param_count} for opcode {opcode}"
            )
            structure_success = False
            break

        if param_count > max_param_count:
            errors.append(
                f"{prefix}statement {statement_index}: "
                f"implausible parameter count {param_count} for opcode {opcode} "
                f"(max expected {max_param_count})"
            )
            structure_success = False
            break

        if t + 1 + param_count > n_tokens:
            errors.append(
                f"{prefix}statement {statement_index}: "
                f"truncated block for opcode {opcode} (claims {param_count} params, "
                f"only {n_tokens - t - 1} available)"
            )
            structure_success = False
            break

        stmt_detail["param_count"] = param_count
        stmt_detail["parameters"] = tokens[t + 1 : t + 1 + param_count]
        opcode_positions.append((statement_index - 1, opcode_token_idx, opcode, base_opcode))

        if known_opcodes is not None and base_opcode not in known_opcodes:
            errors.append(
                f"{prefix}statement {statement_index}: "
                f"unknown opcode {base_opcode} (raw {opcode})"
            )
            opcode_identification_status = "unknown_opcode"
            semantic_compatibility_status = "unknown"

        t += 1 + param_count

    if structure_success and declared_count != statement_index:
        errors.append(
            f"{prefix}declared statement count {declared_count} does not match "
            f"actual parsed statements {statement_index}"
        )
        structure_success = False

    return {
        "next_idx": t,
        "declared_count": declared_count,
        "parsed_count": statement_index,
        "structure_success": structure_success,
        "opcode_identification_status": opcode_identification_status,
        "semantic_compatibility_status": semantic_compatibility_status,
        "errors": errors,
        "base_usage": base_usage,
        "raw_usage": raw_usage,
        "modifier_usage": modifier_usage,
        "statements": statements,
        "opcode_positions": opcode_positions,
    }


def replace_token_spans(line, replacements):
    """
    Replace specific whitespace-delimited token indices in a raw line while
    preserving all original whitespace, double spaces, and line endings.

    Args:
        line: original line string (may include trailing \r\n or \n).
        replacements: dict mapping 0-based token_index -> replacement string.

    Returns:
        Modified line string.
    """
    if not replacements:
        return line

    spans = [(m.start(), m.end()) for m in _TOKEN_RE.finditer(line)]
    parts = []
    last_pos = 0
    for idx in sorted(replacements.keys()):
        if idx < 0 or idx >= len(spans):
            raise IndexError(
                f"Token index {idx} out of range (line has {len(spans)} tokens)"
            )
        start, end = spans[idx]
        parts.append(line[last_pos:start])
        parts.append(str(replacements[idx]))
        last_pos = end
    parts.append(line[last_pos:])
    return "".join(parts)


def read_lines_preserving_endings(filepath):
    """
    Read a text file preserving its exact line endings.

    Returns (lines, line_ending) where each element of lines retains its
    original line ending.
    """
    with open(filepath, "rb") as f:
        content = f.read()

    line_ending = "\r\n" if b"\r\n" in content else "\n"
    text = content.decode("utf-8")
    lines = text.splitlines(keepends=True)
    return lines, line_ending


def parse_scripts_txt_structured(filepath):
    """
    Parse scripts.txt into a structured dictionary suitable for conversion
    and verification while preserving original formatting and line endings.
    """
    lines, line_ending = read_lines_preserving_endings(filepath)
    if not lines:
        raise ValueError(f"scripts.txt is empty: {filepath}")

    i = 0
    if lines[i].strip().startswith("scriptsfile version"):
        i += 1

    script_count = int(lines[i].strip())
    i += 1

    scripts = []
    while i < len(lines):
        line = lines[i].rstrip("\r\n")
        if not line.strip():
            i += 1
            continue

        script_name = line.strip()
        name_line_idx = i
        i += 1

        if i >= len(lines):
            break
        body_line = lines[i].rstrip("\r\n")
        i += 1

        tokens = body_line.strip().split() if body_line.strip() else []
        declared_count = int(tokens[0]) if tokens else 0

        scripts.append({
            "name": script_name,
            "declared_count": declared_count,
            "tokens": tokens,
            "body_line": body_line,
            "start_line": name_line_idx,
        })

    return {
        "script_count": script_count,
        "scripts": scripts,
        "raw_lines": lines,
        "line_ending": line_ending,
    }


def extract_base_opcodes_from_parsed(parsed):
    """Extract all base opcodes (in occurrence order) from parsed scripts.txt."""
    used_base_opcodes = []
    for script in parsed["scripts"]:
        tokens = script["tokens"]
        if not tokens:
            continue
        token_idx = 1  # Skip declared_count at index 0
        stmt_idx = 0
        while token_idx < len(tokens) and stmt_idx < script["declared_count"]:
            raw_opcode = int(tokens[token_idx])
            base_opcode = raw_opcode & ~MODIFIER_MASK
            used_base_opcodes.append(base_opcode)
            if token_idx + 1 < len(tokens):
                param_count = int(tokens[token_idx + 1])
            else:
                param_count = 0
            token_idx += 2 + param_count
            stmt_idx += 1
    return used_base_opcodes


def reconstruct_scripts_txt(parsed, output_path):
    """
    Reconstruct scripts.txt from parsed data, preserving leading space on
    body lines and original line endings.
    """
    line_ending = parsed.get("line_ending", "\n")
    lines = [
        "scriptsfile version 1" + line_ending,
        str(parsed["script_count"]) + line_ending,
    ]
    for script in parsed["scripts"]:
        lines.append(script["name"] + line_ending)
        body = script["body_line"]
        if not body.startswith(" "):
            body = " " + body
        lines.append(body + line_ending)

    with open(output_path, "w", encoding="utf-8", newline="") as f:
        f.writelines(lines)
