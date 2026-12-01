#!/usr/bin/env python3
"""
The cycle table in the book (chapter 6): each sample program on grow's hardwired
circuit (grow/cpu.v, under Icarus) and on the microcoded machine (whose
cycles micro.c and micro.v agree on, tests/same.py).

    python3 measure/speed.py      (from the chapter folder, after make)
"""
import os
import re
import subprocess
import sys

def cycles(command):
    p = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    m = re.search(r"^cycles (\d+)$|^(\d+) cycles", p.stderr, re.M)
    return int(m[1] or m[2])

names = sorted(f[:-4] for f in os.listdir("macro/samples") if f.endswith(".asm"))
print(f"{'program':<26} {'hardwired':>10} {'microcoded':>11} {'ratio':>6}")
th = tm = 0
for name in names:
    vm = f"build/samples-{name}.vm"
    if not os.path.exists(vm):
        subprocess.run([sys.executable, "asm.py", f"samples/{name}.asm",
                        os.path.join("..", vm)], cwd="macro", check=True)
    h = cycles([sys.executable, "grow/vrun.py", "-c", vm])
    m = cycles(["./micro", "-s", "build/interp.hex", vm])
    th, tm = th + h, tm + m
    print(f"{name:<26} {h:>10} {m:>11} {m / h:>6.1f}")
print(f"{'all':<26} {th:>10} {tm:>11} {tm / th:>6.1f}")
