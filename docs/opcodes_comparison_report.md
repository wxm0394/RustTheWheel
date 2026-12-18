# Mount & Blade Opcode Comparison Report

This report compares opcode definitions between two `header_operations.py` files.

## Input Files
- **Old File:** [`native_1010/ModuleSystem/header_operations.py`](native_1010/ModuleSystem/header_operations.py)
  - SHA256: `14d1776fbda489c93b890bb5442a25267e34729c0fdaed245b1cb3bf01559f13`
- **New File:** [`rtw_port/header_operations.py`](rtw_port/header_operations.py)
  - SHA256: `534f6be2354fb27096f0d8d2ac19f0a99c21b23def45a2734f965dfd4e1941d2`

## Summary
- Total Opcodes (Old): 609
- Total Opcodes (New): 1063
- Opcodes Added: 458
- Opcodes Removed: 4
- Opcodes Changed: 3
- Opcodes Unchanged: 602
- Aliases (same value, different name in new): 4
- Unparseable Opcodes (Old): 0
- Unparseable Opcodes (New): 0

## Detailed Comparison

### Changed Opcodes
| Name | Old Value | New Value | Old Line | New Line | Old Raw Expression | New Raw Expression |
|---|---|---|---|---|---|---|
| position_transform_position_to_parent | 715 | 716 | 143 | 314 | `715` | `716` |
| position_is_behind_position | 713 | 714 | 141 | 311 | `713` | `714` |
| position_transform_position_to_local | 716 | 717 | 144 | 315 | `716` | `717` |

