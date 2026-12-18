# RustTheWheel 战团版迁移实施记录

> 本文档记录 RustTheWheel（RTW）从原版 M&B 1.011 迁移到战团 1.174 的实施过程、验证结果与待解决问题。
> 配套文档：[`本地资产调查报告.md`](本地资产调查报告.md)、[`移植项目需求文档.md`](移植项目需求文档.md)、[`待确认事项.md`](待确认事项.md)。

---

## 1. 原始资产

### 1.1 压缩包信息

| 维度 | 值 |
|------|-----|
| 文件名 | `RustTheWheel026-3795--026.zip` |
| SHA-256 | `77666aa6039ce70e5b73f20dab438d14438d65b253a96fb114c962c0d79b939c` |
| 文件总数 | 909 |
| 版本号 | 026 |
| 解压位置 | `investigation/rtw_original/`（只读，不修改） |

### 1.2 module.ini 关键字段

| 字段 | 值 | 说明 |
|------|-----|------|
| `module_name` | `Calradia` | 模块名（非 "RustTheWheel"） |
| `works_with_version_min` | `1000` | 最低版本 1.000 |
| `works_with_version_max` | `1011` | 最高版本 1.011（原版 M&B） |
| `display_wp_firearms` | `1` | 显示火器技能 |
| `compatible_with_warband` | **缺失** | 未声明战团兼容 |

### 1.3 数据文件清单

| 文件 | 格式版本 | 记录数 |
|------|----------|--------|
| `troops.txt` | version 1 | 588 |
| `item_kinds1.txt` | version 2 | 596 |
| `factions.txt` | version 1 | 25 |
| `menus.txt` | version 1 | 185 |

### 1.4 资源文件

| 类型 | 数量 | 位置 |
|------|------|------|
| BRF 文件 | 12 | `Resource/` |
| SCO 场景文件 | 397 | `SceneObj/` |
| 音乐 OGG | 5 | `Music/` |
| 音效 OGG | 7 | `Sounds/` |

### 1.5 特殊文件

- `DartsRules.txt` — 飞镖游戏规则
- `Recipes.txt` — 合成配方
- `Ranks.txt` — 军衔系统
- `Changelog.txt` — 版本变更记录

### 1.6 源码情况

**RTW 压缩包内无任何 Python 源码文件**（无 `module_*.py`）。仅有编译后 TXT 数据。移植需从 TXT 反向恢复 Python 源码。

---

## 2. 目标基线

### 2.1 Module System 来源

| 维度 | 值 |
|------|-----|
| 来源 | `module_system_1174/`（战团 1.174 官方 Module System） |
| 复制目标 | `rtw_port/` |
| 文件数 | 120 |
| 包含 | `module_*.py`、`header_*.py`、`ID_*.py`、`process_*.py`、`build_module.bat` |

### 2.2 构建输出目录

| 维度 | 值 |
|------|-----|
| `export_dir`（[`module_info.py`](../rtw_port/module_info.py:5)） | `"../py3_out/"` |
| 实际路径 | `py3_out/`（工作区根目录下） |
| 已创建 | 是 |

---

## 3. 工作区布局

```
RustTheWheel/                          # 工作区根目录
├── docs/                              # 文档目录
│   ├── 本地资产调查报告.md
│   ├── 移植项目需求文档.md
│   ├── 待确认事项.md
│   └── RTW迁移实施记录.md             # ← 本文档
├── investigation/                     # 调查目录（只读）
│   └── rtw_original/                  # RTW 压缩包解压
│       ├── RustTheWheel/              # MOD 数据文件
│       │   ├── troops.txt
│       │   ├── item_kinds1.txt
│       │   ├── factions.txt
│       │   ├── menus.txt
│       │   ├── scripts.txt
│       │   ├── ...（全部 TXT 数据）
│       │   ├── Resource/              # 12 个 BRF
│       │   ├── SceneObj/              # 397 个 SCO
│       │   ├── Music/                 # 5 个 OGG
│       │   └── Sounds/                # 7 个 OGG
│       ├── DartsRules.txt
│       ├── Recipes.txt
│       ├── Ranks.txt
│       └── Changelog.txt
├── rtw_port/                          # 目标工程（基于 module_system_1174）
│   ├── module_info.py                 # export_dir = "../py3_out/"
│   ├── module_strings.py              # 已添加 # -*- coding: utf-8 -*- 声明
│   ├── module_factions.py             # 待替换为 RTW 数据
│   ├── module_troops.py               # 待替换为 RTW 数据
│   ├── module_items.py                # 待替换为 RTW 数据
│   ├── ...（120 个 Python 源文件）
│   └── build_module.bat               # 构建脚本（Windows 批处理）
├── py3_out/                           # 构建输出目录
│   ├── factions.txt                   # ← 基线编译输出（Native 数据）
│   ├── troops.txt
│   ├── ...（32 个 TXT 文件）
├── tools/                             # 解析工具目录
│   ├── parse_factions.py              # factions.txt 解析工具
│   └── output/                        # 工具输出
│       ├── factions_parsed.json       # 解析结果 JSON
│       └── module_factions_fragment.py # 生成的 Python 源码片段
├── module_system_1174/                # 原始 Module System 备份
├── Native_1174/                       # 战团 Native 数据（对照参考）
├── native_1010/                       # 原版 1.011 Native 数据（对照参考）
├── RustTheWheel026-3795--026.zip      # RTW 原始压缩包
└── Splatterhouse.zip                  # SPL 压缩包（暂停，不处理）
```

