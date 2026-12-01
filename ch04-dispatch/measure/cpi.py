#!/usr/bin/env python3
"""
The tables in the book (chapter 4): micro-cycles per macro instruction, for the
sample programs of Growing a Machine (macro/samples), from micro -s.

Each instruction is counted from the cycle that fetches it (the dispatch)
up to the fetch of the next one.

    python3 measure/cpi.py      (from the chapter folder, after make)
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, "macro")
import isa                                          # noqa: E402

NAMES = {code: name for code, name, _ in isa.INSTRUCTIONS}

def run(name):
    program = f"build/{name}.vm"
    subprocess.run([sys.executable, "asm.py", f"samples/{name}.asm",
                    os.path.join("..", program)], cwd="macro", check=True)
    p = subprocess.run(["./micro", "-s", "build/interp.hex", program],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    stats = {}
    for line in p.stderr.splitlines():
        m = re.match(r"op +(\d+)\+? +(\d+) +(\d+)", line)
        if m:
            stats[int(m[1])] = (int(m[2]), int(m[3]))
    return stats

samples = sorted(f[:-4] for f in os.listdir("macro/samples") if f.endswith(".asm"))
total = {}
print(f"{'program':<26} {'instructions':>12} {'cycles':>9} {'per instr.':>10}")
for name in samples:
    stats = run(name)
    n = sum(c for c, _ in stats.values())
    cyc = sum(c for _, c in stats.values())
    print(f"{name:<26} {n:>12} {cyc:>9} {cyc / n:>10.1f}")
    for op, (c, k) in stats.items():
        tc, tk = total.get(op, (0, 0))
        total[op] = (tc + c, tk + k)
n = sum(c for c, _ in total.values())
cyc = sum(k for _, k in total.values())
print(f"{'all':<26} {n:>12} {cyc:>9} {cyc / n:>10.1f}")
print()
print(f"{'instruction':<12} {'count':>8} {'share':>6} {'cycles':>9} {'each':>7} {'of time':>8}")
for op, (c, k) in sorted(total.items(), key=lambda x: -x[1][1]):
    print(f"{NAMES.get(op, op):<12} {c:>8} {100 * c / n:>5.1f}% {k:>9} "
          f"{k / c:>7.1f} {100 * k / cyc:>7.1f}%")
