#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Comprehensive tests for:
  * tools/opcode_common.py (AST evaluator, header path resolution, span replacement)
  * tools/scan_all_opcodes.py (all 11 bytecode TXT formats, non-chained lossless conversion, Check A/B)
  * tools/verify_checks.py (parameterized CLI)
"""

import json
import os
import sys
import tempfile

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from tools.opcode_common import (
    NEG_FLAG,
    THIS_OR_NEXT_FLAG,
    compute_sha256,
    evaluate_expression,
    parse_statement_block,
    replace_token_spans,
    resolve_header_operations_path,
)
from tools.scan_all_opcodes import (
    convert_txt_file,
    scan_txt_file,
    verify_converted_file,
)
from tools.verify_checks import main as verify_checks_main


def _write_temp(tmpdir, name, content):
    path = os.path.join(tmpdir, name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(content)
    return path


def test_opcode_common_evaluator_and_span_replacement():
    assert evaluate_expression("10 | neg", {"neg": NEG_FLAG}) == (10 | NEG_FLAG)
    assert evaluate_expression("this_or_next | 31", {"this_or_next": THIS_OR_NEXT_FLAG}) == (
        THIS_OR_NEXT_FLAG | 31
    )
    assert "ERROR" in evaluate_expression("__import__('os')", {})

    # Preserve double spaces, leading/trailing spaces, and CRLF byte-for-byte
    raw_line = " 0.100000  0.000000  1  715  1  715  \r\n"
    replaced = replace_token_spans(raw_line, {3: "716"})
    assert replaced == " 0.100000  0.000000  1  716  1  715  \r\n"


def test_resolve_header_operations_path_finds_1174_header():
    path = resolve_header_operations_path()
    assert os.path.exists(path)
    assert path.endswith("header_operations.py")


def test_parse_statement_block_embedded_vs_full():
    tokens = ["0.1", "0.0", "0.0", "1", "715", "1", "99", "1", "716", "0"]
    b1 = parse_statement_block(tokens, start_idx=3, consume_all_remaining=False)
    assert b1["structure_success"] is True
    assert b1["next_idx"] == 7
    assert b1["base_usage"] == {715: 1}

    b2 = parse_statement_block(tokens, start_idx=b1["next_idx"], consume_all_remaining=True)
    assert b2["structure_success"] is True
    assert b2["next_idx"] == 10
    assert b2["base_usage"] == {716: 1}


def test_all_11_txt_formats_scan_convert_and_verify():
    neg_715 = NEG_FLAG | 715
    both_716 = NEG_FLAG | THIS_OR_NEXT_FLAG | 716
    mappings = {713: 714, 715: 716, 716: 717}
    valid_target_opcodes = {1, 30, 31, 600, 714, 716, 717, 1120, 1985, 2060, 2133}

    samples = {
        "scripts.txt": (
            "scriptsfile version 1\r\n"
            "1\r\n"
            "test_script -1\r\n"
            f" 3 {neg_715} 1 715 {both_716} 1 716 2133 2 1 715 \r\n"
        ),
        "triggers.txt": (
            "triggersfile version 1\n"
            "1\n"
            "0.100000 0.000000 24.000000  1 715 1 0  1 716 1 715 \n"
        ),
        "simple_triggers.txt": (
            "simple_triggers_file version 1\n"
            "2\n"
            "-6.000000  0 \n"
            "1.000000  2 715 0 716 1 715 \n"
        ),
        "mission_templates.txt": (
            "missionsfile version 1\n"
            " 2\n"
            "mst_empty empty 0  -1\n"
            " \n"
            "\n"
            "0 1\n"
            "0.000000 0.000000 0.000000  1 715 0  1 716 0 \n"
            "\n"
            "mst_battle battle 2  -1\n"
            "Battle_desc \n"
            "\n"
            "2 0 4100 256 0 1 0  \n"
            "1 4100 256 0 1 0  \n"
            "1\n"
            "1.000000 0.000000 0.000000  0  1 713 0 \n"
        ),
        "menus.txt": (
            "menusfile version 1\n"
            " 2\n"
            "menu_a 0 Title_#1 none 1 715 0 2\n"
            " mno_opt1  1 716 0  Tutorial_#1:_Option  1 2060 1 0  .  mno_opt2  0  Option_#2  1 715 1 716  next_level \n"
            "menu_empty 0 Title_B none 0 0\n"
            "\n"
        ),
        # Test 1.011 dialogsfile version 1 (no NO_VOICEOVER, with literal '#' in text)
        "conversation.txt": (
            "dialogsfile version 1\n"
            "2\n"
            "dlga_start:close_window 4095 0  1 715 1 0 Hello_#1_world.  6  1 716 0 \n"
            "dlga_a:b 96 0  0 Bye.  6  0 \n"
        ),
        "presentations.txt": (
            "presentationsfile version 1\n"
            " 1\n"
            "prsnt_test 0 35 2\n"
            "-60.000000  1 715 0 \n"
            "-61.000000  1 716 0 \n"
        ),
        "tableau_materials.txt": (
            "1\n"
            "tab_test 0 sample_mat 512 512 0 0 0 0 2 1985 1 0 715 1 716 \n"
        ),
        "scene_props.txt": (
            "scene_propsfile version 1\n"
            " 2\n"
            "spr_none 0 0 mesh 0 0\n\n"
            "spr_trig 1 1 mesh bo_mesh 1\n"
            "-43.000000  1 716 1 715 \n"
        ),
        # Test 1.011 itemsfile version 2 (no faction list)
        "item_kinds1.txt": (
            "itemsfile version 2\n"
            "2\n"
            " itm_sword Sword Sword 1  sword 0  1 0 10 0 1.500000 100 0 0 0 0 0 0 0 0 0 0 0\n"
            "0\n\n"
            " itm_gun Gun Gun 1  gun 0  1 0 10 0 1.500000 100 0 0 0 0 0 0 0 0 0 0 0\n"
            "1\n"
            "-51.000000  2 600 1 1 715 1 716 \n"
        ),
        "map_icons.txt": (
            "map_icons_file version 1\n"
            "1\n"
            "player 0 player 0.150000 20 0.150000 0.173000 0.000000 1\n"
            "-50.000000  1 716 0 \n"
        ),
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        out_dir = os.path.join(tmpdir, "converted")
        for filename, content in samples.items():
            in_path = _write_temp(tmpdir, filename, content)
            out_path = os.path.join(out_dir, filename)

            scan_rep, _ = scan_txt_file(in_path)
            assert scan_rep["structure_success"] is True, f"Scan failed for {filename}: {scan_rep['errors']}"
            assert scan_rep["discovered_entries"] == scan_rep["declared_entries"], filename

            rec = convert_txt_file(in_path, mappings, out_path, verify_roundtrip=True)
            assert rec["roundtrip"]["matches_original"] is True, f"Roundtrip failed for {filename}"
            assert rec["total_token_changes"] > 0, f"Expected changes in {filename}"

            ver = verify_converted_file(out_path, rec, valid_target_opcodes)
            assert ver["check_A"]["status"] == "PASS", f"Check A failed for {filename}: {ver['check_A']}"
            assert ver["check_B"]["status"] == "PASS", f"Check B failed for {filename}: {ver['check_B']}"

            # Verify non-chained conversion & modifier preservation specifically on scripts.txt
            if filename == "scripts.txt":
                with open(out_path, "r", encoding="utf-8") as f:
                    out_text = f.read()
                assert str(NEG_FLAG | 716) in out_text
                assert str(NEG_FLAG | THIS_OR_NEXT_FLAG | 717) in out_text
                # Parameter values 715 and 716 must remain untouched
                assert "2133 2 1 715" in out_text


def test_warband_v2_conversation_and_v3_items():
    with tempfile.TemporaryDirectory() as tmpdir:
        conv_v2 = _write_temp(
            tmpdir,
            "conversation.txt",
            (
                "dialogsfile version 2\n"
                "1\n"
                "dlga_start:close_window 4095 0  1 715 0 Hello.  6  1 716 0 NO_VOICEOVER \n"
            ),
        )
        rep, _ = scan_txt_file(conv_v2)
        assert rep["structure_success"] is True, rep["errors"]
        assert rep["format_version"] == 2
        assert rep["base_usage"] == {"715": 1, "716": 1}

        items_v3 = _write_temp(
            tmpdir,
            "item_kinds1.txt",
            (
                "itemsfile version 3\n"
                "2\n"
                " itm_a A A 1  m 0  1 0 1 0 1.000000 100 0 0 0 0 0 0 0 0 0 0 0\n"
                " 0\n"
                "0\n\n"
                " itm_b B B 1  m 0  1 0 1 0 1.000000 100 0 0 0 0 0 0 0 0 0 0 0\n"
                " 2\n"
                " 14 15\n"
                "1\n"
                "-51.000000  1 715 0 \n"
            ),
        )
        rep_i, _ = scan_txt_file(items_v3)
        assert rep_i["structure_success"] is True, rep_i["errors"]
        assert rep_i["format_version"] == 3
        assert rep_i["base_usage"] == {"715": 1}


def test_verify_checks_parameterized_cli():
    with tempfile.TemporaryDirectory() as tmpdir:
        header_path = _write_temp(
            tmpdir,
            "header_operations.py",
            "neg = 0x80000000\nthis_or_next = 0x40000000\nassign = 2133\nop_new = 716\n",
        )
        orig_path = _write_temp(
            tmpdir,
            "orig_scripts.txt",
            "scriptsfile version 1\n1\nmy_script -1\n 2 715 0 2133 2 1 2 \n",
        )
        cand_path = _write_temp(
            tmpdir,
            "cand_scripts.txt",
            "scriptsfile version 1\n1\nmy_script -1\n 2 716 0 2133 2 1 2 \n",
        )
        orig_sha = compute_sha256(orig_path)
        report_path = _write_temp(
            tmpdir,
            "report.json",
            json.dumps(
                {
                    "input": {"path": orig_path, "sha256": orig_sha},
                    "changes": [
                        {
                            "script_name": "my_script -1",
                            "statement_index": 0,
                            "token_index": 1,
                            "old_raw": 715,
                            "old_base": 715,
                            "new_raw": 716,
                            "new_base": 716,
                            "modifiers": 0,
                        }
                    ],
                }
            ),
        )
        ver_dir = os.path.join(tmpdir, "ver_out")
        rc = verify_checks_main([
            "--candidate", cand_path,
            "--report", report_path,
            "--header", header_path,
            "--output-dir", ver_dir,
        ])
        assert rc == 0
        assert os.path.exists(os.path.join(ver_dir, "check_A.json"))
        assert os.path.exists(os.path.join(ver_dir, "check_B.json"))


if __name__ == "__main__":
    test_opcode_common_evaluator_and_span_replacement()
    test_resolve_header_operations_path_finds_1174_header()
    test_parse_statement_block_embedded_vs_full()
    test_all_11_txt_formats_scan_convert_and_verify()
    test_warband_v2_conversation_and_v3_items()
    test_verify_checks_parameterized_cli()
    print("All multi-TXT & common opcode tests passed!")
