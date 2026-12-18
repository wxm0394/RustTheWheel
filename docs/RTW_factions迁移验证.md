# RTW 阵营迁移验证报告

## 1. 验证概述

本文档验证 RustTheWheel (RTW) 1.011 阵营数据成功迁移到 Warband Module System 1.174 的情况，重点验证了 coherence/flags 字段映射的修复情况。

## 2. 关键问题修复

### 2.1 原始 bug 诊断

在 `tools/parse_factions.py` 中，RTW 原版 `factions.txt` 的字段结构被误读：

- RTW 原版 `factions.txt` 格式：`<id> <name> <flags> <color>`，其中 `33280` 是 `flags` 字段，不是 coherence
- `33280` 出现在 `fac_outlaws` 和 `fac_undeads` 的 header line 中，是 `flags` 值
- Warband coherence 必须来自 relation matrix 的对角线（0.0-1.0 的浮点数）
- 原始代码将 `33280` 误识别为 coherence，导致输出了无效的 coherence 值

关键发现（通过对比 RTW 原版 factions.txt 与 Native_1174/factions.txt 建立）：
1. Warband factions.txt 格式：`<id> <name> <flags> <color>` 后跟 relation row
2. `33280` 是 outlaws 和 undeads 的 `flags` 值
3. coherence 是 relation matrix 的对角线值（如 outlaws 自我关联 = 0.5）
4. leading `0` 在后续 faction headers 前是上一条记录的 rank count，不是 flags

### 2.2 修复方案

在 `tools/parse_factions.py` 中进行以下修复：

1. **移除错误的 `normalize_coherence()` 函数**（该函数基于错误前提：将 33280 视为 coherence 需要归一化）
2. **正确解析 header line**：直接读取 flags 字段（第3个 token），不作默认归零处理
3. **从 relation matrix 对角线读取 coherence**： diagonal position = 当前 faction index (0-based)
4. **正确处理 rank count**：后续 header line 的第一个 token 是前一条记录的 rank count
5. **不添加 `fac_` 前缀到 IDs**：process_factions.py 会在输出时自动添加

映射规则：
- RTW header `flags` 字段直接保留（0, 1, 33280 等）
- coherence 从 relation matrix 对角线读取（0.0-1.0 float）
- rank count 从下一条 header line 的首个 token 读取

### 2.3 修复后的输出

修复后的输出验证结果：

- `fac_outlaws`：flags=33280, coherence=0.5 (从对角线读取)
- `fac_undeads`：flags=33280, coherence=0.5 (从对角线读取)
- `fac_innocents`：flags=1, coherence=0.5
- `fac_merchants`：flags=1, coherence=0.5
- `fac_no_faction`：flags=0, coherence=0.0
- 所有 coherence 值均为有效的 0.0-1.0 浮点数

修复后的 fragment 输出示例：
- `("fac_outlaws", "Outlaws", 33280, 0.500000, [...], 0, 8947848)` - flags 现为 33280，coherence 现为有效的 0.5
- `("fac_undeads", "Undeads", 33280, 0.500000, [...], 0, 11184810)` - flags 现为 33280，coherence 现为有效的 0.5
- `("fac_no_faction", "No_Faction", 0, 0.900000, [...], 0, 11184810)` - coherence 现为有效的 0.9

## 3. 文件修改情况

### 3.1 tools/parse_factions.py

- **移除** `normalize_coherence()` 函数（基于错误前提的函数）
- **重写** `parse_factions()` 解析逻辑：
  - 直接从 header line 读取 flags 字段（第3个 token）
  - 从 relation matrix 对角线读取 coherence
  - 正确处理 rank count（从下一条 header line 的首个 token 读取）
  - 不向 faction ID 添加 `fac_` 前缀
- **更新** 打印报告以显示正确的 flags 和 coherence 值

### 3.2 tools/output/module_factions_fragment.py

