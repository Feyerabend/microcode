#!/usr/bin/env python3
"""
mul.ma in both encodings against Python's own multiplication, and their
times against the formulas of chapters 1 and 3:

    horizontal  3 + 3*bits(b) + ones(b)
    vertical    4 + 6*bits(b) + ones(b)

    python3 tests/mul.py      (from the chapter folder, after make)
"""
import re
import subprocess
import sys

def run(flags, hexfile, a, b):
    out = subprocess.run(["./micro", *flags, hexfile, f"r0={a}", f"r1={b}"],
                         capture_output=True, text=True, check=True).stdout
    cycles = int(re.search(r"after (\d+) cycles", out).group(1))
    r2 = int(re.search(r"r2=([0-9a-f]{4})", out.splitlines()[-1]).group(1), 16)
    return r2, cycles

encodings = [("horizontal", [], "build/mul.hex", lambda L, k: 3 + 3 * L + k),
             ("vertical", ["-v"], "build/mul.v.hex", lambda L, k: 4 + 6 * L + k)]
multipliers = list(range(0, 300)) + [0x7fff, 0x8000, 0xaaaa, 0x5555, 0xffff]
multiplicands = [0, 1, 13, 0x1234, 0xffff]
bad = n = 0
for name, flags, hexfile, formula in encodings:
    for a in multiplicands:
        for b in multipliers:
            r2, cycles = run(flags, hexfile, a, b)
            want = formula(b.bit_length(), bin(b).count("1"))
            n += 1
            if r2 != (a * b) & 0xffff or cycles != want:
                print(f"FAIL: {name}: {a} * {b}: r2={r2} in {cycles} cycles, "
                      f"want {(a * b) & 0xffff} in {want}")
                bad += 1
print(f"mul: {n} products checked, in both encodings")
sys.exit(1 if bad else 0)