---

## 4. 构建链验证

### 4.1 解释器需求

| 维度 | 结果 |
|------|------|
| Python 2.7.18 | **可用**，但 Module System 1.174 源码使用 Python 3 语法（`open(..., encoding='utf-8')`），不兼容 |
| Python 3.14.7 | **可用**，Module System 1.174 源码完全兼容 |
| 结论 | **使用 Python 3.14.7 构建战团 Module System** |

### 4.2 构建过程

1. `export_dir` 指向 `../py3_out/`，需在工作区根目录创建 `py3_out/` 目录
2. [`module_strings.py`](../rtw_port/module_strings.py:1) 含 UTF-8 编码的 em-dash 字符（`—`），Python 2 需添加 `# -*- coding: utf-8 -*-` 声明；Python 3 默认 UTF-8，无需修改
3. 构建脚本 [`build_module.bat`](../rtw_port/build_module.bat:1) 为 Windows 批处理，Linux 下需手动按顺序执行 30 个 `process_*.py` 脚本

### 4.3 构建结果

| 维度 | 结果 |
|------|------|
| 构建状态 | **成功** |
| 输出文件数 | 32 个 TXT |
| 警告 | 12 条（未使用全局变量、未赋值全局变量），均为 Native 原有警告，不影响构建 |
| 输出目录 | `py3_out/` |

### 4.4 构建命令（Linux）

```bash
cd rtw_port && \
python3 process_init.py && \
python3 process_global_variables.py && \
python3 process_strings.py && \
python3 process_skills.py && \
python3 process_music.py && \
python3 process_animations.py && \
python3 process_meshes.py && \
python3 process_sounds.py && \
python3 process_skins.py && \
python3 process_map_icons.py && \
python3 process_factions.py && \
python3 process_items.py && \
python3 process_scenes.py && \
python3 process_troops.py && \
python3 process_particle_sys.py && \
python3 process_scene_props.py && \
python3 process_tableau_materials.py && \
python3 process_presentations.py && \
python3 process_party_tmps.py && \
python3 process_parties.py && \
python3 process_quests.py && \
python3 process_info_pages.py && \
python3 process_scripts.py && \
python3 process_mission_tmps.py && \
python3 process_game_menus.py && \
python3 process_simple_triggers.py && \
python3 process_dialogs.py && \
python3 process_global_variables_unused.py && \
python3 process_postfx.py
```

---

## 5. 最小数据恢复验证

### 5.1 选择数据子集

选择 `factions.txt` 作为最小验证数据子集，原因：
- 数据量小（25 条记录）
- 结构清晰（id、name、flags、coherence、relations、color）
- 无复杂脚本逻辑
- 可直接映射到 [`module_factions.py`](../rtw_port/module_factions.py:1) 的 Python 源码格式

### 5.2 解析工具

| 维度 | 值 |
|------|-----|
| 工具路径 | [`tools/parse_factions.py`](../tools/parse_factions.py:1) |
| 输入 | `investigation/rtw_original/RustTheWheel/factions.txt` |
| 输出 | `tools/output/factions_parsed.json`、`tools/output/module_factions_fragment.py` |
| 用法 | `python3 tools/parse_factions.py <input> <output_dir>` |

### 5.3 解析结果

| 维度 | 结果 |
|------|------|
| 格式版本 | 1 |
| 声明数量 | 25 |
| 实际解析 | 25 |
| | coherence 映射修复 | RTW 原始整数（0, 1, 33280）已转换为 Warband float 格式（0.0-1.0），解决了 coherence/flags 字段位置错误问题 |
| 匹配 | **是** |

