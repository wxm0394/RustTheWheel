#!/usr/bin/env python3
"""
Runner script to execute process_factions.py with the RTW module_factions.py
"""
import sys
import os

# Add the module_system_1174 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'module_system_1174'))

# Add the build directory to the path so module_factions can be imported
sys.path.insert(0, os.path.dirname(__file__))

# Set the export_dir to the build directory
import module_info
module_info.export_dir = os.path.dirname(__file__) + "/"

# Now import and run process_factions
import process_factions

print("Done!")