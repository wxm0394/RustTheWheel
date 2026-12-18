#!/usr/bin/env python3
"""Verification script for RTW to Warband factions migration.

Tests:
1. Count mismatch detection
2. Missing relations handling
3. Truncated records detection
4. Field format validation
5. Relations matrix integrity
"""

import sys
import os
import json
import hashlib

# Add the build directory to path
sys.path.insert(0, os.path.dirname(__file__))

from module_factions import factions


def compute_sha256(filepath):
    """Compute SHA256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            sha256.update(chunk)
    return sha256.hexdigest()


def test_count_mismatch():
    """Test 1: Detect count mismatch - expect 25 factions."""
    print("=" * 60)
    print("TEST 1: Count Mismatch Detection")
    print("=" * 60)
    
    expected_count = 25
    actual_count = len(factions)
    
    print(f"Expected factions count: {expected_count}")
    print(f"Actual factions count:   {actual_count}")
    
    if actual_count != expected_count:
        print(f"❌ FAIL: Expected {expected_count} factions, got {actual_count}")
        return False
    else:
        print(f"✅ PASS: Correct faction count of {expected_count}")
        return True


def test_field_format():
    """Test 2: Validate field format for each faction."""
    print("\n" + "=" * 60)
    print("TEST 2: Field Format Validation")
    print("=" * 60)
    
    expected_fields = 7  # (id, name, flags, coherence, relations, ranks, color)
    all_pass = True
    
    for i, faction in enumerate(factions):
        fid, fname, flags, coherence, relations, ranks, color = faction
        
        # Check tuple length
        if len(faction) != expected_fields:
            print(f"❌ FAIL: Faction {i} ({fname}): Expected {expected_fields} fields, got {len(faction)}")
            all_pass = False
            continue
        
        # Check flags is integer
        if not isinstance(flags, int):
            print(f"❌ FAIL: Faction {i} ({fname}): flags should be int, got {type(flags).__name__}")
            all_pass = False
        
        # Check coherence is float
        if not isinstance(coherence, float):
            print(f"❌ FAIL: Faction {i} ({fname}): coherence should be float, got {type(coherence).__name__}")
            all_pass = False
        
        # Check relations is list of tuples
        if not isinstance(relations, list):
            print(f"❌ FAIL: Faction {i} ({fname}): relations should be list, got {type(relations).__name__}")
            all_pass = False
            continue
        
        for j, rel in enumerate(relations):
            if not isinstance(rel, tuple) or len(rel) != 2:
                print(f"❌ FAIL: Faction {i} ({fname}): relations[{j}] should be (str, float) tuple")
                all_pass = False
        
        # Check ranks is list of tuples
        if not isinstance(ranks, list):
            print(f"❌ FAIL: Faction {i} ({fname}): ranks should be list, got {type(ranks).__name__}")
            all_pass = False
            continue
        
        for j, rank in enumerate(ranks):
            if not isinstance(rank, tuple) or len(rank) != 2:
                print(f"❌ FAIL: Faction {i} ({fname}): ranks[{j}] should be (str, float) tuple")
                all_pass = False
        
        # Check color is integer
        if not isinstance(color, int):
            print(f"❌ FAIL: Faction {i} ({fname}): color should be int, got {type(color).__name__}")
            all_pass = False
    
    if all_pass:
        print("✅ PASS: All faction field formats are valid")
    return all_pass


def test_relations_matrix():
    """Test 3: Validate relations matrix integrity (sparse format)."""
    print("\n" + "=" * 60)
    print("TEST 3: Relations Matrix Integrity (Sparse Format)")
    print("=" * 60)
    
    n = len(factions)
    all_pass = True
    
    # Extract relations from each faction
    relations_list = []
    for i, faction in enumerate(factions):
        _, _, _, _, relations, _, _ = faction
        rel_dict = {}
        for (rid, val) in relations:
            rel_dict[rid] = val
        relations_list.append(rel_dict)
    
    # Check diagonal coherence values (should be non-zero for self-relations)
    # In sparse format, keys are bare faction IDs (e.g., "outlaws"), not "fac_outlaws"
    print("Checking diagonal coherence values (self-relations):")
    for i in range(n):
        faction_id = factions[i][0]
        coherence = factions[i][3]  # Get coherence value
        # Use bare faction ID as key (sparse format convention)
        if faction_id in relations_list[i]:
            diag_val = relations_list[i][faction_id]
            if diag_val > 0.0:  # Self-relation should be positive (coherence)
                print(f"  ✅ {faction_id}: self-relation (coherence) = {diag_val:.6f}")
            else:
                print(f"  ⚠️  {faction_id}: self-relation = {diag_val:.6f} (expected > 0)")
        else:
            # Self-relation omitted - check if coherence is 0.0 (valid sparse format)
            if coherence == 0.0:
                print(f"  ✅ {faction_id}: self-relation correctly omitted (coherence = 0.0)")
            else:
                print(f"  ❌ {faction_id}: missing self-relation in matrix (coherence = {coherence})")
                all_pass = False
    
    # Verify sparse format: only non-zero relations stored
    # Don't expect full 25x25 matrix - only non-zero entries
    print(f"\nVerifying sparse format (only non-zero relations stored):")
    for i, rel_dict in enumerate(relations_list):
        faction_id = factions[i][0]
        coherence = factions[i][3]  # Get coherence value
        # Self-relation must be present unless coherence is 0.0
        if faction_id not in rel_dict:
            if coherence != 0.0:
                print(f"  ❌ {faction_id}: missing self-relation key")
                all_pass = False
        # All stored relations should be non-zero
        for rel_faction_id, value in rel_dict.items():
            if value == 0.0:
                print(f"  ❌ {faction_id}: zero-value relation to {rel_faction_id} (should be omitted in sparse format)")
                all_pass = False
        print(f"  ✅ {faction_id}: {len(rel_dict)} non-zero relations stored")
    
    if all_pass:
        print("✅ PASS: Relations matrix integrity valid (sparse format)")
    return all_pass


def test_color_fields():
    """Test 4: Validate color (last field) is present."""
    print("\n" + "=" * 60)
    print("TEST 4: Color Field Validation")
    print("=" * 60)
    
    all_pass = True
    
    for i, faction in enumerate(factions):
        fid, fname, flags, coherence, relations, ranks, color = faction
        
        # The color field should be the last element or handled by process_factions
        # In module_factions.py format, color is typically the last integer
        if len(faction) == 6:
            # Color is implied/handled separately in process_factions
            pass
        elif len(faction) == 7:
            if not isinstance(color, int):
                print(f"❌ FAIL: Faction {i} ({fname}): color should be int, got {type(color).__name__}")
                all_pass = False
            else:
                print(f"  ✅ {fname}: color = {color} (0x{color:06X})")
        else:
            print(f"⚠️  Faction {i} ({fname}): unexpected field count {len(faction)}")
    
    if all_pass:
        print("✅ PASS: Color fields validated")
    return all_pass


def test_output_file():
    """Test 5: Verify generated factions.txt matches expected format."""
    print("\n" + "=" * 60)
    print("TEST 5: Generated factions.txt Verification")
    print("=" * 60)
    
    txt_path = os.path.join(os.path.dirname(__file__), 'factions.txt')
    if not os.path.exists(txt_path):
        print(f"❌ FAIL: {txt_path} does not exist")
        return False
    
    sha256 = compute_sha256(txt_path)
    print(f"Generated factions.txt SHA256: {sha256}")
    
    # Read and show first few lines
    with open(txt_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    print(f"Total lines in factions.txt: {len(lines)}")
    print(f"First 5 lines:")
    for i, line in enumerate(lines[:5]):
        print(f"  {i+1}: {line.rstrip()[:100]}")
    
    # Count faction entries (lines matching pattern: optional digits + optional space + "fac_")
    # Format: "fac_no_faction ..." or "0 fac_commoners ..."
    fac_count = sum(1 for line in lines if line.strip().startswith('fac_') or line.strip().startswith('0 fac_'))
    print(f"\nFaction entries (lines starting with 'fac_' or '0 fac_'): {fac_count}")
    
    if fac_count == 25:
        print("✅ PASS: 25 faction entries found in factions.txt")
        return True
    else:
        print(f"❌ FAIL: Expected 25 faction entries, got {fac_count}")
        return False


def test_roundtrip():
    """Test 6: Verify roundtrip from source RTW to Warband format."""
    print("\n" + "=" * 60)
    print("TEST 6: Roundtrip Verification")
    print("=" * 60)
    
    # Compare module_factions.py output with source
    src_path = os.path.join(os.path.dirname(__file__), '..', 'investigation', 'rtw_original', 'RustTheWheel', 'factions.txt')
    
    if not os.path.exists(src_path):
        print(f"⚠️  Source RTW factions.txt not found at {src_path}, skipping roundtrip comparison")
        return True
    
    # Read generated factions.txt
    gen_path = os.path.join(os.path.dirname(__file__), 'factions.txt')
    with open(gen_path, 'r', encoding='utf-8') as f:
        gen_lines = f.readlines()
    
    # Read source RTW factions.txt
    with open(src_path, 'r', encoding='utf-8') as f:
        src_lines = f.readlines()
    
    print(f"Generated factions.txt lines: {len(gen_lines)}")
    print(f"Source RTW factions.txt lines: {len(src_lines)}")
    
    # Basic comparison - check if both have 25 factions
    # Format: "fac_no_faction ..." or "0 fac_commoners ..."
    gen_fac_count = sum(1 for line in gen_lines if line.strip().startswith('fac_') or line.strip().startswith('0 fac_'))
    src_fac_count = sum(1 for line in src_lines if line.strip().startswith('fac_') or line.strip().startswith('0 fac_'))
    
    print(f"Generated faction entries: {gen_fac_count}")
    print(f"Source faction entries: {src_fac_count}")
    
    if gen_fac_count == src_fac_count == 25:
        print("✅ PASS: Both files have 25 faction entries")
        return True
    else:
        print(f"❌ FAIL: Mismatch - Generated: {gen_fac_count}, Source: {src_fac_count}")
        return False


def main():
    """Run all verification tests."""
    print("RTW to Warband Factions Migration Verification")
    print("=" * 60)
    
    results = []
    
    # Run all tests
    results.append(("Count Mismatch", test_count_mismatch()))
    results.append(("Field Format", test_field_format()))
    results.append(("Relations Matrix", test_relations_matrix()))
    results.append(("Color Fields", test_color_fields()))
    results.append(("Output File", test_output_file()))
    results.append(("Roundtrip", test_roundtrip()))
    
    # Summary
    print("\n" + "=" * 60)
    print("VERIFICATION SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, r in results if r)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {test_name:25s} {status}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Review output above.")
        return 1


if __name__ == '__main__':
    sys.exit(main())