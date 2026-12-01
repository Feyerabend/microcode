#!/usr/bin/env python3
"""
micro.v and micro.c must be the same machine: for every program of the
suite and every sample, the same standard output, the same standard
error, the same exit status, and the same number of cycles.

    python3 tests/same.py      (from the chapter folder, after make)
"""
import os
import re
import subprocess
import sys

def programs():
    for d in ("suite", "samples"):
        for f in sorted(os.listdir(f"macro/{d}")):
            if f.endswith(".asm"):
                name = f[:-4]
                out = f"build/{d}-{name}.vm"
                subprocess.run([sys.executable, "asm.py", f"{d}/{f}",
                                os.path.join("..", out)], cwd="macro", check=True)
                yield f"{d}/{name}", out

def run(command):
    p = subprocess.run(command, capture_output=True, stdin=subprocess.DEVNULL)
    err = p.stderr.decode("latin-1")
    m = re.search(r"^(\d+) cycles, \d+ instructions$|^cycles (\d+)$", err, re.M)
    cycles = int(m[1] or m[2]) if m else None
    err = re.sub(r"^(\d+ cycles, \d+ instructions|cycles \d+|op .*)\n", "", err, flags=re.M)
    return p.stdout, err, p.returncode, cycles

bad = n = total = 0
for name, vm in programs():
    c = run(["./micro", "-s", "build/interp.hex", vm])
    v = run([sys.executable, "vrun.py", "-c", "build/interp.hex", vm])
    n += 1
    total += c[3] or 0
    if c != v:
        bad += 1
        print(f"FAIL {name}:\n  C:       {c!r:.300}\n  Verilog: {v!r:.300}")
print(f"same: {n - bad} of {n} programs the same in C and Verilog, "
      f"{total} cycles in all")
sys.exit(1 if bad else 0)