### Added Opcodes
| Name | Value | Line | Raw Expression |
|---|---|---|---|
| add_point_light_to_entity | 1961 | 1002 | `1961` |
| agent_is_routed | 1699 | 750 | `1699` |
| agent_ai_get_look_target | 2080 | 1119 | `2080` |
| team_set_bot_kill_count | 451 | 190 | `451` |
| agent_is_in_line_of_sight | 1826 | 916 | `1826` |
| set_container_overlay | 945 | 404 | `945` |
| player_get_kill_count | 433 | 178 | `433` |
| store_last_sound_channel | 615 | 297 | `615` |
| set_shader_param_float4 | 2402 | 1365 | `2402` |
| agent_set_visibility | 2096 | 1131 | `2096` |
| get_distance_between_positions_in_meters | 711 | 308 | `711` |
| agent_get_attack_action | 1763 | 837 | `1763` |
| create_in_game_button_overlay | 941 | 400 | `941` |
| profile_set_banner_id | 351 | 124 | `351` |
| troop_set_class | 1517 | 602 | `1517` |
| face_keys_get_hair | 2752 | 1410 | `2752` |
| position_get_distance_to_ground_level | 793 | 361 | `793` |
| multiplayer_get_my_troop | 412 | 157 | `412` |
| item_get_leg_armor | 2705 | 1383 | `2705` |
| team_set_faction | 457 | 196 | `457` |
| agent_set_ranged_damage_modifier | 2099 | 1134 | `2099` |
| prop_instance_get_scene_prop_kind | 1853 | 939 | `1853` |
| face_keys_get_beard | 2754 | 1412 | `2754` |
| scene_spawned_item_get_instance | 1833 | 926 | `1833` |
| multiplayer_send_int_to_server | 389 | 134 | `389` |
| game_get_reduce_campaign_ai | 424 | 169 | `424` |
| position_set_scale_z | 746 | 354 | `746` |
| position_set_scale_y | 745 | 353 | `745` |
| multiplayer_is_server | 417 | 162 | `417` |
| val_rshift | 2101 | 1137 | `2101` |
| cur_item_add_mesh | 1964 | 1018 | `1964` |
| mission_cam_set_animation | 2019 | 1068 | `2019` |
| multiplayer_send_4_int_to_server | 392 | 137 | `392` |
| set_shader_param_int | 2400 | 1363 | `2400` |
| server_get_changing_game_type_allowed | 476 | 212 | `476` |
| player_set_slot | 508 | 247 | `508` |
| agent_set_is_alarmed | 1807 | 896 | `1807` |
| item_get_max_ammo | 2710 | 1388 | `2710` |
| prop_instance_get_variation_id_2 | 1841 | 933 | `1841` |
| cast_ray | 1900 | 975 | `1900` |
| agent_set_attached_scene_prop_y | 1809 | 898 | `1809` |
| try_for_players | 17 | 29 | `17` |
| multiplayer_send_3_int_to_player | 397 | 142 | `397` |
| player_get_agent_id | 406 | 151 | `406` |
| str_is_empty | 2318 | 1297 | `2318` |
| agent_check_offer_from_agent | 1778 | 858 | `1778` |
| options_set_combat_speed | 269 | 119 | `269` |
| start_multiplayer_mission | 470 | 207 | `470` |
| item_get_difficulty | 2702 | 1380 | `2702` |
| team_set_bot_death_count | 453 | 192 | `453` |
| position_get_distance_to_terrain | 792 | 360 | `792` |
| server_get_anti_cheat | 499 | 235 | `499` |
| scene_prop_set_prune_time | 1819 | 909 | `1819` |
| party_set_note_available | 1097 | 470 | `1097` |
| ai_mesh_face_group_show_hide | 1805 | 893 | `1805` |
| set_conversation_speaker_troop | 2197 | 1233 | `2197` |
| position_has_line_of_sight_to_position | 707 | 306 | `707` |
| multiplayer_clear_scene | 416 | 161 | `416` |
| agent_set_look_target_agent | 1713 | 774 | `1713` |
| server_set_password | 484 | 220 | `484` |
| mission_cam_animate_to_screen_color | 2009 | 1057 | `2009` |
| agent_is_in_parried_animation | 1769 | 845 | `1769` |
| set_spawn_effector_scene_prop_kind | 426 | 171 | `426` |
| prop_instance_stop_all_particle_systems | 1887 | 968 | `1887` |
| mission_tpl_are_all_agents_spawned | 1943 | 995 | `1943` |
| scene_prop_fade_out | 1822 | 912 | `1822` |
| prop_instance_set_scale | 1854 | 940 | `1854` |
| multiplayer_send_2_int_to_server | 390 | 135 | `390` |
| item_get_thrust_damage | 2718 | 1396 | `2718` |
| prop_instance_set_material | 2617 | 1373 | `2617` |
| mission_set_duel_mode | 2006 | 1054 | `2006` |
| server_set_friendly_fire_damage_friend_ratio | 498 | 234 | `498` |
| agent_set_speed_modifier | 2093 | 1128 | `2093` |
| prop_instance_initialize_rotation_angles | 1866 | 949 | `1866` |
| player_get_value_of_original_items | 460 | 199 | `460` |
| agent_ai_set_can_crouch | 2083 | 1122 | `2083` |
| set_tooltip_text | 1130 | 510 | `1130` |
| player_set_death_count | 436 | 181 | `436` |
| show_item_details_with_modifier | 972 | 419 | `972` |
| agent_ai_set_aggressiveness | 1753 | 821 | `1753` |
| entry_point_set_position | 1781 | 863 | `1781` |
| agent_deliver_damage_to_agent_advanced | 1827 | 917 | `1827` |
| agent_set_defend_action | 1746 | 814 | `1746` |
| ban_player | 466 | 203 | `466` |
| is_zoom_disabled | 2222 | 1254 | `2222` |
| overlay_set_display | 947 | 406 | `947` |
| change_screen_options | 2058 | 1098 | `2058` |
| scene_set_day_time | 1266 | 541 | `1266` |
| play_sound_at_position | 599 | 290 | `599` |
| player_spawn_new_agent | 409 | 154 | `409` |
| remove_agent | 1755 | 824 | `1755` |
| party_get_helpfulness | 1646 | 691 | `1646` |
| scene_prop_fade_in | 1823 | 913 | `1823` |
| multiplayer_find_spawn_point | 425 | 170 | `425` |
| player_get_item_id | 422 | 167 | `422` |
| agent_set_horse_speed_factor | 1734 | 801 | `1734` |
| scene_prop_set_slot | 510 | 249 | `510` |
| get_startup_ambient_light | 2395 | 1360 | `2395` |
| multiplayer_send_string_to_server | 393 | 138 | `393` |
| scene_prop_get_hit_points | 1815 | 905 | `1815` |
| agent_get_time_elapsed_since_removed | 1760 | 832 | `1760` |
| item_has_property | 2723 | 1401 | `2723` |
| store_mission_timer_b_msec | 2366 | 1330 | `2366` |
| server_get_friendly_fire | 480 | 216 | `480` |
| agent_get_attached_scene_prop | 1756 | 826 | `1756` |
| prop_instance_get_variation_id | 1840 | 932 | `1840` |
| str_store_info_page_name_link | 2345 | 1317 | `2345` |
| prop_instance_get_current_deform_progress | 2615 | 1371 | `2615` |
| agent_add_relation_with_agent | 1803 | 890 | `1803` |
| agent_stop_running_away | 1752 | 820 | `1752` |
| player_set_gold | 408 | 153 | `408` |
| prop_instance_enable_physics | 1864 | 947 | `1864` |
| prop_instance_clear_attached_missiles | 1885 | 965 | `1885` |
| troop_set_face_keys | 2751 | 1409 | `2751` |
| prop_instance_refill_hit_points | 1870 | 950 | `1870` |
| item_get_missile_speed | 2709 | 1387 | `2709` |
| server_get_renaming_server_allowed | 475 | 211 | `475` |
| options_get_combat_speed | 268 | 118 | `268` |
| prop_instance_rotate_to_position | 1865 | 948 | `1865` |
| party_get_ignore_with_player_party | 1649 | 694 | `1649` |
| agent_get_speed | 1689 | 739 | `1689` |
| agent_set_group | 1766 | 841 | `1766` |
| face_keys_get_face_texture | 2756 | 1414 | `2756` |
| face_keys_set_age | 2763 | 1421 | `2763` |
| get_sq_distance_between_positions_in_meters | 713 | 310 | `713` |
| player_set_team_no | 403 | 148 | `403` |
| agent_get_item_slot | 1804 | 892 | `1804` |
| server_set_welcome_message | 492 | 228 | `492` |
| scene_prop_set_team | 1818 | 908 | `1818` |
| scene_prop_set_visibility | 1813 | 903 | `1813` |
| server_set_melee_friendly_fire | 494 | 230 | `494` |
| item_get_horse_speed | 2714 | 1392 | `2714` |
| set_startup_ambient_light | 2391 | 1355 | `2391` |
| agent_get_accuracy_modifier | 2066 | 1104 | `2066` |
| player_get_banner_id | 423 | 168 | `423` |
| scene_item_get_num_instances | 1830 | 923 | `1830` |
| agent_set_no_dynamics | 1762 | 835 | `1762` |
| kick_player | 465 | 202 | `465` |
| troop_set_plural_name | 1502 | 589 | `1502` |
| agent_set_attached_scene_prop | 1757 | 827 | `1757` |
| face_keys_get_skin_color | 2764 | 1422 | `2764` |
| class_set_name | 1837 | 929 | `1837` |
| team_set_score | 456 | 195 | `456` |
| player_add_spawn_item | 410 | 155 | `410` |
| get_level_boundary | 991 | 425 | `991` |
| create_listbox_overlay | 943 | 402 | `943` |
| face_keys_set_hair_texture | 2759 | 1417 | `2759` |
| add_info_page_note_from_dialog | 1091 | 494 | `1091` |
| set_spawn_effector_scene_prop_id | 427 | 172 | `427` |
| agent_force_rethink | 1732 | 799 | `1732` |
| set_postfx | 2386 | 1350 | `2386` |
| party_end_battle | 108 | 90 | `108` |
| agent_set_scripted_destination_no_attack | 1748 | 816 | `1748` |
| rebuild_shadow_map | 2393 | 1357 | `2393` |
| player_get_slot | 528 | 260 | `528` |
| party_set_ignore_with_player_party | 1648 | 693 | `1648` |
| multiplayer_get_my_gold | 414 | 159 | `414` |
| scene_prop_slot_eq | 550 | 275 | `550` |
| send_message_to_url | 380 | 130 | `380` |
| item_get_speed_rating | 2708 | 1386 | `2708` |
| server_set_ghost_mode | 488 | 224 | `488` |
| agent_set_invulnerable_shield | 1725 | 789 | `1725` |
| prop_instance_add_particle_system | 1886 | 967 | `1886` |
| server_get_add_to_game_servers_list | 485 | 221 | `485` |
| cur_agent_set_banner_tableau_material | 1986 | 1027 | `1986` |
| scene_prop_slot_ge | 570 | 288 | `570` |
| prop_instance_get_current_deform_frame | 2616 | 1372 | `2616` |
| tutorial_message_set_center_justify | 1125 | 507 | `1125` |
| str_encode_url | 2355 | 1324 | `2355` |
| spawn_item_without_refill | 1976 | 1015 | `1976` |
| player_control_agent | 421 | 166 | `421` |
| troop_add_merchandise_with_faction | 1513 | 599 | `1513` |
| overlay_set_tooltip | 950 | 410 | `950` |
| store_acos | 2141 | 1200 | `2141` |
| prop_instance_dynamics_set_omega | 1873 | 954 | `1873` |
| item_get_abundance | 2717 | 1395 | `2717` |
| item_get_head_armor | 2703 | 1381 | `2703` |
| agent_start_running_away | 1751 | 819 | `1751` |
| set_conversation_speaker_agent | 2198 | 1235 | `2198` |
| store_atan | 2142 | 1201 | `2142` |
| agent_set_max_hit_points | 2090 | 1124 | `2090` |
| replace_scene_items_with_scene_props | 1891 | 973 | `1891` |
| mission_cam_get_aperture | 2013 | 1062 | `2013` |
| team_get_slot | 529 | 261 | `529` |
| close_item_details | 971 | 418 | `971` |
| faction_set_note_available | 1096 | 469 | `1096` |
| item_get_horse_scale | 2713 | 1391 | `2713` |
| agent_set_damage_modifier | 2091 | 1126 | `2091` |
| team_slot_ge | 569 | 287 | `569` |
| troop_set_note_available | 1095 | 468 | `1095` |
| prop_instance_dynamics_set_properties | 1871 | 952 | `1871` |
| agent_get_use_speed_modifier | 2069 | 1107 | `2069` |
| get_sq_distance_between_positions | 712 | 309 | `712` |
| face_keys_set_hair_color | 2761 | 1419 | `2761` |
| item_get_weapon_length | 2707 | 1385 | `2707` |
| scene_prop_get_visibility | 1812 | 902 | `1812` |
| scene_prop_enable_after_time | 1800 | 886 | `1800` |
| agent_get_bone_position | 2076 | 1115 | `2076` |
| player_get_is_muted | 439 | 184 | `439` |
| scene_prop_set_cur_hit_points | 1820 | 910 | `1820` |
| position_set_scale_x | 744 | 352 | `744` |
| set_startup_ground_ambient_light | 2392 | 1356 | `2392` |
| team_set_slot | 509 | 248 | `509` |
| face_keys_set_hair | 2753 | 1411 | `2753` |
| player_set_troop_id | 405 | 150 | `405` |
| team_get_bot_death_count | 452 | 191 | `452` |
| overlay_set_additional_render_height | 952 | 412 | `952` |
| server_get_friendly_fire_damage_self_ratio | 495 | 231 | `495` |
| player_get_team_no | 402 | 147 | `402` |
| mission_cam_set_screen_color | 2008 | 1056 | `2008` |
| get_angle_between_positions | 705 | 305 | `705` |
| party_set_courage | 1607 | 647 | `1607` |
| scene_prop_get_team | 1817 | 907 | `1817` |
| prop_instance_deform_in_range | 2611 | 1369 | `2611` |
| str_store_class_name | 2346 | 1318 | `2346` |
| store_mission_timer_c_msec | 2367 | 1331 | `2367` |
| multiplayer_send_2_int_to_player | 396 | 141 | `396` |
| mission_cam_animate_to_aperture | 2015 | 1064 | `2015` |
| player_get_death_count | 435 | 180 | `435` |
| replace_prop_instance | 1889 | 971 | `1889` |
| store_trigger_param_3 | 2073 | 1112 | `2073` |
| prop_instance_stop_sound | 1882 | 963 | `1882` |
| tutorial_message_set_size | 1124 | 506 | `1124` |
| team_slot_eq | 549 | 274 | `549` |
| troop_set_name | 1501 | 588 | `1501` |
| player_slot_eq | 548 | 273 | `548` |
| item_get_thrust_damage_type | 2719 | 1397 | `2719` |
| server_get_combat_speed | 478 | 214 | `478` |
| entry_point_is_auto_generated | 1782 | 864 | `1782` |
| options_set_campaign_ai | 267 | 117 | `267` |
| create_number_box_overlay | 942 | 401 | `942` |
| scene_prop_has_agent_on_it | 1801 | 887 | `1801` |
| agent_is_alarmed | 1806 | 895 | `1806` |
| item_get_horse_charge_damage | 2722 | 1400 | `2722` |
| agent_get_ammo_for_slot | 1825 | 915 | `1825` |
| team_get_score | 455 | 194 | `455` |
| multiplayer_send_message_to_server | 388 | 133 | `388` |
| create_combo_label_overlay | 948 | 407 | `948` |
| face_keys_set_skin_color | 2765 | 1423 | `2765` |
| spawn_scene_prop | 1974 | 1011 | `1974` |
| tutorial_message_set_background | 1126 | 508 | `1126` |
| position_rotate_z_floating | 734 | 342 | `734` |
| server_get_friendly_fire_damage_friend_ratio | 497 | 233 | `497` |
| position_rotate_x_floating | 738 | 340 | `738` |
| face_keys_get_hair_color | 2760 | 1418 | `2760` |
| scene_spawned_item_get_num_instances | 1832 | 925 | `1832` |
| player_is_admin | 430 | 175 | `430` |
| agent_is_non_player | 1707 | 763 | `1707` |
| add_info_page_note_tableau_mesh | 1090 | 489 | `1090` |
| agent_set_division | 1783 | 866 | `1783` |
| agent_get_damage_modifier | 2065 | 1103 | `2065` |
| agent_ai_get_behavior_target | 2082 | 1121 | `2082` |
| agent_set_wielded_item | 1747 | 815 | `1747` |
| prop_instance_deform_to_time | 2610 | 1368 | `2610` |
| allow_ironman | 988 | 423 | `988` |
| item_get_body_armor | 2704 | 1382 | `2704` |
| agent_set_kick_allowed | 1754 | 822 | `1754` |
| agent_equip_item | 1779 | 860 | `1779` |
| mission_cam_set_aperture | 2014 | 1063 | `2014` |
| is_trial_version | 250 | 107 | `250` |
| quest_set_note_available | 1098 | 471 | `1098` |
| prop_instance_dynamics_set_velocity | 1872 | 953 | `1872` |
| options_get_damage_to_friends | 262 | 112 | `262` |
| prop_instance_is_animating | 1862 | 945 | `1862` |
| options_set_damage_to_friends | 263 | 113 | `263` |
| agent_get_animation | 1768 | 844 | `1768` |
| store_zoom_amount | 2220 | 1252 | `2220` |
| prop_instance_intersects_with_prop_instance | 1880 | 959 | `1880` |
| prop_instance_receive_damage | 1877 | 957 | `1877` |
| show_item_details | 970 | 417 | `970` |
| agent_get_action_dir | 1767 | 843 | `1767` |
| multiplayer_set_my_troop | 413 | 158 | `413` |
| troop_get_class | 1516 | 601 | `1516` |
| set_shader_param_float | 2401 | 1364 | `2401` |
| options_get_damage_to_player | 260 | 110 | `260` |
| get_operation_set_version | 55 | 59 | `55` |
| item_get_weight | 2700 | 1378 | `2700` |
| multiplayer_get_my_team | 411 | 156 | `411` |
| server_set_friendly_fire | 481 | 217 | `481` |
| player_is_busy_with_menus | 438 | 183 | `438` |
| agent_set_accuracy_modifier | 2092 | 1127 | `2092` |
| is_camera_in_first_person | 61 | 65 | `61` |
| position_rotate_y_floating | 739 | 341 | `739` |
| troop_set_face_key_from_current_profile | 1503 | 590 | `1503` |
| overlay_set_material | 956 | 413 | `956` |
| face_keys_set_morph_key | 2767 | 1425 | `2767` |
| mission_cam_animate_to_position_and_aperture | 2016 | 1065 | `2016` |
| prop_instance_is_valid | 1838 | 931 | `1838` |
| agent_get_group | 1765 | 840 | `1765` |
| agent_clear_relations_with_agents | 1802 | 889 | `1802` |
| player_set_is_admin | 429 | 174 | `429` |
| multiplayer_send_message_to_player | 394 | 139 | `394` |
| get_max_players | 400 | 145 | `400` |
| agent_set_look_target_position | 1744 | 812 | `1744` |
| agent_set_ammo | 1776 | 855 | `1776` |
| tutorial_message_set_position | 1123 | 505 | `1123` |
| str_store_player_face_keys | 2747 | 1406 | `2747` |
| clear_omitted_keys | 78 | 76 | `78` |
| item_has_faction | 2726 | 1404 | `2726` |
| party_get_ai_initiative | 1638 | 683 | `1638` |
| str_store_troop_face_keys | 2750 | 1408 | `2750` |
| str_store_info_page_name | 2337 | 1311 | `2337` |
| item_get_swing_damage | 2720 | 1398 | `2720` |
| agent_get_number_of_enemies_following | 1761 | 833 | `1761` |
| agent_get_player_id | 1724 | 788 | `1724` |
| agent_ai_get_move_target | 2081 | 1120 | `2081` |
| prop_instance_dynamics_apply_impulse | 1874 | 955 | `1874` |
| agent_get_division | 1773 | 851 | `1773` |
| server_get_melee_friendly_fire | 493 | 229 | `493` |
| position_get_rotation_around_x | 742 | 349 | `742` |
| is_presentation_active | 903 | 366 | `903` |
| profile_get_banner_id | 350 | 123 | `350` |
| item_has_capability | 2724 | 1402 | `2724` |
| store_trigger_param | 2070 | 1109 | `2070` |
| add_missile | 1829 | 921 | `1829` |
| close_order_menu | 1789 | 881 | `1789` |
| server_get_control_block_dir | 482 | 218 | `482` |
| options_set_damage_to_player | 261 | 111 | `261` |
| item_get_swing_damage_type | 2721 | 1399 | `2721` |
| party_set_helpfulness | 1647 | 692 | `1647` |
| show_object_details_overlay | 960 | 415 | `960` |
| item_get_hit_points | 2706 | 1384 | `2706` |
| get_achievement_stat | 370 | 126 | `370` |
| face_keys_set_face_texture | 2757 | 1415 | `2757` |
| agent_set_reload_speed_modifier | 2094 | 1129 | `2094` |
| server_get_max_num_players | 490 | 226 | `490` |
| agent_ai_get_num_cached_enemies | 2670 | 1375 | `2670` |
| player_item_slot_is_picked_up | 461 | 200 | `461` |
| troop_set_age | 1555 | 632 | `1555` |
| prop_instance_stop_animating | 1861 | 944 | `1861` |
| agent_fade_out | 1749 | 817 | `1749` |
| server_set_friendly_fire_damage_self_ratio | 496 | 232 | `496` |
| options_set_combat_ai | 265 | 115 | `265` |
| team_get_kill_count | 454 | 193 | `454` |
| scene_prop_set_hit_points | 1814 | 904 | `1814` |
| player_get_troop_id | 404 | 149 | `404` |
| add_info_page_note_from_sreg | 1092 | 499 | `1092` |
| player_get_score | 431 | 176 | `431` |
| display_debug_message | 1104 | 480 | `1104` |
| server_add_message_to_log | 473 | 209 | `473` |
| options_get_combat_ai | 264 | 114 | `264` |
| team_get_faction | 458 | 197 | `458` |
| agent_ai_set_interact_with_player | 2077 | 1117 | `2077` |
| server_get_ghost_mode | 487 | 223 | `487` |
| prop_instance_deform_in_cycle_loop | 2612 | 1370 | `2612` |
| agent_set_attached_scene_prop_z | 1759 | 830 | `1759` |
| agent_refill_wielded_shield_hit_points | 1692 | 743 | `1692` |
| multiplayer_send_string_to_player | 399 | 144 | `399` |
| player_set_kill_count | 434 | 179 | `434` |
| party_set_marshall | 1604 | 644 | `1604` |
| try_for_prop_instances | 16 | 28 | `16` |
| agent_get_crouch_mode | 2097 | 1132 | `2097` |
| item_get_accuracy | 2711 | 1389 | `2711` |
| face_keys_get_hair_texture | 2758 | 1416 | `2758` |
| party_set_extra_icon | 1682 | 736 | `1682` |
| player_get_ping | 437 | 182 | `437` |
| player_set_is_muted | 440 | 185 | `440` |
| server_set_max_num_players | 491 | 227 | `491` |
| set_cheer_at_no_enemy | 2379 | 1341 | `2379` |
| player_is_active | 401 | 146 | `401` |
| agent_ai_get_cached_enemy | 2671 | 1376 | `2671` |
| store_mission_timer_a_msec | 2365 | 1329 | `2365` |
| set_achievement_stat | 371 | 127 | `371` |
| prop_instance_play_sound | 1881 | 962 | `1881` |
| set_encountered_party | 2205 | 1245 | `2205` |
| position_get_screen_projection | 750 | 356 | `750` |
| party_set_aggressiveness | 1606 | 646 | `1606` |
| agent_unequip_item | 1774 | 852 | `1774` |
| face_keys_get_morph_key | 2766 | 1424 | `2766` |
| set_physics_delta_time | 58 | 61 | `58` |
| change_screen_controls | 2057 | 1097 | `2057` |
| multiplayer_get_my_player | 415 | 160 | `415` |
| scene_item_get_instance | 1831 | 924 | `1831` |
| agent_set_crouch_mode | 2098 | 1133 | `2098` |
| server_set_combat_speed | 479 | 215 | `479` |
| player_get_unique_id | 441 | 186 | `441` |
| val_lshift | 2100 | 1136 | `2100` |
| create_simple_text_box_overlay | 919 | 376 | `919` |
| server_set_anti_cheat | 477 | 236 | `477` |
| agent_set_attached_scene_prop_x | 1758 | 828 | `1758` |
| set_skybox | 2389 | 1353 | `2389` |
| multiplayer_send_4_int_to_player | 398 | 143 | `398` |
| server_set_control_block_dir | 483 | 219 | `483` |
| mouse_get_world_projection | 751 | 357 | `751` |
| get_startup_sun_light | 2394 | 1359 | `2394` |
| agent_get_reload_speed_modifier | 2068 | 1106 | `2068` |
| store_asin | 2140 | 1199 | `2140` |
| save_ban_info_of_player | 467 | 204 | `467` |
| player_get_gender | 442 | 187 | `442` |
| get_startup_ground_ambient_light | 2396 | 1361 | `2396` |
| ban_player_using_saved_ban_info | 468 | 205 | `468` |
| finish_party_battle_mode | 1019 | 451 | `1019` |
| agent_set_use_speed_modifier | 2095 | 1130 | `2095` |
| server_set_name | 489 | 225 | `489` |
| set_river_shader_to_mud | 2387 | 1351 | `2387` |
| stop_sound_channel | 616 | 298 | `616` |
| str_store_server_name | 2352 | 1321 | `2352` |
| str_store_welcome_message | 2353 | 1322 | `2353` |
| multiplayer_make_everyone_enemy | 420 | 165 | `420` |
| options_set_battle_size | 271 | 121 | `271` |
| face_keys_set_beard | 2755 | 1413 | `2755` |
| item_get_value | 2701 | 1379 | `2701` |
| multiplayer_send_int_to_player | 395 | 140 | `395` |
| player_save_picked_up_items_for_next_spawn | 459 | 198 | `459` |
| agent_is_in_special_mode | 1693 | 744 | `1693` |
| player_slot_ge | 568 | 286 | `568` |
| overlay_set_container_overlay | 951 | 411 | `951` |
| player_set_score | 432 | 177 | `432` |
| position_get_rotation_around_y | 743 | 350 | `743` |
| store_atan2 | 2143 | 1202 | `2143` |
| agent_set_no_death_knock_down_only | 1733 | 800 | `1733` |
| set_shader_param_float4x4 | 2403 | 1366 | `2403` |
| scene_prop_get_max_hit_points | 1816 | 906 | `1816` |
| server_set_add_to_game_servers_list | 486 | 222 | `486` |
| show_troop_details | 2388 | 1352 | `2388` |
| unlock_achievement | 372 | 128 | `372` |
| create_mesh_overlay_with_item_id | 944 | 403 | `944` |
| agent_set_attack_action | 1745 | 813 | `1745` |
| team_get_bot_kill_count | 450 | 189 | `450` |
| agent_add_offer_with_timeout | 1777 | 857 | `1777` |
| str_store_server_password | 2351 | 1320 | `2351` |
| agent_stop_sound | 1808 | 897 | `1808` |
| options_get_campaign_ai | 266 | 116 | `266` |
| particle_system_burst_no_sync | 1975 | 1013 | `1975` |
| overlay_get_position | 946 | 405 | `946` |
| set_startup_sun_light | 2390 | 1354 | `2390` |
| scene_prop_get_slot | 530 | 262 | `530` |
| team_get_gap_distance | 1828 | 919 | `1828` |
| player_set_face_keys | 2748 | 1407 | `2748` |
| face_keys_get_age | 2762 | 1420 | `2762` |
| set_zoom_amount | 2221 | 1253 | `2221` |
| game_in_multiplayer_mode | 419 | 164 | `419` |
| set_camera_in_first_person | 62 | 66 | `62` |
| game_key_get_mapped_key_name | 65 | 68 | `65` |
| prop_instance_get_animation_target_position | 1863 | 946 | `1863` |
| multiplayer_is_dedicated_server | 418 | 163 | `418` |
| agent_get_speed_modifier | 2067 | 1105 | `2067` |
| auto_save | 985 | 422 | `985` |
| item_has_modifier | 2725 | 1403 | `2725` |
| multiplayer_send_3_int_to_server | 391 | 136 | `391` |
| str_store_player_username | 2350 | 1319 | `2350` |
| overlay_obtain_focus | 949 | 408 | `949` |
| auto_set_meta_mission_at_end_commited | 1305 | 569 | `1305` |
| omit_key_once | 77 | 75 | `77` |
| player_get_gold | 407 | 152 | `407` |
| is_edit_mode_enabled | 255 | 108 | `255` |
| agent_get_item_cur_ammo | 1977 | 1016 | `1977` |
| cur_item_set_material | 1978 | 1019 | `1978` |
| agent_get_defend_action | 1764 | 838 | `1764` |
| faction_get_color | 1277 | 546 | `1277` |
| agent_is_active | 1712 | 765 | `1712` |
| item_get_shield_height | 2712 | 1390 | `2712` |
| options_get_battle_size | 270 | 120 | `270` |
| item_get_food_quality | 2716 | 1394 | `2716` |
| scene_allows_mounted_units | 1834 | 927 | `1834` |
| store_faction_of_troop | 2173 | 1225 | `2173` |
| get_sq_distance_between_position_heights | 715 | 312 | `715` |
| item_get_horse_maneuver | 2715 | 1393 | `2715` |

