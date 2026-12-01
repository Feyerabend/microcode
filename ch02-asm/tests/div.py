#!/usr/bin/env python3
"""
div.ma against Python's own division, unsigned, 16 bits; a divisor of 0
must give a quotient of ffff and the dividend as the remainder. For a
divisor from 1 to 0x8000 the remainder never needs 17 bits, and the time
must be 85 + ones(dividend) + 2 * ones(quotient) cycles.

    python3 tests/div.py      (from the chapter folder, after make)
"""
import re
import subprocess
import sys

def run(a, b):
    out = subprocess.run(["./micro", "build/div.hex", f"r0={a}", f"r1={b}"],
                         capture_output=True, text=True, check=True).stdout
    regs = dict(re.findall(r"r([0-7])=([0-9a-f]{4})", out.splitlines()[-1]))
    cycles = int(re.search(r"after (\d+) cycles", out).group(1))
    return int(regs["2"], 16), int(regs["3"], 16), cycles

edges = [0, 1, 2, 3, 7, 255, 256, 0x7fff, 0x8000, 0x8001, 0xfffe, 0xffff]
dividends = edges + list(range(0, 65536, 997))
divisors = edges + list(range(1, 300, 7)) + [40000, 60000]
bad, seen = 0, set()
for a in dividends:
    for b in divisors:
        q, r, cycles = run(a, b)
        want = (0xffff, a) if b == 0 else (a // b, a % b)
        seen.add(cycles)
        if 1 <= b <= 0x8000:
            t = 85 + bin(a).count("1") + 2 * bin(a // b).count("1")
            if cycles != t:
                print(f"FAIL: {a} / {b}: {cycles} cycles, want {t}")
                bad += 1
        if (q, r) != want:
            print(f"FAIL: {a} / {b}: got {q} r {r}, want {want[0]} r {want[1]}")
            bad += 1
print(f"div: {len(dividends) * len(divisors)} divisions checked, "
      f"{min(seen)} to {max(seen)} cycles")
sys.exit(1 if bad else 0)
