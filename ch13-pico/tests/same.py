#!/usr/bin/env python3
"""
The two ways of running the machine must be one machine: on every sample
program of Growing a Machine, micro and micro -p print the same, halt
with the same status, and count the same micro-cycles and instructions;
and what they print is what the program prints on every other
implementation.

    python3 tests/same.py      (from the chapter folder, after make)
"""
import os
import subprocess
import sys

names = sorted(f[:-4] for f in os.listdir("macro/samples") if f.endswith(".asm"))
bad = 0
for name in names:
    program = f"build/{name}.vm"
    runs = [subprocess.run(["./micro", "-s"] + flag + ["build/interp.hex", program],
                           capture_output=True, stdin=subprocess.DEVNULL)
            for flag in ([], ["-p"])]
    with open(f"macro/samples/{name}.out", "rb") as f:
        want = f.read()
    w, d = runs
    if (w.returncode, w.stdout, w.stderr) != (d.returncode, d.stdout, d.stderr) \
            or w.returncode != 0 or w.stdout != want:
        print(f"FAIL {name}: {w.returncode} {d.returncode} {w.stderr!r} {d.stderr!r}")
        bad += 1
print(f"same: {len(names) - bad} of {len(names)} the same both ways, and right")
sys.exit(1 if bad else 0)
