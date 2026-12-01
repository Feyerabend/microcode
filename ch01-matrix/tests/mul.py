#!/usr/bin/env python3
"""
mul.hex against Python's own multiplication, and its time against the
formula of chapter 1: 3 + 3*len(b) + ones(b) cycles, where len(b) is the
number of bits in the multiplier and ones(b) how many of them are 1.

    python3 tests/mul.py      (from the chapter folder, after make)
"""
import re
import subprocess
import sys

def run(a, b):
    out = subprocess.run(["./micro", "samples/mul.hex", f"r0={a}", f"r1={b}"],
                         capture_output=True, text=True, check=True).stdout
    cycles = int(re.search(r"after (\d+) cycles", out).group(1))
    r2 = int(re.search(r"r2=([0-9a-f]{4})", out).group(1), 16)
    return r2, cycles

multipliers = list(range(0, 1024)) + [0x7fff, 0x8000, 0xaaaa, 0x5555, 0xffff]
multiplicands = [0, 1, 13, 255, 0x1234, 0xffff]
bad = 0
for a in multiplicands:
    for b in multipliers:
        r2, cycles = run(a, b)
        want = 3 + 3 * b.bit_length() + bin(b).count("1")
        if r2 != (a * b) & 0xffff or cycles != want:
            print(f"FAIL: {a} * {b}: r2={r2} in {cycles} cycles, "
                  f"want {(a * b) & 0xffff} in {want}")
            bad += 1
print(f"mul: {len(multiplicands) * len(multipliers)} products checked")
sys.exit(1 if bad else 0)