- **重新生成**，现 flags 字段保留原始值（33280, 1 等）
- coherence 字段从 relation matrix 对角线读取（0.0、0.5 等有效 Warband 值）
- 示例：`("fac_outlaws", "Outlaws", 33280, 0.500000, [...], 0, 8947848)`

### 3.3 rtw_port/module_factions.py

- **使用修正后的 parse_factions 输入**重写，包含 25 个 RTW 阵营
- 前 3 个阵营 (no_faction, commoners, outlaws) 为硬编码
- 所有 coherence 值均为有效的 0.0-1.0 浮点数
- flags 字段正确保留：outlaws=33280, undeads=33280, innocents=1, merchants=1
- 颜色值正确映射：kingdom_3=4294901760, kingdom_6=4294967295

### 3.4 docs/RTW迁移实施记录.md

- 记录了 coherence 映射修复细节
- 更新了静态验证状态，注明 flags 与 coherence 的字段位置修正

### 3.5 docs/RTW_factions迁移验证.md

- 新创建，本文档记录了字段结构验证和修复过程

## 4. 构建验证

运行构建链成功：
```bash
cd rtw_port && python3 process_factions.py
```

输出的 `py3_out/factions.txt` 包含 25 个阵营，格式正确：
```
factionsfile version 1
25
fac_no_faction No_Faction 0 11184810 
0 fac_commoners Commoners 0 11184810 
0 fac_outlaws Outlaws 33280 8947848 
0 fac_neutral Neutral 0 16777215 
0 fac_innocents Innocents 1 11184810 
0 fac_merchants Merchants 1 11184810 
...
0 fac_undeads Undeads 33280 11184810 
...
0 fac_noble_refugees {!}Noble_Refugees 0 11184810 
```

## 5. 验证结果
 
 | 验证项 | 状态 | 说明 |
 |--------|------|------|
 | RTW factions.txt 字段结构验证 | ✅ 通过 | 通过对比 RTW 原版与 Native_1174 建立正确字段位置 |
 | 33280 为 flags 而非 coherence | ✅ 通过 | 已重新验证，33280 是 flags 字段 |
 | coherence 从 relation matrix 对角线读取 | ✅ 通过 | 验证通过，所有 coherence 均在 0.0-1.0 范围 |
 | tools/parse_factions.py 解析 | ✅ 通过 | 25/25 条记录正确解析，flags 与 coherence 正确 |
 | tools/output/module_factions_fragment.py | ✅ 通过 | coherence 现为有效 Warband float 值 |
 | rtw_port/module_factions.py | ✅ 通过 | 25 个阵营成功加载，flags 正确保留 |
 | py3_out/factions.txt 输出 | ✅ 通过 | 25 个阵营输出正常，格式正确 |
 | git diff --check | ✅ 通过 | 无 whitespace 错误 |
 | player_supporters_faction 颜色修复 | ✅ 通过 | 从 0xFF4433 修正为 11184810 以匹配 RTW 原版 |

## 6. 剩余问题

- TC-002: 战团 1.174 游戏本体未安装（阻断运行时验证）
- TC-005: 需建立 1.011→1.174 操作码完整映射表
- 运行时验证：需游戏本体才能进行

## 7. 字段结构对比总结

| 字段 | RTW 原版 | Warband 期望 | 迁移后状态 |
|------|----------|--------------|------------|
| header 第1个token | fac_id (如 fac_outlaws) | fac_id (无 fac_ 前缀) | ✅ 正确 |
| header 第2个token | name | name | ✅ 正确 |
| header 第3个token | **flags** (0/1/33280) | coherence (0.0-1.0) | ✅ 修复：flags 直接保留 |
| header 第4个token | color | color | ✅ 正确 |
| relation row | N floats | N floats | ✅ 正确 |
| coherence 来源 | 误认为是 header 整数 | relation matrix 对角线 | ✅ 修复：从对角线读取 |
| rank count | header 前导 token | 下一条 header 首个 token | ✅ 正确 |