### 5.4 RTW vs Warband Native 阵营对比

| 维度 | RTW | Warband Native |
|------|-----|----------------|
| 总数 | 25 | 34 |
| 共有阵营 | 25 | 25 |
| RTW 缺少 | — | `fac_culture_1`, `fac_culture_2`, `fac_culture_4`, `fac_culture_5`, `fac_kingdom_1`, `fac_kingdom_2`, `fac_kingdom_4`, `fac_kingdom_5`, `fac_ccoop_all_stars` |
| Warband 缺少 | 无 | — |

**结论**：RTW 使用原版 1.011 的阵营结构（仅 2 个王国：`kingdom_3` The_Red、`kingdom_6` The_White）。战团新增了 4 个王国（`kingdom_1/2/4/5`）和 4 个文化（`culture_1/2/4/5`）以及多人合作阵营 `fac_ccoop_all_stars`。移植时需决定是否补充这些新增阵营。

### 5.5 输入→输出映射

```
RTW factions.txt (TXT, version 1, 25 records)
    ↓ parse_factions.py
factions_parsed.json (结构化数据)
    ↓ parse_factions.py
module_factions_fragment.py (Python 源码片段)
    ↓ 手动合并到
rtw_port/module_factions.py
    ↓ python3 process_factions.py
py3_out/factions.txt (战团格式 TXT)
```

---

## 6. 验证状态汇总

### 6.1 静态验证（已完成）

| 验证项 | 状态 | 说明 |
|--------|------|------|
| RTW 压缩包完整性 | ✅ 通过 | SHA-256 已记录，909 文件 |
| RTW 数据文件格式 | ✅ 通过 | 4 个关键 TXT 文件头已确认 |
| RTW 源码缺失确认 | ✅ 通过 | 无 Python 源码 |
| 目标工程骨架建立 | ✅ 通过 | `rtw_port/` 含 120 个文件 |
| 构建链可运行 | ✅ 通过 | Python 3.14.7 成功编译，输出 32 个 TXT |
| factions.txt 解析 | ✅ 通过 | 25/25 条记录正确解析 |
| RTW vs Native 对比 | ✅ 通过 | 阵营差异已记录 |

### 6.2 运行时验证（未完成）

| 验证项 | 状态 | 阻断原因 |
|--------|------|----------|
| 战团 1.174 游戏加载 | ❌ 未完成 | 游戏本体未安装（TC-002） |
| MOD 场景进入 | ❌ 未完成 | 游戏本体未安装 |
| 功能验收 | ❌ 未完成 | 游戏本体未安装 |

**重要声明**：当前所有验证均为**静态验证**（文件解析、构建链编译、数据对比）。**未进行任何运行时验证**。不可声称"可运行"或"可游玩"。

---

## 7. 待解决问题

| 编号 | 问题 | 严重度 | 当前状态 |
|------|------|--------|----------|
| TC-001 | Python 2 运行环境 | 阻断级 | **已解决** — Module System 1.174 兼容 Python 3.14.7 |
| TC-002 | 战团游戏本体未安装 | 阻断级 | 未解决 — 阻断运行时验证 |
| TC-003 | TXT→Python 源码恢复工具 | 阻断级 | 部分解决 — factions.txt 解析工具已验证；需扩展到其他数据类型 |
| TC-005 | 操作码差异 | 高 | 未解决 — 需建立 1.011→1.174 操作码映射表 |
| TC-006 | SCO 场景文件兼容性 | 高 | 未解决 — 需二进制对比 |
| TC-007 | BRF 资源格式兼容性 | 高 | 未解决 — 需 OpenBRF |
| TC-009 | RTW 特殊玩法文件 | 中 | 未解决 — 需阅读 DartsRules/Recipes/Ranks 内容 |
| TC-010 | TXT 文件编码 | 中 | 部分解决 — factions.txt 为 UTF-8/ASCII；其他文件待检测 |
| TC-012 | 战团新增数据表 | 中 | 部分解决 — `info_pages` 和 `postfx` 在基线编译中已生成空表 |

---

## 8. 修订记录

| 日期 | 内容 |
|------|------|
| 2026-11-10 | 初始创建：记录阶段 A-D 全部实施过程与验证结果 |
| 2026-11-11 | 修正 factions.txt 字段结构：确认 33280 为 flags 而非 coherence；coherence 从 relation matrix 对角线读取；更新 parse_factions.py、module_factions.py、py3_out/factions.txt |
| 2026-11-11 | 修正 player_supporters_faction 颜色：从 0xFF4433 修正为 11184810 以匹配 RTW 原版 factions.txt |
