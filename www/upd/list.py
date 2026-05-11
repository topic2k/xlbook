#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
list.py - Simple directory listing script for ATLogger Update Archive.
Returns a JSON array of all setup files found in the current directory.
"""
import os
import json
import re

print("Content-Type: application/json")
print("Cache-Control: no-cache, must-revalidate")
print() # End of headers

# Pattern to match ATLogger setup files
pattern = re.compile(r'ATLogger-.*-Setup\.exe', re.I)
variant_pattern = re.compile(r'ATLogger_.*\.exe', re.I)

files = []
try:
    for f in os.listdir('.'):
        if os.path.isfile(f):
            if pattern.match(f) or variant_pattern.match(f):
                files.append(f)
except Exception as e:
    # On error return empty list
    pass

print(json.dumps(files))