### Removed Opcodes
| Name | Value | Line | Raw Expression |
|---|---|---|---|
| mission_cam_animate_to_position_and_aparture | 2016 | 657 | `2016` |
| mission_cam_set_aparture | 2014 | 655 | `2014` |
| mission_cam_get_aparture | 2013 | 654 | `2013` |
| mission_cam_animate_to_aparture | 2015 | 656 | `2015` |

### Aliases (Same Value, Different Name in New Version)
| Value | Names |
|---|---|
| 3 | end_try, try_end |
| 5 | else_try, else_try_begin |
| 1120 | dialog_box, tutorial_box |
| 2173 | store_faction_of_troop, store_troop_faction |

## List Groupings Comparison

These are variables assigned to lists, often used for grouping related opcodes or flags.

### `can_fail_operations`
- Status: Changed
  - Old Members: `[ge, eq, gt, is_between, entering_town, map_free, encountered_party_is_attacker, conversation_screen_is_active, in_meta_mission, troop_is_hero, troop_is_wounded, key_is_down, key_clicked, game_key_is_down, game_key_clicked, hero_can_join, hero_can_join_as_prisoner, party_can_join, party_can_join_as_prisoner, troops_can_join, troops_can_join_as_prisoner, main_party_has_troop, party_is_in_town, party_is_in_any_town, party_is_active, player_has_item, troop_has_item_equipped, troop_is_mounted, troop_is_guarantee_ranged, troop_is_guarantee_horse, check_quest_active, check_quest_finished, check_quest_succeeded, check_quest_failed, check_quest_concluded, troop_slot_eq, party_slot_eq, faction_slot_eq, scene_slot_eq, party_template_slot_eq, agent_slot_eq, quest_slot_eq, troop_slot_ge, party_slot_ge, faction_slot_ge, scene_slot_ge, party_template_slot_ge, agent_slot_ge, quest_slot_ge, position_is_behind_position, all_enemies_defeated, race_completed_by_player, num_active_teams_le, main_hero_fallen, lt, neq, le, teams_are_enemies, agent_is_alive, agent_is_wounded, agent_is_human, agent_is_ally, agent_is_defender, class_is_listening_order, agent_has_item_equipped, map_get_land_position_around_position, map_get_water_position_around_position, is_currently_night]` (Line: 1062)
  - New Members: `[ge, eq, gt, is_between, entering_town, map_free, encountered_party_is_attacker, conversation_screen_is_active, in_meta_mission, troop_is_hero, troop_is_wounded, key_is_down, key_clicked, game_key_is_down, game_key_clicked, hero_can_join, hero_can_join_as_prisoner, party_can_join, party_can_join_as_prisoner, troops_can_join, troops_can_join_as_prisoner, party_can_join_party, main_party_has_troop, party_is_in_town, party_is_in_any_town, party_is_active, player_has_item, troop_has_item_equipped, troop_is_mounted, troop_is_guarantee_ranged, troop_is_guarantee_horse, player_is_active, multiplayer_is_server, multiplayer_is_dedicated_server, game_in_multiplayer_mode, player_is_admin, player_is_busy_with_menus, player_item_slot_is_picked_up, check_quest_active, check_quest_finished, check_quest_succeeded, check_quest_failed, check_quest_concluded, is_trial_version, is_edit_mode_enabled, troop_slot_eq, party_slot_eq, faction_slot_eq, scene_slot_eq, party_template_slot_eq, agent_slot_eq, quest_slot_eq, item_slot_eq, player_slot_eq, team_slot_eq, scene_prop_slot_eq, troop_slot_ge, party_slot_ge, faction_slot_ge, scene_slot_ge, party_template_slot_ge, agent_slot_ge, quest_slot_ge, item_slot_ge, player_slot_ge, team_slot_ge, scene_prop_slot_ge, position_has_line_of_sight_to_position, position_is_behind_position, is_presentation_active, all_enemies_defeated, race_completed_by_player, num_active_teams_le, main_hero_fallen, lt, neq, le, teams_are_enemies, agent_is_alive, agent_is_wounded, agent_is_human, agent_is_ally, agent_is_non_player, agent_is_defender, agent_is_active, agent_is_routed, agent_is_in_special_mode, agent_is_in_parried_animation, class_is_listening_order, agent_check_offer_from_agent, entry_point_is_auto_generated, scene_prop_has_agent_on_it, agent_is_alarmed, agent_is_in_line_of_sight, scene_prop_get_instance, scene_item_get_instance, scene_allows_mounted_units, prop_instance_is_valid, cast_ray, prop_instance_intersects_with_prop_instance, agent_has_item_equipped, map_get_land_position_around_position, map_get_water_position_around_position, mission_tpl_are_all_agents_spawned, is_zoom_disabled, is_currently_night, store_random_party_of_template, str_is_empty, item_has_property, item_has_capability, item_has_modifier, item_has_faction]` (Line: 1789)

