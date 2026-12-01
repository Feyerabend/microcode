#!/usr/bin/env python3
"""
The table in the book (chapter 2): how long div.ma takes, for a few divisions.

    python3 measure/cycles.py      (from the chapter folder, after make)
"""
import re
import subprocess

print(f"{'dividend':>8}  {'divisor':>7}  {'quotient':>8}  {'cycles':>6}")
for a, b in [(0, 1), (1, 1), (100, 7), (65535, 1), (65535, 255),
             (65535, 0x8000), (65535, 0x8001), (65535, 65535), (5, 0)]:
    out = subprocess.run(["./micro", "build/div.hex", f"r0={a}", f"r1={b}"],
                         capture_output=True, text=True, check=True).stdout
    q = int(re.search(r"r2=([0-9a-f]{4})", out.splitlines()[-1])[1], 16)
    cycles = re.search(r"after (\d+) cycles", out)[1]
    print(f"{a:>8}  {b:>7}  {q:>8}  {cycles:>6}")
