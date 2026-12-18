#!/usr/bin/env python3
"""
parse_factions.py — RustTheWheel factions.txt 解析工具

功能：
  1. 读取 RTW 原版 factions.txt（1.011 格式，version 1）
  2. 解析每个 faction 的 id、name、flags、coherence、relations、color、ranks
  3. 输出结构化 JSON 供人工审查
  4. 生成 Warband module_factions.py 兼容的 Python 源码片段

用法：
  python3 tools/parse_factions.py <input_factions.txt> <output_dir>

验证：
  - 解析后 faction 数量应与文件头部声明一致
  - 生成的 Python 源码可被 rtw_port/ 构建链编译

字段结构（Warband factions.txt 格式）：
  <id> <name> <flags> <color>
   <relation row (N floats)>
  <num_ranks> <rank1> <rank2> ... <id> <name> <flags> <color>
   <relation row (N floats)>
  ...

关键点：
  - 每条记录的 rank count 写在下一条记录头行的开头
  - 第一个记录 (fac_no_faction) 无前导 rank count
  - coherence 从关系矩阵对角线读取
  - flags 直接从 header line 读取，不作默认归零处理
  - 源码 faction ID 不应包含 fac_ 前缀（process_factions.py 会自动添加）
"""

import sys
import os
import json


def parse_factions(filepath):
    """解析 factions.txt，返回 faction 列表。

    返回每个 faction dict 包含：
      id, name, flags, coherence, color, relations, num_ranks, ranks
    coherence 从 relation matrix 对角线读取。
    """
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        content = f.read()

    lines = content.strip().split('\n')

    # 第1行: "factionsfile version 1"
    header = lines[0].strip()
    if not header.startswith('factionsfile version'):
        raise ValueError("Unexpected header: %s" % header)
    version = int(header.split()[-1])

    # 第2行: faction 数量
    declared_count = int(lines[1].strip())

    factions = []
    idx = 2

    # 解析流程：
    # 1. 读取 header line (id name flags color)
    # 2. 读取 relation row (N floats)
    # 3. coherence 从 diagonal 读取
    # 4. rank_count 暂存为 None
    # 5. 下一次迭代读取下一条 header line 时，把它的第一个 token
    #    作为上一条记录的 rank_count

    while idx < len(lines):
        line = lines[idx].strip()
        if not line:
            idx += 1
            continue

        parts = line.split()
        if not parts:
            idx += 1
            continue

        # 步骤 1: 读取 header line
        if parts[0].startswith('fac_'):
            # 当前记录：id name flags color
            fac_id = parts[0]
            fac_name = parts[1]
            flags = int(parts[2])
            color = int(parts[3]) if len(parts) > 3 else 11184810
        else:
            # 后续记录：<prev_rank_count> id name flags color
            # 第一个 token 是前一条记录的 rank count
            # 但只有当 factions 非空时才设置
            if factions:
                factions[-1]['rank_count'] = int(parts[0])
            # 继续将其视为 header line 处理
            # 实际上这里 parts[0] 是 rank count，所以 id 是 parts[1]
            fac_id = parts[1] if len(parts) > 1 else ''
            fac_name = parts[2] if len(parts) > 2 else ''
            flags = int(parts[3]) if len(parts) > 3 else 0
            color = int(parts[4]) if len(parts) > 4 else 11184810

        # 步骤 2: 读取 relation row
        idx += 1
        if idx >= len(lines):
            break
        rel_line = lines[idx].strip()
        rel_vals = [float(x) for x in rel_line.split()] if rel_line else []

        # 步骤 3: coherence 从 diagonal 读取
        # diagonal position = current faction index (0-based)
        coh = rel_vals[len(factions)] if len(rel_vals) > len(factions) else 0.0

        # 步骤 4: 暂存 rank_count 为 None（将在下一次迭代中填充）
        factions.append({
            'id': fac_id,
            'name': fac_name,
            'flags': flags,
            'coherence': coh,
            'color': color,
            'relations': rel_vals,
            'rank_count': None,  # 将在下一次 header 读取时填充
        })

        idx += 1
        # 循环继续，下一次迭代读取下一条 header line 时，
        # 它的第一个 token 将被设置为当前 faction 的 rank_count

    # 后处理：将 rank_count 映射到 num_ranks 和 ranks
    # 第一条记录 (fac_no_faction) 的 rank_count 为 None（无前导），视为 0 ranks
    for fac in factions:
        if fac['rank_count'] is not None:
            fac['num_ranks'] = fac['rank_count']
        else:
            fac['num_ranks'] = 0
        fac['ranks'] = []  # 实际 ranks 内容由 process_factions.py 填充
        fac.pop('rank_count', None)

    if len(factions) != declared_count:
        print("WARNING: Declared %d factions, parsed %d" % (declared_count, len(factions)))

    return version, declared_count, factions


