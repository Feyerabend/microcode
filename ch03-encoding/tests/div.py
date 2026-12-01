#!/usr/bin/env python3
"""
div.ma in both encodings against Python's own division, unsigned, 16
bits; a divisor of 0 must give a quotient of ffff and the dividend as the
remainder. For a divisor from 1 to 0x8000 the horizontal encoding must
take 85 + ones(dividend) + 2 * ones(quotient) cycles, as in chapter 2.

    python3 tests/div.py      (from the chapter folder, after make)
"""
import re
import subprocess
import sys

def run(flags, hexfile, a, b):
    out = subprocess.run(["./micro", *flags, hexfile, f"r0={a}", f"r1={b}"],
                         capture_output=True, text=True, check=True).stdout
    regs = dict(re.findall(r"r([0-7])=([0-9a-f]{4})", out.splitlines()[-1]))
    cycles = int(re.search(r"after (\d+) cycles", out).group(1))
    return int(regs["2"], 16), int(regs["3"], 16), cycles

edges = [0, 1, 2, 3, 7, 255, 256, 0x7fff, 0x8000, 0x8001, 0xfffe, 0xffff]
dividends = edges + list(range(0, 65536, 2311))
divisors = edges + list(range(1, 300, 13)) + [40000, 60000]
bad = n = 0
seen = {"horizontal": set(), "vertical": set()}
for a in dividends:
    for b in divisors:
        want = (0xffff, a) if b == 0 else (a // b, a % b)
        for name, flags, hexfile in [("horizontal", [], "build/div.hex"),
                                     ("vertical", ["-v"], "build/div.v.hex")]:
            q, r, cycles = run(flags, hexfile, a, b)
            seen[name].add(cycles)
            n += 1
            if (q, r) != want:
                print(f"FAIL: {name}: {a} / {b}: got {q} r {r}, want {want}")
                bad += 1
            if name == "horizontal" and 1 <= b <= 0x8000:
                t = 85 + bin(a).count("1") + 2 * bin(a // b).count("1")
                if cycles != t:
                    print(f"FAIL: {a} / {b}: {cycles} cycles, want {t}")
                    bad += 1
h, v = seen["horizontal"], seen["vertical"]
print(f"div: {n} divisions checked; horizontal {min(h)} to {max(h)} cycles, "
      f"vertical {min(v)} to {max(v)}")
sys.exit(1 if bad else 0)
