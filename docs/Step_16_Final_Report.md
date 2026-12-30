# Step 16: Opcode Pre-Check Phase Complete

## Overview
All 26 test cases (A-V) in `tools/test_scanner.py` are now passing. The migration plan behaviors have been fully verified and documented.

## 1. Test Suite Status
- **All 26 tests (A-V) passing** after fixes to `scan_rtw_opcodes.py` and `test_scanner.py`
- Tests A-P: Pre-existing tests, all passing
- Tests Q-V: Added and fixed as part of this migration workflow
- Test runner `__main__` block now executes all 26 tests successfully

## 2. Scanner Condition Fix
- **Critical fix**: Changed `if known_opcodes and ...` to `if known_opcodes is not None and ...`
- Added `elif known_opcodes is None: pass` for backward compatibility
- This properly distinguishes:
  - `known_opcodes=None` (default): No filtering, backward compatible
  - `known_opcodes=set()`: All opcodes flagged as unknown, still counted in base_usage
- Resolved Test Q (empty known_opcodes → file_success=False but opcode still counted) and Test U (modifier bit patterns)

## 3. Opcode Classification (329 Unique Opcodes Used in RTW)
| Category | Count | Percentage |
|----------|-------|------------|
| **Unchanged** | 327 | 99.4% |
| **Changed** | 2 | 0.6% |
| **Removed** | 0 | 0% |
| **Not in Table** | 0 | 0% |

## 4. Changed Opcodes (Value Shift)
| Old Opcode | New Opcode | Name | RTW Usage Count | Scripts Affected |
|------------|------------|------|-----------------|------------------|
| 715 | 716 | `position_transform_position_to_parent` | 13 | 8 scripts |
| 716 | 717 | `position_transform_position_to_local` | 4 | 4 scripts |

**Root Cause**: New opcode 713 (`get_sq_distance_between_positions_in_meters`) inserted in Warband 1.174, shifting subsequent opcodes by +1.

## 5. Modifier Retention Verification
- Both changed opcodes (715, 716) use **no modifier bits** in RTW (all raw = base opcode)
- Parameters: 3 integers each (destination, source1, source2)
- NEG (0x80000000) and THIS_OR_NEXT (0x40000000) modifiers properly preserved in scanner
- Test U confirmed: `neg=2, this_or_next=1` for 2 statements with modifier bits

## 6. Opcode 713 Investigation
- **Opcode 713** (`position_is_behind_position`) is **NOT used in RTW** (count: 0)
- In Warband 1.174, opcode 713 is reassigned to new opcode `get_sq_distance_between_positions_in_meters`
- This insertion is the root cause of the +1 shift for opcodes 715→716 and 716→717
- No RTW scripts reference opcode 713 in opcode position

## 7. Migration Plan Summary
- **329 RTW base opcodes** identified and mapped to Warband 1.174 equivalents
- **100% coverage**: All 329 opcodes found in the identification table
- **0 unknown opcodes**: No opcodes flagged as unknown in successful scans
- **0 removed opcodes**: No RTW opcodes removed in Warband 1.174 that were used in RTW
- **Scanner now handles known_opcodes parameter correctly**: Distinguishes None (no filtering) from set() (all flagged)
- **All 26 test cases passing**: Tests A-V verify scanner behaviors from opcode positioning to modifier retention