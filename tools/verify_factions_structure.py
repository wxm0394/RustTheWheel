#!/usr/bin/env python3
"""
verify_factions_structure.py — 验证 RTW factions.txt 字段结构

目标：确认字段定义表，特别是：
1. 记录头中 flags 与颜色的位置
2. coherence 是否来自关系矩阵对角线
3. 记录前/记录间出现的单独 0 属于哪条记录、哪个字段（rank count）
4. 完整关系矩阵的读取方式
"""
import sys

def parse_factions_txt(filepath):
    """按 Warband factions.txt 格式解析，返回 faction 列表。
    格式：
      <id> <name> <flags> <color>
       <relation row (N floats)>
       <num_ranks> <rank1> <rank2> ...
    注意：每条记录的 rank count 会写在下一条记录头行的开头。
    """
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        content = f.read()
    lines = content.strip().split('\n')

    header = lines[0].strip()
    if not header.startswith('factionsfile version'):
        raise ValueError("Unexpected header: %s" % header)
    declared_count = int(lines[1].strip())

    factions = []
    idx = 2
    # 第一条记录头行没有前导 rank count
    # 后续记录头行以"前一条的 rank count"开头

    while idx < len(lines):
        line = lines[idx].strip()
        if not line:
            idx += 1
            continue

        parts = line.split()
        # 判断是否以 fac_ 开头（第一条记录）
        if parts[0].startswith('fac_'):
            # 第一条记录：id name flags color
            fac_id = parts[0]
            fac_name = parts[1]
            flags = int(parts[2])
            color = int(parts[3])
            leading_rank_count = None  # 第一条无前导
        else:
            # 后续记录：<prev_rank_count> id name flags color
            # 第一个 token 是前一条记录的 rank count
            leading_rank_count = int(parts[0])
            fac_id = parts[1]
            fac_name = parts[2]
            flags = int(parts[3])
            color = int(parts[4])

        # 下一条是关系矩阵行
        idx += 1
        if idx >= len(lines):
            break
        rel_line = lines[idx].strip()
        rel_vals = [float(x) for x in rel_line.split()] if rel_line else []

        # 再下一条是 rank count + ranks
        idx += 1
        if idx >= len(lines):
            break
        rank_line = lines[idx].strip()
        rank_parts = rank_line.split()
        num_ranks = int(rank_parts[0]) if rank_parts else 0
        ranks = rank_parts[1:1+num_ranks] if rank_parts else []

        factions.append({
            'id': fac_id,
            'name': fac_name,
            'flags': flags,
            'color': color,
            'leading_rank_count': leading_rank_count,
            'num_ranks': num_ranks,
            'ranks': ranks,
            'relations': rel_vals,
        })
        idx += 1

    return declared_count, factions

def main():
    filepath = sys.argv[1] if len(sys.argv) > 1 else 'investigation/rtw_original/RustTheWheel/factions.txt'
    declared, factions = parse_factions_txt(filepath)
    print("declared_count =", declared)
    print("parsed_count    =", len(factions))
    print()
    for i, f in enumerate(factions):
        diag = f['relations'][i] if i < len(f['relations']) else 'N/A'
        print("idx={0:2d} id={1:24s} flags={2:6d} color={3:10d} diag={4:8.3f} nranks={5} leading_rank_count={6}".format(
            i, f['id'], f['flags'], f['color'], diag, f['num_ranks'], f['leading_rank_count']))
    print()
    # 检查对角线是否等于 flags 相关值（验证 coherence 来自对角线）
    print("=== 对角线值（coherence 候选）===")
    for i, f in enumerate(factions):
        diag = f['relations'][i] if i < len(f['relations']) else 'N/A'
        print("  {0:24s} diag={1}".format(f['id'], diag))

if __name__ == '__main__':
    main()