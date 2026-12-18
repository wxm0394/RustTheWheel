#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for Route B full-module decompiler toolchain:
  * tools/decompile_common.py
  * tools/decompile_tier1.py
  * tools/decompile_tier2.py
  * tools/decompile_tier3.py
  * tools/decompile_rtw.py
"""

import ast
import os
import sys
import tempfile

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from tools.decompile_common import (
    NEG_FLAG,
    OP_NUM_VALUE_BITS,
    RTWSymbolTable,
    StatementBlockDecompiler,
    TAG_ANIMATION,
    TAG_LOCAL_VARIABLE,
    TAG_QUICK_STRING,
    TAG_REGISTER,
    TAG_STRING,
    TAG_VARIABLE,
    THIS_OR_NEXT_FLAG,
)
from tools.decompile_rtw import run_decompilation
from tools.decompile_tier2 import (
    pack_face_key,
    pack_item_stats,
    pack_troop_attributes,
    pack_troop_proficiencies,
    pack_troop_skills,
)


def _write(tmpdir, name, content):
    path = os.path.join(tmpdir, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def test_bit_packing_roundtrip_items_and_troops():
    # Item stats: verify overlapping hit_points (bits 40..55) & swing_damage (bits 50..59)
    # Real RTW itm_heavy_practice_sword values: hp=26624, swing=538, thrust=530, weight=6.25
    stats = pack_item_stats(
        weight_val=6.25,
        abundance_val=100,
        head_armor_val=12,
        body_armor_val=34,
        leg_armor_val=56,
        difficulty_val=7,
        hit_points_val=26624,
        speed_rating_val=94,
        missile_speed_val=0,
        weapon_length_val=128,
        max_ammo_val=0,
        thrust_damage_val=530,
        swing_damage_val=538,
    )
    assert ((stats >> 0) & 0xFF) == 12
    assert ((stats >> 8) & 0xFF) == 34
    assert ((stats >> 16) & 0xFF) == 56
    assert 0.25 * ((stats >> 24) & 0xFF) == 6.25
    assert ((stats >> 32) & 0xFF) == 7
    assert ((stats >> 40) & 0xFFFF) == 26624
    assert ((stats >> 50) & 0x3FF) == 538
    assert ((stats >> 60) & 0x3FF) == 530
    assert ((stats >> 70) & 0x3FF) == 128
    assert ((stats >> 80) & 0xFF) == 94
    assert ((stats >> 110) & 0xFF) == 100

    # Troop attributes, proficiencies, skills, reversed 4x64-bit face keys
    attr = pack_troop_attributes(12, 11, 10, 9, 25)
    assert (attr & 0xFF) == 12
    assert ((attr >> 8) & 0xFF) == 11
    assert ((attr >> 16) & 0xFF) == 10
    assert ((attr >> 24) & 0xFF) == 9
    assert ((attr >> 32) & 0xFF) == 25

    wp = pack_troop_proficiencies([100, 110, 120, 130, 140, 150, 160])
    for i, expected in enumerate([100, 110, 120, 130, 140, 150, 160]):
        assert ((wp >> (10 * i)) & 0x3FF) == expected

    skl = pack_troop_skills([274, 655360, 0, 1, 0, 0])
    assert (skl & 0xFFFFFFFF) == 274
    assert ((skl >> 32) & 0xFFFFFFFF) == 655360
    assert ((skl >> 96) & 0xFFFFFFFF) == 1

    fk = pack_face_key([6442450945, 3952873730080618203, 1947355, 0])
    assert ((fk >> 192) & 0xFFFFFFFFFFFFFFFF) == 6442450945
    assert ((fk >> 128) & 0xFFFFFFFFFFFFFFFF) == 3952873730080618203
    assert ((fk >> 64) & 0xFFFFFFFFFFFFFFFF) == 1947355
    assert (fk & 0xFFFFFFFFFFFFFFFF) == 0


def _build_synthetic_rtw_mod(mod_dir):
    """Create minimal valid 1.011 TXT files for all 24 RTW modules."""
    _write(mod_dir, "variables.txt", "g_my_flag\ng_counter\n")
    _write(mod_dir, "quick_strings.txt", "1\nqstr_Hello_World Hello_World\n")
    _write(mod_dir, "dialog_states.txt", "start\nclose_window\ncustom_state\n")
    _write(mod_dir, "actions.txt", "2\n stand 0 1\n  1.0 anim_human 0 10 0 0 0.0 0.0 0.0 0.0\n custom_rtw_anim 0 1\n  1.0 anim_human 0 10 0 0 0.0 0.0 0.0 0.0\n")
    _write(
        mod_dir,
        "strings.txt",
        "stringsfile version 1\n3\nstr_no_string NO_STRING!\nstr_dup_id First_Value\nstr_dup_id Second_Value\n",
    )
    _write(mod_dir, "skills.txt", "1\nskl_trade Trade 19 10 Trade_skill_desc.\n")
    _write(mod_dir, "music.txt", "2\nBells.ogg 272629888 272629888\nWind.ogg 268701696 268702720\n")
    _write(
        mod_dir,
        "meshes.txt",
        "1\nmesh_pic_test 0 pic_test 0.000000 0.000000 0.000000 0.000000 0.000000 0.000000 1.000000 1.000000 1.000000\n",
    )
    # soundsfile version 2 (1.011)
    _write(
        mod_dir,
        "sounds.txt",
        "soundsfile version 2\n2\n Drip.ogg 257\n Gun.ogg 144\n2\nsnd_drip 257 1 0\nsnd_gun 144 2 0 1\n",
    )
    _write(
        mod_dir,
        "factions.txt",
        (
            "factionsfile version 1\n2\n"
            "fac_no_faction No_Faction 0 11184810\n 0.900000 0.000000\n"
            "0 fac_outlaws Outlaws 33280 8947848\n -0.150000 0.500000\n0\n"
        ),
    )
    _write(mod_dir, "quests.txt", "questsfile version 1\n1\nqst_test Test_Quest 2 Quest_desc.\n")
    _write(
        mod_dir,
        "particle_systems.txt",
        (
            "particle_systemsfile version 1\n1\n"
            "psys_smoke 274 prtcl_smoke  100 0.5 0.3 1.0 10.0 0.0\n"
            "0.0 1.0 1.0 0.0\n1.0 1.0 1.0 1.0\n1.0 1.0 1.0 1.0\n1.0 1.0 1.0 1.0\n0.0 1.0 1.0 2.0\n"
            "1.0 1.0 1.0  0.0 0.0 1.0  0.5\n0.0 0.5\n"
        ),
    )
    _write(
        mod_dir,
        "scenes.txt",
        (
            "scenesfile version 1\n 1\n"
            "scn_town town 0 mesh_town bo_town -10.0 -10.0 10.0 10.0 -0.5 0x0\n"
            "  1 100000\n  1 0\n outer_terrain_plain\n"
        ),
    )
    _write(
        mod_dir,
        "map_icons.txt",
        "map_icons_file version 1\n1\nplayer 0 player 0.15 0 0.0 0.0 0.0 1\n-50.0  1 715 2 1 2\n",
    )
    # itemsfile version 2 (1.011)
    _write(
        mod_dir,
        "item_kinds1.txt",
        (
            "itemsfile version 2\n1\n"
            " itm_revolver Revolver Revolver 1  rev_mesh 0  16 0 500 0 2.500000 100 0 0 0 0 0 76 160 0 6 331 0\n"
            "1\n-51.0  1 716 2 1 2\n"
        ),
    )
    # troopsfile version 1 (1.011)
    inv_zeros = " ".join(["0 0"] + ["-1 0"] * 63)
    _write(
        mod_dir,
        "troops.txt",
        (
            "troopsfile version 1\n1\n"
            "trp_player Player Player 16 0 0 0 0 0\n"
            f"  {inv_zeros}\n"
            "  10 9 8 7 1\n"
            " 50 50 50 50 50 50 80\n"
            "0 0 0 0 0 0\n"
            "  1 2 3 4 0 0 0 0\n"
        ),
    )
    _write(
        mod_dir,
        "party_templates.txt",
        "partytemplatesfile version 1\n1\npt_bandits Bandits 2 0 1 7 0 5 10 0 -1 -1 -1 -1 -1\n",
    )
    _write(
        mod_dir,
        "parties.txt",
        (
            "partiesfile version 1\n1 1\n"
            " 1 0 0 p_main Main_Party 256 0 0 0 0 0 0 0 0 10.0 20.0 10.0 20.0 10.0 20.0 0.0 1 0 1 0 0\n"
            "0.000000\n"
        ),
    )
    _write(
        mod_dir,
        "scene_props.txt",
        "scene_propsfile version 1\n 1\nspr_barrel 0 0 barrel bo_barrel 1\n-43.0  1 713 2 1 2\n",
    )
    _write(
        mod_dir,
        "tableau_materials.txt",
        "1\ntab_test 0 sample 512 512 0 0 0 0 1 2133 2 72057594037927936 1\n",
    )
    _write(
        mod_dir,
        "presentations.txt",
        "presentationsfile version 1\n 1\nprsnt_ui 0 0 1\n-60.0  1 2133 2 72057594037927936 5\n",
    )
    # scripts.txt exercising: opcode 715->716, 716->717, neg|713->neg|714, $global, :local, @qstr, dup str_*, reg0
    reg0 = (TAG_REGISTER << OP_NUM_VALUE_BITS) | 0
    gvar0 = (TAG_VARIABLE << OP_NUM_VALUE_BITS) | 0
    lvar0 = (TAG_LOCAL_VARIABLE << OP_NUM_VALUE_BITS) | 0
    qstr0 = (TAG_QUICK_STRING << OP_NUM_VALUE_BITS) | 0
    str_dup = (TAG_STRING << OP_NUM_VALUE_BITS) | 2  # second occurrence of str_dup_id!
    anim0 = (TAG_ANIMATION << OP_NUM_VALUE_BITS) | 0  # stand
    neg_713 = NEG_FLAG | 713
    ton_715 = THIS_OR_NEXT_FLAG | 715
    _write(
        mod_dir,
        "scripts.txt",
        (
            "scriptsfile version 1\n1\n"
            "game_start -1\n"
            f" 6 2133 2 {lvar0} 42 2133 2 {gvar0} {reg0} {neg_713} 2 1 2 "
            f"{ton_715} 3 1 2 3 716 3 1 2 3 2320 2 1 {str_dup}\n"
        ),
    )
    _write(
        mod_dir,
        "mission_templates.txt",
        (
            "missionsfile version 1\n 1\n"
            "mst_fight fight 0 -1\nFight_desc\n\n"
            "1 0 16 0 0 1 0\n1\n"
            f"0.0 0.0 0.0  1 31 2 {qstr0} {anim0}  1 715 3 1 2 3\n"
        ),
    )
    _write(
        mod_dir,
        "menus.txt",
        (
            "menusfile version 1\n 1\n"
            "menu_start 0 Start_#1 none 0 1\n"
            " mno_go  0  Go_#1  1 716 3 1 2 3  .\n"
        ),
    )
    _write(
        mod_dir,
        "simple_triggers.txt",
        "simple_triggers_file version 1\n1\n1.0  1 715 3 1 2 3\n",
    )
    _write(
        mod_dir,
        "triggers.txt",
        "triggersfile version 1\n1\n1.0 0.0 0.0  1 713 2 1 2  1 716 3 1 2 3\n",
    )
    # dialogsfile version 1 (1.011)
    _write(
        mod_dir,
        "conversation.txt",
        "dialogsfile version 1\n1\ndlga_start:close_window 4095 0  1 713 2 1 2 Hello_#1!  1  1 715 3 1 2 3\n",
    )


def test_full_24_module_decompilation_pipeline():
    with tempfile.TemporaryDirectory() as tmpdir:
        mod_dir = os.path.join(tmpdir, "rtw_mod")
        out_dir = os.path.join(tmpdir, "decompiled")
        port_dir = os.path.join(tmpdir, "port")
        os.makedirs(mod_dir)

        _build_synthetic_rtw_mod(mod_dir)

        id_table = os.path.join(_PROJECT_ROOT, "docs", "opcode_identification_table.json")
        wb_ms_dir = os.path.join(_PROJECT_ROOT, "rtw_port")
        report = run_decompilation(
            mod_dir=mod_dir,
            output_dir=out_dir,
            tiers=(1, 2, 3),
            id_table_path=id_table if os.path.exists(id_table) else None,
            warband_ms_dir=wb_ms_dir if os.path.isdir(wb_ms_dir) else None,
            apply_to_port=port_dir,
        )
        assert report["all_ok"] is True
        assert report["modules_decompiled"] == 24
        # Every migrated opcode 713/715/716 across map_icons, items, scene_props, scripts, etc.
        assert report["bytecode_stats"]["opcodes_migrated"] >= 10

        # Inspect generated module_scripts.py to verify symbolic decoding + opcode migration + dup guard
        scripts_py = os.path.join(port_dir, "module_scripts.py")
        with open(scripts_py, "r", encoding="utf-8") as f:
            text = f.read()
        ast.parse(text)
        assert "':var_0'" in text
        assert "'$g_my_flag'" in text
        assert "reg0" in text
        assert "neg|position_is_behind_position" in text
        assert "this_or_next|position_transform_position_to_parent" in text
        assert "position_transform_position_to_local" in text
        # Duplicate string index 2 must NOT resolve to 'str_dup_id' (which is index 1)
        assert "(3 << op_num_value_bits | 2)" in text

        # Inspect module_dialogs.py (1.011 v1 -> Warband Module System)
        dialogs_py = os.path.join(port_dir, "module_dialogs.py")
        with open(dialogs_py, "r", encoding="utf-8") as f:
            dtext = f.read()
        assert "'start'" in dtext
        assert "'close_window'" in dtext
        assert "'Hello #1!'" in dtext
        assert "position_is_behind_position" in dtext
        assert "position_transform_position_to_parent" in dtext

        # Verify variables.txt was copied into port_dir
        assert os.path.exists(os.path.join(port_dir, "variables.txt"))


if __name__ == "__main__":
    test_bit_packing_roundtrip_items_and_troops()
    test_full_24_module_decompilation_pipeline()
    print("All Route B decompiler tests passed!")