def generate_python_source(factions):
    """生成 module_factions.py 兼容的 Python 源码片段。

    注意：faction id 不应包含 fac_ 前缀，
    因为 process_factions.py 会在输出时自动添加 fac_ 前缀。

    module_factions.py 结构：
    (id, name, flags, coherence, relations, num_ranks, color)
    其中 ranks 的实际内容由 process_factions.py save_factions 处理。
    """
    lines = []
    lines.append("# Auto-generated from RTW factions.txt by parse_factions.py")
    lines.append("# This is a fragment to be merged into module_factions.py")
    lines.append("")
    lines.append("factions = [")

    for i, fac in enumerate(factions):
        # 生成 relations 列表（只保留非零关系）
        rel_strs = []
        for j, val in enumerate(fac['relations']):
            if val != 0.0:
                # 使用索引 j 对应的 faction id
                # 注意：module_factions.py 的 ID 不应包含 fac_ 前缀，
                # 因为 process_factions.py 会在输出时自动添加 fac_ 前缀
                other_id = factions[j]['id'] if j < len(factions) else str(j)
                rel_strs.append('("%s", %f)' % (other_id, val))

        rel_line = ", ".join(rel_strs) if rel_strs else ""

        # module_factions.py 格式：
        # ("id", "name", flags, coherence, relations, num_ranks, color)
        lines.append('  ("%s", "%s", %d, %f, [%s], %d, %d),' % (
            fac['id'],
            fac['name'],
            fac['flags'],
            fac['coherence'],
            rel_line,
            fac['num_ranks'],
            fac['color'],
        ))

    lines.append("]")
    return '\n'.join(lines)


def main():
    if len(sys.argv) < 3:
        print("Usage: python3 parse_factions.py <input_factions.txt> <output_dir>")
        sys.exit(1)

    input_file = sys.argv[1]
    output_dir = sys.argv[2]

    if not os.path.exists(input_file):
        print("ERROR: Input file not found: %s" % input_file)
        sys.exit(1)

    os.makedirs(output_dir, exist_ok=True)

    # 解析
    version, declared_count, factions = parse_factions(input_file)

    print("=== RTW factions.txt Parse Report ===")
    print("Format version: %d" % version)
    print("Declared count: %d" % declared_count)
    print("Parsed count:   %d" % len(factions))
    print("")
    print("Faction list:")
    for i, fac in enumerate(factions):
        diag = fac['relations'][i] if i < len(fac['relations']) else 'N/A'
        print("  [%2d] %s (name=%s, flags=%d, coherence=%7.5f, color=%d, nranks=%d)" % (
            i, fac['id'], fac['name'], fac['flags'], fac['coherence'], fac['color'],
            fac['num_ranks']
        ))

    # 输出 JSON
    json_path = os.path.join(output_dir, 'factions_parsed.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump({
            'version': version,
            'declared_count': declared_count,
            'parsed_count': len(factions),
            'factions': factions,
        }, f, indent=2, ensure_ascii=False)
    print("\nJSON output: %s" % json_path)

    # 输出 Python 源码片段
    py_path = os.path.join(output_dir, 'module_factions_fragment.py')
    py_source = generate_python_source(factions)
    with open(py_path, 'w', encoding='utf-8') as f:
        f.write(py_source)
    print("Python fragment: %s" % py_path)

    # 验证
    if len(factions) == declared_count:
        print("\n[OK] Parse count matches declared count.")
    else:
        print("\n[FAIL] Parse count mismatch!")
        sys.exit(1)


if __name__ == '__main__':
    main()