### `global_lhs_operations`
- Status: Changed
  - Old Members: `[val_add, val_sub, val_mul, val_div, val_max, val_min, val_mod]` (Line: 1053)
  - New Members: `[val_lshift, val_rshift, val_add, val_sub, val_mul, val_div, val_max, val_min, val_mod]` (Line: 1778)

### `lhs_operations`
- Status: Changed
  - Old Members: `[try_for_range, try_for_range_backwards, try_for_parties, try_for_agents, store_script_param_1, store_script_param_2, store_script_param, store_repeat_object, get_global_cloud_amount, get_global_haze_amount, troop_get_slot, party_get_slot, faction_get_slot, scene_get_slot, party_template_get_slot, agent_get_slot, quest_get_slot, item_get_slot, get_distance_between_positions, position_get_x, position_get_y, position_get_z, position_get_scale_x, position_get_scale_y, position_get_scale_z, position_get_rotation_around_z, position_normalize_origin, create_text_overlay, create_mesh_overlay, create_button_overlay, create_image_button_overlay, create_slider_overlay, create_progress_overlay, create_combo_button_overlay, create_text_box_overlay, create_check_box_overlay, create_image_button_overlay_with_tableau_material, create_mesh_overlay_with_tableau_material, get_average_game_difficulty, troop_get_type, troop_get_xp, troop_inventory_slot_get_item_amount, troop_get_inventory_capacity, troop_get_inventory_slot, troop_get_inventory_slot_modifier, troop_get_upgrade_troop, item_get_type, party_get_num_companions, party_get_num_prisoners, party_get_current_terrain, party_get_template_id, party_count_members_of_type, party_count_companions_of_type, party_count_prisoners_of_type, party_get_free_companions_capacity, party_get_free_prisoners_capacity, party_get_num_companion_stacks, party_get_num_prisoner_stacks, party_stack_get_troop_id, party_stack_get_size, party_stack_get_num_wounded, party_stack_get_troop_dna, party_prisoner_stack_get_troop_id, party_prisoner_stack_get_size, party_get_cur_town, party_get_morale, party_get_battle_opponent, party_get_icon, party_get_skill_level, get_battle_advantage, party_get_attached_to, party_get_num_attached_parties, party_get_attached_party_with_rank, get_player_agent_no, get_player_agent_kill_count, get_player_agent_own_troop_kill_count, agent_get_position, agent_get_horse, agent_get_rider, agent_get_party_id, agent_get_entry_no, agent_get_troop_id, agent_get_item_id, store_agent_hit_points, agent_get_kill_count, agent_get_wielded_item, agent_get_ammo, agent_get_simple_behavior, agent_get_combat_state, agent_get_team, agent_get_class, team_get_hold_fire_order, team_get_movement_order, team_get_riding_order, team_get_weapon_usage_order, team_get_leader, scene_prop_get_num_instances, scene_prop_get_instance, store_trigger_param_1, store_trigger_param_2, store_mod, store_add, store_sub, store_mul, store_div, store_sqrt, store_pow, assign, store_random, store_random_in_range, store_troop_gold, store_num_free_stacks, store_num_free_prisoner_stacks, store_party_size, store_party_size_wo_prisoners, store_troop_kind_count, store_num_regular_prisoners, store_troop_count_companions, store_troop_count_prisoners, store_item_kind_count, store_free_inventory_capacity, store_skill_level, store_character_level, store_attribute_level, store_troop_faction, store_troop_health, store_proficiency_level, store_relation, store_conversation_agent, store_conversation_troop, store_partner_faction, store_encountered_party, store_encountered_party2, store_faction_of_party, store_current_scene, store_item_value, store_troop_value, store_partner_quest, store_random_quest_in_range, store_random_troop_to_raise, store_random_troop_to_capture, store_random_party_in_range, store01_random_parties_in_range, store_random_horse, store_random_equipment, store_random_armor, store_quest_number, store_quest_item, store_quest_troop, store_current_hours, store_time_of_day, store_current_day, store_distance_to_party_from_party, get_party_ai_behavior, get_party_ai_object, get_party_ai_current_behavior, get_party_ai_current_object, store_num_parties_created, store_num_parties_destroyed, store_num_parties_destroyed_by_player, store_num_parties_of_template, store_random_party_of_template, store_remaining_team_no, store_mission_timer_a, store_mission_timer_b, store_mission_timer_c, store_enemy_count, store_friend_count, store_ally_count, store_defender_count, store_attacker_count, store_normalized_team_count]` (Line: 880)
  - New Members: `[try_for_range, try_for_range_backwards, try_for_parties, try_for_agents, try_for_prop_instances, try_for_players, store_script_param_1, store_script_param_2, store_script_param, store_repeat_object, get_operation_set_version, get_global_cloud_amount, get_global_haze_amount, options_get_damage_to_player, options_get_damage_to_friends, options_get_combat_ai, options_get_campaign_ai, options_get_combat_speed, options_get_battle_size, profile_get_banner_id, get_achievement_stat, get_max_players, player_get_team_no, player_get_troop_id, player_get_agent_id, player_get_gold, multiplayer_get_my_team, multiplayer_get_my_troop, multiplayer_get_my_gold, multiplayer_get_my_player, player_get_score, player_get_kill_count, player_get_death_count, player_get_ping, player_get_is_muted, player_get_unique_id, player_get_gender, player_get_item_id, player_get_banner_id, game_get_reduce_campaign_ai, multiplayer_find_spawn_point, team_get_bot_kill_count, team_get_bot_death_count, team_get_kill_count, team_get_score, team_get_faction, player_get_value_of_original_items, server_get_renaming_server_allowed, server_get_changing_game_type_allowed, server_get_friendly_fire, server_get_control_block_dir, server_get_combat_speed, server_get_add_to_game_servers_list, server_get_ghost_mode, server_get_max_num_players, server_get_melee_friendly_fire, server_get_friendly_fire_damage_self_ratio, server_get_friendly_fire_damage_friend_ratio, server_get_anti_cheat, troop_get_slot, party_get_slot, faction_get_slot, scene_get_slot, party_template_get_slot, agent_get_slot, quest_get_slot, item_get_slot, player_get_slot, team_get_slot, scene_prop_get_slot, store_last_sound_channel, get_angle_between_positions, get_distance_between_positions, get_distance_between_positions_in_meters, get_sq_distance_between_positions, get_sq_distance_between_positions_in_meters, get_sq_distance_between_position_heights, position_get_x, position_get_y, position_get_z, position_get_scale_x, position_get_scale_y, position_get_scale_z, position_get_rotation_around_z, position_normalize_origin, position_get_rotation_around_x, position_get_rotation_around_y, position_get_distance_to_terrain, position_get_distance_to_ground_level, create_text_overlay, create_mesh_overlay, create_button_overlay, create_image_button_overlay, create_slider_overlay, create_progress_overlay, create_combo_button_overlay, create_text_box_overlay, create_check_box_overlay, create_simple_text_box_overlay, create_image_button_overlay_with_tableau_material, create_mesh_overlay_with_tableau_material, create_game_button_overlay, create_in_game_button_overlay, create_number_box_overlay, create_listbox_overlay, create_mesh_overlay_with_item_id, overlay_get_position, create_combo_label_overlay, get_average_game_difficulty, get_level_boundary, faction_get_color, troop_get_type, troop_get_xp, troop_get_class, troop_inventory_slot_get_item_amount, troop_inventory_slot_get_item_max_amount, troop_get_inventory_capacity, troop_get_inventory_slot, troop_get_inventory_slot_modifier, troop_get_upgrade_troop, item_get_type, item_get_missile_speed, party_get_num_companions, party_get_num_prisoners, party_get_current_terrain, party_get_template_id, party_count_members_of_type, party_count_companions_of_type, party_count_prisoners_of_type, party_get_free_companions_capacity, party_get_free_prisoners_capacity, party_get_helpfulness, party_get_ignore_with_player_party, party_get_ai_initiative, party_get_num_companion_stacks, party_get_num_prisoner_stacks, party_stack_get_troop_id, party_stack_get_size, party_stack_get_num_wounded, party_stack_get_troop_dna, party_prisoner_stack_get_troop_id, party_prisoner_stack_get_size, party_prisoner_stack_get_troop_dna, party_get_cur_town, party_get_morale, party_get_battle_opponent, party_get_icon, party_get_skill_level, get_battle_advantage, party_get_attached_to, party_get_num_attached_parties, party_get_attached_party_with_rank, get_player_agent_no, get_player_agent_kill_count, get_player_agent_own_troop_kill_count, agent_get_horse, agent_get_rider, agent_get_party_id, agent_get_entry_no, agent_get_troop_id, agent_get_item_id, store_agent_hit_points, agent_get_kill_count, agent_get_player_id, agent_get_wielded_item, agent_get_ammo, agent_get_simple_behavior, agent_get_combat_state, agent_get_attached_scene_prop, agent_get_time_elapsed_since_removed, agent_get_number_of_enemies_following, agent_get_attack_action, agent_get_defend_action, agent_get_group, agent_get_action_dir, agent_get_animation, agent_get_team, agent_get_class, agent_get_division, team_get_hold_fire_order, team_get_movement_order, team_get_riding_order, team_get_weapon_usage_order, team_get_leader, agent_get_item_slot, scene_prop_get_num_instances, scene_prop_get_instance, scene_prop_get_visibility, scene_prop_get_hit_points, scene_prop_get_max_hit_points, scene_prop_get_team, agent_get_ammo_for_slot, agent_deliver_damage_to_agent_advanced, team_get_gap_distance, scene_item_get_num_instances, scene_item_get_instance, scene_spawned_item_get_num_instances, scene_spawned_item_get_instance, prop_instance_get_variation_id, prop_instance_get_variation_id_2, prop_instance_get_position, prop_instance_get_starting_position, prop_instance_get_scale, prop_instance_get_scene_prop_kind, prop_instance_is_animating, prop_instance_get_animation_target_position, cast_ray, agent_get_item_cur_ammo, mission_get_time_speed, mission_cam_get_aperture, agent_get_damage_modifier, agent_get_accuracy_modifier, agent_get_speed_modifier, agent_get_reload_speed_modifier, agent_get_use_speed_modifier, store_trigger_param, store_trigger_param_1, store_trigger_param_2, store_trigger_param_3, agent_ai_get_look_target, agent_ai_get_move_target, agent_ai_get_behavior_target, agent_get_crouch_mode, store_or, store_and, store_mod, store_add, store_sub, store_mul, store_div, store_sqrt, store_pow, store_sin, store_cos, store_tan, assign, store_random, store_random_in_range, store_asin, store_acos, store_atan, store_atan2, store_troop_gold, store_num_free_stacks, store_num_free_prisoner_stacks, store_party_size, store_party_size_wo_prisoners, store_troop_kind_count, store_num_regular_prisoners, store_troop_count_companions, store_troop_count_prisoners, store_item_kind_count, store_free_inventory_capacity, store_skill_level, store_character_level, store_attribute_level, store_troop_faction, store_troop_health, store_proficiency_level, store_relation, store_conversation_agent, store_conversation_troop, store_partner_faction, store_encountered_party, store_encountered_party2, store_faction_of_party, store_current_scene, store_zoom_amount, store_item_value, store_troop_value, store_partner_quest, store_random_quest_in_range, store_random_troop_to_raise, store_random_troop_to_capture, store_random_party_in_range, store_random_horse, store_random_equipment, store_random_armor, store_quest_number, store_quest_item, store_quest_troop, store_current_hours, store_time_of_day, store_current_day, store_distance_to_party_from_party, get_party_ai_behavior, get_party_ai_object, get_party_ai_current_behavior, get_party_ai_current_object, store_num_parties_created, store_num_parties_destroyed, store_num_parties_destroyed_by_player, store_num_parties_of_template, store_random_party_of_template, store_remaining_team_no, store_mission_timer_a_msec, store_mission_timer_b_msec, store_mission_timer_c_msec, store_mission_timer_a, store_mission_timer_b, store_mission_timer_c, store_enemy_count, store_friend_count, store_ally_count, store_defender_count, store_attacker_count, store_normalized_team_count, prop_instance_get_current_deform_progress, prop_instance_get_current_deform_frame, agent_ai_get_num_cached_enemies, agent_ai_get_cached_enemy, item_get_weight, item_get_value, item_get_difficulty, item_get_head_armor, item_get_body_armor, item_get_leg_armor, item_get_hit_points, item_get_weapon_length, item_get_speed_rating, item_get_missile_speed, item_get_max_ammo, item_get_accuracy, item_get_shield_height, item_get_horse_scale, item_get_horse_speed, item_get_horse_maneuver, item_get_food_quality, item_get_abundance, item_get_thrust_damage, item_get_thrust_damage_type, item_get_swing_damage, item_get_swing_damage_type, item_get_horse_charge_damage, get_startup_sun_light, get_startup_ambient_light, get_startup_ground_ambient_light, face_keys_get_hair, face_keys_get_beard, face_keys_get_face_texture, face_keys_get_hair_texture, face_keys_get_hair_color, face_keys_get_age, face_keys_get_skin_color, face_keys_get_morph_key]` (Line: 1431)

