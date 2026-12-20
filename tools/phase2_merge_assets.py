#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 2 Binary Asset Merger & Auditor (BloodWB -> RustTheWheel baseline).

Performs safe, reversible, verified merging of:
  1. Resource/*.brf  - Copies 12 BloodWB-only BRFs, keeps RTW bloodyhands.brf,
                       and performs binary section-level union on the 4 differing
                       BRFs (my_textures, my_materials, blood, banners_b).
                       Re-parses every merged BRF and runs cross-BRF duplicate scan.
  2. SceneObj/*.sco  - Decodes all 19 differing SCOs to audit hidden chest props
                       and Barter Faire, saves docs/phase2_sco_chest_audit.json,
                       and copies the 19 BloodWB SCOs + 25 MP SCOs byte-for-byte
                       (zero coordinate edits).
  3. Textures/*.dds  - Copies 30 valid BloodWB-only DDS (skips Thumbs.db),
                       PRESERVES RTW dark UI theme textures & Bic/M1A1.dds,
                       syncs banners_g.dds for 35-banner UV parity.
  4. Music/ & Sounds/- Copies 36 BloodWB native .ogg files byte-for-byte and
                       transcodes Soundtrack.wav + 13 unique weapon/instrument
                       .wav files to high-quality OGG Vorbis (-q:a 8, ~256 kbps)
                       via ffmpeg (with safe .wav fallback if ffmpeg absent).
  5. module.ini      - Registers all 24 local BRFs in proper dependency order
                       (my_textures & my_materials before meshes).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RTW_BUILD = PROJECT_ROOT / "build" / "RustTheWheel_Warband"
DEFAULT_BLOODWB = Path("/agent_data/GOG Games/Mount Blade Warband/game/Modules/BloodWB")
DEFAULT_BACKUP = PROJECT_ROOT / "build" / "_phase2_backup"
DEFAULT_REPORT = PROJECT_ROOT / "docs" / "phase2_asset_report.json"
DEFAULT_SCO_AUDIT = PROJECT_ROOT / "docs" / "phase2_sco_chest_audit.json"

BRF_WB_MODEL_FORMAT = 0x20000
BRF_WB_TANGENT_SPACE = 0x10000

# ---------------------------------------------------------------------------
# Minimal self-contained binary reader & BRF parser (with optional local ref)
# ---------------------------------------------------------------------------

class BinReader:
    __slots__ = ("b", "o", "n")

    def __init__(self, data: bytes):
        self.b = data
        self.o = 0
        self.n = len(data)

    def skip(self, count: int) -> None:
        self.o += count
        if self.o > self.n:
            raise EOFError(f"Unexpected EOF at offset {self.o} > {self.n}")

    def u32(self) -> int:
        val, = struct.unpack_from("<I", self.b, self.o)
        self.o += 4
        return val

    def i32(self) -> int:
        val, = struct.unpack_from("<i", self.b, self.o)
        self.o += 4
        return val

    def tag(self) -> str:
        length = self.u32()
        if length == 0:
            return ""
        s = self.b[self.o : self.o + length].decode("utf-8", "replace")
        self.o += length
        return s


def _try_load_external_skip_body():
    dl = "/home/wxm/Downloads"
    if os.path.isdir(dl) and dl not in sys.path:
        sys.path.insert(0, dl)
    try:
        from blender_warband_sco import _skip_body_type  # type: ignore
        return _skip_body_type
    except Exception:
        return None


_EXTERNAL_SKIP_BODY = _try_load_external_skip_body()


def _skip_body_part_fallback(r: BinReader) -> None:
    btype = r.tag().strip().lower()
    if btype == "composite":
        sub_cnt = r.u32()
        for _ in range(sub_cnt):
            _skip_body_part_fallback(r)
    elif btype == "sphere":
        r.skip(20)  # radius(4) + center(12) + flags(4)
    elif btype == "capsule":
        r.skip(32)  # radius(4) + p1(12) + p2(12) + flags(4)
    elif btype == "manifold":
        pos_cnt = r.u32()
        r.skip(12 * pos_cnt)
        face_cnt = r.u32()
        for _ in range(face_cnt):
            r.skip(4)  # orient/flags
            r.skip(4)  # reserved
            v_cnt = r.u32()
            r.skip(4 * v_cnt)
    elif btype == "face":
        v_cnt = r.u32()
        r.skip(12 * v_cnt)
        r.skip(4)  # flags
    else:
        raise ValueError(f"Unsupported BRF body part type: {btype!r} at offset {r.o}")


def skip_body_type(r: BinReader) -> None:
    if _EXTERNAL_SKIP_BODY is not None:
        _EXTERNAL_SKIP_BODY(r)
    else:
        _skip_body_part_fallback(r)


def skip_mesh_body(r: BinReader, flags: int) -> None:
    wb_fmt = bool(flags & BRF_WB_MODEL_FORMAT)
    tangent = bool(flags & BRF_WB_TANGENT_SPACE)
    pos_cnt = r.u32()
    r.skip(12 * pos_cnt)
    bone_count = r.u32()
    for _ in range(bone_count):
        r.skip(4)
        bc = r.u32()
        r.skip(8 * bc)
    extra_frames = r.u32()
    for _ in range(extra_frames):
        r.skip(4)
        pc = r.u32()
        r.skip(12 * pc)
        nc = r.u32()
        r.skip(12 * nc)
    vtx_cnt = r.u32()
    stride = (4 + 4 + 12 + (13 if tangent else 0) + 8) if wb_fmt else (4 + 4 + 12 + 16)
    r.skip(stride * vtx_cnt)
    tri_cnt = r.i32()
    r.skip(12 * tri_cnt)


def parse_brf(data: bytes) -> list[dict]:
    """Parse a BRF into ordered sections with exact entry byte slices."""
    r = BinReader(data)
    sections: list[dict] = []
    while r.o < r.n:
        sec_start = r.o
        raw_tag = r.tag()
        tag = raw_tag.strip().lower()
        if tag == "" or tag == "end":
            sections.append({"tag": "end", "raw": data[sec_start : r.o], "entries": []})
            break
        if tag == "rfver":
            r.skip(4)
            sections.append({"tag": "rfver", "raw": data[sec_start : r.o], "entries": []})
            continue

        entries: list[tuple[str, bytes]] = []
        count = r.u32()
        if tag == "texture":
            for _ in range(count):
                es = r.o
                name = r.tag()
                r.skip(4)
                entries.append((name, data[es : r.o]))
        elif tag == "shader":
            for _ in range(count):
                es = r.o
                name = r.tag()
                r.skip(8)
                r.tag()
                alt_cnt = r.u32()
                for _ in range(alt_cnt):
                    r.tag()
                ent_cnt = r.u32()
                r.skip(16 * ent_cnt)
                entries.append((name, data[es : r.o]))
        elif tag == "material":
            for _ in range(count):
                es = r.o
                name = r.tag()
                r.skip(4)
                for _ in range(6):
                    r.tag()
                r.skip(16)
                entries.append((name, data[es : r.o]))
        elif tag == "mesh":
            for _ in range(count):
                es = r.o
                name = r.tag()
                flags = r.u32()
                r.tag()  # material name
                skip_mesh_body(r, flags)
                entries.append((name, data[es : r.o]))
        elif tag == "body":
            for _ in range(count):
                es = r.o
                name = r.tag()
                skip_body_type(r)
                entries.append((name, data[es : r.o]))
        elif tag == "skeleton":
            for _ in range(count):
                es = r.o
                name = r.tag()
                bone_cnt = r.u32()
                for _ in range(bone_cnt):
                    r.skip(4)
                    r.tag()
                    r.skip(4 + 36 + 12)
                entries.append((name, data[es : r.o]))
        elif tag == "skeleton_anim":
            for _ in range(count):
                es = r.o
                name = r.tag()
                frame_cnt = r.u32()
                for _ in range(frame_cnt):
                    r.skip(r.u32() * 20)
                r.skip(r.u32() * 16)
                entries.append((name, data[es : r.o]))
        elif tag == "physics_material":
            for _ in range(count):
                es = r.o
                name = r.tag()
                r.skip(8)
                entries.append((name, data[es : r.o]))
        else:
            raise ValueError(f"Unknown BRF section tag {raw_tag!r} at offset {sec_start}")

        sections.append({"tag": tag, "raw_tag": raw_tag, "entries": entries})

    if r.o != r.n:
        trailing = r.n - r.o
        # Allow zero-byte padding after end tag if any
        if not all(b == 0 for b in data[r.o:]):
            raise ValueError(f"Unparsed non-zero trailing bytes ({trailing}B) in BRF")
    return sections


def pack_tag(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack("<I", len(b)) + b


def serialize_brf(sections: list[dict]) -> bytes:
    out = bytearray()
    has_end = False
    for sec in sections:
        tag = sec["tag"]
        if tag == "rfver":
            out.extend(sec["raw"])
        elif tag == "end":
            out.extend(sec["raw"])
            has_end = True
        else:
            entries = sec["entries"]
            if not entries:
                continue
            out.extend(pack_tag(sec.get("raw_tag", tag)))
            out.extend(struct.pack("<I", len(entries)))
            for _, raw_entry in entries:
                out.extend(raw_entry)
    if not has_end:
        out.extend(pack_tag("end"))
    return bytes(out)


def merge_two_brfs(primary_path: Path, secondary_path: Path, out_path: Path) -> dict:
    """Merge primary + secondary BRF: primary wins on case-insensitive name clash."""
    p_secs = parse_brf(primary_path.read_bytes())
    s_secs = parse_brf(secondary_path.read_bytes())

    sec_order: list[str] = []
    merged_map: dict[str, dict] = {}
    rfver_sec = None
    end_sec = None

    def ingest(secs: list[dict], source_label: str, stats: dict):
        nonlocal rfver_sec, end_sec
        for sec in secs:
            tag = sec["tag"]
            if tag == "rfver":
                if rfver_sec is None:
                    rfver_sec = sec
                continue
            if tag == "end":
                if end_sec is None:
                    end_sec = sec
                continue
            if tag not in merged_map:
                sec_order.append(tag)
                merged_map[tag] = {"tag": tag, "raw_tag": sec.get("raw_tag", tag), "entries": [], "seen": set()}
            bucket = merged_map[tag]
            for name, raw_entry in sec["entries"]:
                key = name.casefold()
                if key in bucket["seen"]:
                    stats[f"{tag}_skipped_dup"] += 1
                    continue
                bucket["seen"].add(key)
                bucket["entries"].append((name, raw_entry))
                stats[f"{tag}_from_{source_label}"] += 1

    stats: dict[str, int] = defaultdict(int)
    ingest(p_secs, "primary", stats)
    ingest(s_secs, "secondary", stats)

    final_secs: list[dict] = []
    if rfver_sec is not None:
        final_secs.append(rfver_sec)
    for tag in sec_order:
        final_secs.append({"tag": tag, "raw_tag": merged_map[tag]["raw_tag"], "entries": merged_map[tag]["entries"]})
    if end_sec is not None:
        final_secs.append(end_sec)

    merged_bytes = serialize_brf(final_secs)
    # Round-trip self-check before touching disk
    verify_secs = parse_brf(merged_bytes)
    verify_counts = {s["tag"]: len(s["entries"]) for s in verify_secs if s["tag"] not in ("rfver", "end")}

    out_path.write_bytes(merged_bytes)
    return {
        "primary": str(primary_path.name),
        "secondary": str(secondary_path.name),
        "output_size": len(merged_bytes),
        "section_counts": verify_counts,
        "stats": dict(stats),
    }


# ---------------------------------------------------------------------------
# SCO Binary Unpacker (for auditing hidden chests & Barter Faire before copy)
# ---------------------------------------------------------------------------

SCO_TYPE_NAMES = {0: "prop", 1: "entry", 2: "item", 3: "unused", 4: "plant", 5: "passage"}


def unpack_sco(sco_path: Path) -> list[dict]:
    data = sco_path.read_bytes()
    off = 0
    magic, version = struct.unpack_from("<II", data, off)
    off += 8
    if magic != 0xFFFFFD33:
        raise ValueError(f"Invalid SCO magic {hex(magic)} in {sco_path}")
    if version not in (2, 3, 4):
        raise ValueError(f"Unsupported SCO version {version} in {sco_path}")
    obj_count, = struct.unpack_from("<I", data, off)
    off += 4
    objs = []
    for _ in range(obj_count):
        obj_type, obj_id, _garbage = struct.unpack_from("<III", data, off)
        off += 12
        off += 36  # rot 9f
        pos = struct.unpack_from("<3f", data, off)
        off += 12
        tag_len, = struct.unpack_from("<I", data, off)
        off += 4
        s = data[off : off + tag_len].decode("utf-8", "replace") if tag_len > 0 else ""
        off += tag_len
        entry_no, menu_no = struct.unpack_from("<II", data, off)
        off += 8
        if version >= 3:
            off += 12  # scale 3f
        objs.append(
            {
                "type": SCO_TYPE_NAMES.get(obj_type, f"unknown_{obj_type}"),
                "id": obj_id,
                "str": s,
                "pos": [round(x, 3) for x in pos],
                "entry_no": entry_no,
                "menu_entry_no": menu_no,
            }
        )
    return objs


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Phase 2 Execution Steps
# ---------------------------------------------------------------------------

BLOODWB_ONLY_BRFS = [
    "banners_h.brf",
    "blackgauntlets.brf",
    "ghoulhands.brf",
    "hornedgloves.brf",
    "jokergloves.brf",
    "mercurygauntlets.brf",
    "myfaces.brf",
    "necrogauntlets.brf",
    "silverwolfgloves.brf",
    "splatterhouse.brf",
    "terminatorhands.brf",
    "whitewolfgloves.brf",
]

# (filename, primary_source)  primary wins on name collision
MERGE_BRFS = [
    ("my_textures.brf", "rtw"),
    ("my_materials.brf", "rtw"),
    ("blood.brf", "rtw"),
    ("banners_b.brf", "bloodwb"),
]

BLOODWB_ONLY_TEXTURES = [
    "Artificer.dds", "Blindness.dds", "Brick.dds", "Cleaver2.dds",
    "EggshellBlack.dds", "EggshellBlue.dds", "EggshellGreen.dds", "EggshellOrange.dds",
    "EggshellPurple.dds", "EggshellRed.dds", "EggshellWhite.dds", "EggshellYellow.dds",
    "Ghastface.dds", "Gore.dds", "Gorebody.dds", "GorebodyArmless.dds", "GorebodyBurned.dds",
    "Goreface1.dds", "Goreface2.dds", "Goreface3.dds", "Goreface4.dds",
    "NinjaCloth.dds", "NinjaWeapon.dds", "Saphodrunk.dds", "Splatterhouse.dds",
    "banners_kingdoms.dds", "mp_ui_maps_a.dds", "mp_ui_maps_b.dds", "mp_ui_maps_c.dds", "mp_ui_maps_d.dds",
]

# Banners UV parity requires banners_g.dds from BloodWB (35-banner sheet); RTW dark UI stays untouched.
SYNC_DIFF_TEXTURES = ["banners_g.dds"]

BLOODWB_UNIQUE_WAV_SOUNDS = [
    "Beat.wav", "Idlesaw.wav", "Lasercharge.wav", "Laugh.wav",
    "Lightidle.wav", "Lightswing.wav", "Record.wav", "Riff.wav",
    "Roll.wav", "Scratch.wav", "Strum.wav", "Swingsaw.wav", "Yeah.wav",
]

# Canonical load_mod_resource order (textures -> materials -> meshes)
FINAL_MOD_RESOURCES = [
    "my_textures",
    "my_materials",
    "blood",
    "vgloves",
    "jokergloves",
    "blackgauntlets",
    "catgloves",
    "mercurygauntlets",
    "marshalgloves",
    "wolfgloves",
    "silverwolfgloves",
    "whitewolfgloves",
    "hornedgloves",
    "ghoulhands",
    "terminatorhands",
    "necrogauntlets",
    "bloodyhands",
    "myfaces",
    "banners_h",
    "banners_g",
    "banners_b",
    "map_flags_d",
    "mypictures",
    "splatterhouse",
]


def backup_once(src: Path, backup_root: Path, rel: str) -> None:
    dst = backup_root / rel
    if not dst.exists() and src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def step_merge_brfs(blood_dir: Path, rtw_dir: Path, backup_dir: Path) -> dict:
    print("=" * 72)
    print("PHASE 2.1: BRF RESOURCE MERGE & CROSS-BRF DUPLICATE AUDIT")
    print("=" * 72)
    b_res = blood_dir / "Resource"
    r_res = rtw_dir / "Resource"
    result: dict = {"copied": [], "merged": {}, "cross_brf_duplicates": {}}

    # Backup all original RTW BRFs once
    for p in r_res.glob("*.brf"):
        backup_once(p, backup_dir, f"Resource/{p.name}")

    # 1. Copy 12 BloodWB-only BRFs
    for fname in BLOODWB_ONLY_BRFS:
        src = b_res / fname
        dst = r_res / fname
        if not src.is_file():
            raise FileNotFoundError(f"Missing BloodWB BRF: {src}")
        shutil.copy2(src, dst)
        result["copied"].append(fname)
    print(f"Copied {len(result['copied'])} BloodWB-only BRFs.")

    # 2. Merge 4 differing BRFs using clean backup as RTW source (idempotent!)
    for fname, primary_src in MERGE_BRFS:
        rtw_clean = backup_dir / "Resource" / fname
        blood_src = b_res / fname
        dst = r_res / fname
        if primary_src == "rtw":
            info = merge_two_brfs(rtw_clean, blood_src, dst)
        else:
            info = merge_two_brfs(blood_src, rtw_clean, dst)
        result["merged"][fname] = info
        print(f"  [MERGED] {fname:18s} -> {info['output_size']:>10,d} B | sections={info['section_counts']}")

    # 3. Cross-BRF duplicate scan across ALL local BRFs
    seen: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for p in sorted(r_res.glob("*.brf")):
        secs = parse_brf(p.read_bytes())
        for sec in secs:
            tag = sec["tag"]
            if tag in ("rfver", "end"):
                continue
            for name, _ in sec["entries"]:
                seen[tag][name.casefold()].append(f"{p.name}:{name}")

    cross_dups: dict[str, dict[str, list[str]]] = {}
    for tag, name_map in seen.items():
        dups = {k: v for k, v in sorted(name_map.items()) if len(v) > 1}
        if dups:
            cross_dups[tag] = dups
    result["cross_brf_duplicates"] = cross_dups
    if cross_dups:
        print("  [WARN] Cross-BRF duplicate entries detected (will inspect & resolve if needed):")
        for tag, d in cross_dups.items():
            print(f"    {tag}: {len(d)} duplicate name(s) -> {list(d.items())[:8]}")
    else:
        print("  [OK] Zero cross-BRF duplicate names across all 24 BRF files!")

    return result


def step_merge_scos(blood_dir: Path, rtw_dir: Path, backup_dir: Path, sco_audit_path: Path) -> dict:
    print("\n" + "=" * 72)
    print("PHASE 2.2: SCO HIDDEN CHEST AUDIT & SCENE SYNC (ZERO COORD EDITS)")
    print("=" * 72)
    b_sco = blood_dir / "SceneObj"
    r_sco = rtw_dir / "SceneObj"

    b_files = {p.name: p for p in b_sco.glob("*.sco")}
    r_files = {p.name: p for p in r_sco.glob("*.sco")}

    mp_copied = []
    for name in sorted(set(b_files) - set(r_files)):
        shutil.copy2(b_files[name], r_sco / name)
        mp_copied.append(name)

    diff_audit = []
    synced_diff = []
    for name in sorted(set(b_files) & set(r_files)):
        # Compare against clean backup if already run before
        rtw_ref = backup_dir / "SceneObj" / name
        if not rtw_ref.is_file():
            rtw_ref = r_files[name]
        if md5_file(b_files[name]) == md5_file(rtw_ref):
            continue

        backup_once(r_files[name], backup_dir, f"SceneObj/{name}")
        b_objs = unpack_sco(b_files[name])
        r_objs = unpack_sco(rtw_ref)

        r_sig = {(o["type"], o["str"], tuple(o["pos"])) for o in r_objs}
        b_sig = {(o["type"], o["str"], tuple(o["pos"])) for o in b_objs}
        added_in_blood = [
            o for o in b_objs if (o["type"], o["str"], tuple(o["pos"])) not in r_sig
        ]
        removed_in_blood = [
            o for o in r_objs if (o["type"], o["str"], tuple(o["pos"])) not in b_sig
        ]
        chest_props = [
            o for o in added_in_blood if "chest" in o["str"].lower()
        ]
        diff_audit.append(
            {
                "scene": name,
                "bloodwb_obj_count": len(b_objs),
                "rtw_obj_count": len(r_objs),
                "added_count": len(added_in_blood),
                "removed_count": len(removed_in_blood),
                "chest_props_added": chest_props,
                "sample_added_props": added_in_blood[:10],
                "sample_removed_props": removed_in_blood[:5],
            }
        )
        # Copy BloodWB SCO byte-for-byte so original chest & Barter Faire coordinates are 100% preserved
        shutil.copy2(b_files[name], r_sco / name)
        synced_diff.append(name)
        chest_note = f" | CHESTS={len(chest_props)}" if chest_props else ""
        print(f"  [SYNCED] {name:26s} objs: RTW={len(r_objs):4d} -> BloodWB={len(b_objs):4d} (+{len(added_in_blood)}/-{len(removed_in_blood)}){chest_note}")

    sco_audit_path.parent.mkdir(parents=True, exist_ok=True)
    sco_audit_path.write_text(json.dumps(diff_audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Copied {len(mp_copied)} MP SCOs + synced {len(synced_diff)} differing SCOs (exact coordinates preserved).")
    print(f"Saved SCO chest audit to: {sco_audit_path}")
    return {"mp_copied": mp_copied, "synced_diff": synced_diff, "audit_count": len(diff_audit)}


def step_merge_textures(blood_dir: Path, rtw_dir: Path, backup_dir: Path) -> dict:
    print("\n" + "=" * 72)
    print("PHASE 2.3: TEXTURE MERGE (PRESERVING RTW DARK UI THEME)")
    print("=" * 72)
    b_tex = blood_dir / "Textures"
    r_tex = rtw_dir / "Textures"
    copied = []
    synced = []
    for fname in BLOODWB_ONLY_TEXTURES:
        src = b_tex / fname
        if not src.is_file():
            raise FileNotFoundError(f"Missing BloodWB texture: {src}")
        shutil.copy2(src, r_tex / fname)
        copied.append(fname)
    for fname in SYNC_DIFF_TEXTURES:
        src = b_tex / fname
        dst = r_tex / fname
        backup_once(dst, backup_dir, f"Textures/{fname}")
        shutil.copy2(src, dst)
        synced.append(fname)
    print(f"Copied {len(copied)} BloodWB-only DDS + synced {synced} (RTW dark UI & Bic/M1A1 preserved).")
    return {"copied": copied, "synced_diff": synced}


def transcode_wav_to_ogg(src_wav: Path, dst_ogg: Path, quality: str = "8") -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    cmd = [
        ffmpeg, "-y", "-loglevel", "error",
        "-i", str(src_wav),
        "-c:a", "libvorbis", "-q:a", quality,
        str(dst_ogg),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed on {src_wav}: {res.stderr}")
    return True


def step_merge_audio(blood_dir: Path, rtw_dir: Path, ogg_quality: str = "8") -> dict:
    print("\n" + "=" * 72)
    print(f"PHASE 2.4: AUDIO MERGE & HIGH-QUALITY OGG SLIMMING (libvorbis -q:a {ogg_quality})")
    print("=" * 72)
    b_mus, r_mus = blood_dir / "Music", rtw_dir / "Music"
    b_snd, r_snd = blood_dir / "Sounds", rtw_dir / "Sounds"
    has_ffmpeg = shutil.which("ffmpeg") is not None
    print(f"ffmpeg available: {has_ffmpeg}")

    result: dict = {"ffmpeg": has_ffmpeg, "music_added": [], "sounds_ogg_copied": [], "sounds_wav_converted": []}

    # 1. Music: Soundtrack.wav -> Soundtrack.ogg
    st_wav = b_mus / "Soundtrack.wav"
    if has_ffmpeg:
        st_ogg = r_mus / "Soundtrack.ogg"
        transcode_wav_to_ogg(st_wav, st_ogg, quality=ogg_quality)
        result["music_added"].append(
            {"source": st_wav.name, "target": st_ogg.name, "src_bytes": st_wav.stat().st_size, "dst_bytes": st_ogg.stat().st_size}
        )
        print(f"  [MUSIC]  Soundtrack.wav ({st_wav.stat().st_size/1e6:.2f}MB) -> Soundtrack.ogg ({st_ogg.stat().st_size/1e6:.2f}MB)")
    else:
        shutil.copy2(st_wav, r_mus / "Soundtrack.wav")
        result["music_added"].append({"source": st_wav.name, "target": "Soundtrack.wav", "fallback": True})

    # 2. Sounds: copy all 36 native .ogg files byte-for-byte
    for p in sorted(b_snd.glob("*.ogg")):
        shutil.copy2(p, r_snd / p.name)
        result["sounds_ogg_copied"].append(p.name)
    print(f"  [SOUNDS] Copied {len(result['sounds_ogg_copied'])} native .ogg files losslessly.")

    # 3. Sounds: transcode 13 unique weapon/instrument .wav files -> .ogg
    total_wav_bytes = 0
    total_ogg_bytes = 0
    for fname in BLOODWB_UNIQUE_WAV_SOUNDS:
        src = b_snd / fname
        total_wav_bytes += src.stat().st_size
        if has_ffmpeg:
            dst = r_snd / (src.stem + ".ogg")
            transcode_wav_to_ogg(src, dst, quality=ogg_quality)
            total_ogg_bytes += dst.stat().st_size
            result["sounds_wav_converted"].append({"source": fname, "target": dst.name})
        else:
            dst = r_snd / fname
            shutil.copy2(src, dst)
            total_ogg_bytes += dst.stat().st_size
            result["sounds_wav_converted"].append({"source": fname, "target": dst.name, "fallback": True})
    print(
        f"  [SOUNDS] Processed {len(result['sounds_wav_converted'])} unique weapon/instrument WAVs: "
        f"{total_wav_bytes/1e6:.2f}MB -> {total_ogg_bytes/1e6:.2f}MB"
    )
    return result


def step_update_module_ini(rtw_dir: Path, backup_dir: Path) -> dict:
    print("\n" + "=" * 72)
    print("PHASE 2.5: UPDATE module.ini RESOURCE MANIFEST (24/24 BRFs)")
    print("=" * 72)
    ini_path = rtw_dir / "module.ini"
    backup_once(ini_path, backup_dir, "module.ini")

    lines = ini_path.read_text(encoding="utf-8-sig").splitlines()
    cleaned = []
    for line in lines:
        if re.match(r"^\s*load_mod_resource\s*=", line, re.IGNORECASE):
            continue
        if line.strip() == "# RustTheWheel custom resources" or line.strip() == "# Merged RustTheWheel + BloodWB custom resources (textures -> materials -> meshes)":
            continue
        cleaned.append(line)

    # Trim trailing blank lines
    while cleaned and not cleaned[-1].strip():
        cleaned.pop()

    cleaned.append("")
    cleaned.append("# Merged RustTheWheel + BloodWB custom resources (textures -> materials -> meshes)")
    for res in FINAL_MOD_RESOURCES:
        cleaned.append(f"load_mod_resource = {res}")
    cleaned.append("")

    ini_path.write_text("\n".join(cleaned), encoding="utf-8")

    # Verify 100% manifest match
    local_brfs = sorted(p.stem for p in (rtw_dir / "Resource").glob("*.brf"))
    missing = [r for r in FINAL_MOD_RESOURCES if r.casefold() not in {b.casefold() for b in local_brfs}]
    unreg = [b for b in local_brfs if b.casefold() not in {r.casefold() for r in FINAL_MOD_RESOURCES}]
    print(f"module.ini entries={len(FINAL_MOD_RESOURCES)}, local BRFs={len(local_brfs)}, missing={missing}, unregistered={unreg}")
    if missing or unreg:
        raise RuntimeError(f"BRF manifest mismatch: missing={missing}, unregistered={unreg}")
    return {"entries": len(FINAL_MOD_RESOURCES), "local_brfs": len(local_brfs), "missing": missing, "unregistered": unreg}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bloodwb", type=Path, default=DEFAULT_BLOODWB)
    parser.add_argument("--rtw-build", type=Path, default=DEFAULT_RTW_BUILD)
    parser.add_argument("--backup-dir", type=Path, default=DEFAULT_BACKUP)
    parser.add_argument("--report-out", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--sco-audit-out", type=Path, default=DEFAULT_SCO_AUDIT)
    parser.add_argument("--ogg-quality", default="8")
    args = parser.parse_args()

    args.backup_dir.mkdir(parents=True, exist_ok=True)

    brf_res = step_merge_brfs(args.bloodwb, args.rtw_build, args.backup_dir)
    sco_res = step_merge_scos(args.bloodwb, args.rtw_build, args.backup_dir, args.sco_audit_out)
    tex_res = step_merge_textures(args.bloodwb, args.rtw_build, args.backup_dir)
    aud_res = step_merge_audio(args.bloodwb, args.rtw_build, ogg_quality=args.ogg_quality)
    ini_res = step_update_module_ini(args.rtw_build, args.backup_dir)

    full_report = {
        "brf": brf_res,
        "sco": sco_res,
        "textures": tex_res,
        "audio": aud_res,
        "module_ini": ini_res,
    }
    args.report_out.parent.mkdir(parents=True, exist_ok=True)
    args.report_out.write_text(json.dumps(full_report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n" + "=" * 72)
    print(f"PHASE 2 ASSET MERGE COMPLETE! Report saved to: {args.report_out}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
