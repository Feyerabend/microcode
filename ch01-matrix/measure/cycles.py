#!/usr/bin/env python3
"""
The table in the book (chapter 1): how long mul.hex takes, by multiplier.

    python3 measure/cycles.py      (from the chapter folder, after make)
"""
import re
import subprocess

print(f"{'multiplier':>10}  {'bits':>4}  {'ones':>4}  {'cycles':>6}")
for b in [0, 1, 2, 3, 11, 255, 256, 0x5555, 0x8000, 0xffff]:
    out = subprocess.run(["./micro", "samples/mul.hex", "r0=13", f"r1={b}"],
                         capture_output=True, text=True, check=True).stdout
    cycles = re.search(r"after (\d+) cycles", out).group(1)
    print(f"{b:>10}  {b.bit_length():>4}  {bin(b).count('1'):>4}  {cycles:>6}")
