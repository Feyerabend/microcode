#!/usr/bin/env python3
"""
The tables in the book (chapter 7): what the display leaves for the emulator.

1. The samples fib and enkel-sieve, with no display, and with a display
   whose line lasts L cycles (38 words at one per 5 cycles, at the end of
   each line). L = 224 is the Alto's: a line every 38 microseconds and a
   word every 0.8, in cycles of 170 nanoseconds.
2. Where the emulator gives up the processor: interp.ma as it is, and
   without '; task' in the division loop, or at the fetch, on
   basal-extremes (which prints and divides) and fib.

    python3 measure/display.py      (from the chapter folder, after make)
"""
import os
import re
import subprocess
import sys

def vm(name):
    out = f"build/{name}.vm"
    subprocess.run([sys.executable, "asm.py", f"samples/{name}.asm",
                    os.path.join("..", out)], cwd="macro", check=True)
    return out

def run(hexfile, program, line=None):
    args = ["./micro", "-s"] + (["-P", "5", "-L", str(line)] if line else [])
    p = subprocess.run(args + [hexfile, program], capture_output=True, text=True)
    total = int(re.search(r"^(\d+) cycles", p.stderr, re.M)[1])
    tasks = {int(t): int(c) for t, c in re.findall(r"^task (\d)\s+(\d+)", p.stderr, re.M)}
    d = re.search(r"(\d+) late, (\d+) wrong, (\d+) lost; longest wait (\d+)", p.stderr)
    late, wrong, lost, wait = (int(x) for x in d.groups()) if d else (0, 0, 0, 0)
    return total, tasks, late, wait

def variant(name, pattern):
    src = open("samples/interp.ma").read()
    new, n = re.subn(pattern, "", src)
    assert n >= 1, pattern
    open(f"build/{name}.ma", "w").write(new)
    subprocess.run([sys.executable, "masm.py", f"build/{name}.ma", f"build/{name}.hex"],
                   check=True)
    return f"build/{name}.hex"

print(f"{'program':<12} {'line':>6} {'cycles':>9} {'emulator':>9} {'display':>8} "
      f"{'slower':>7} {'late':>5}")
for name in ["fib", "enkel-sieve"]:
    program = vm(name)
    base, _, _, _ = run("build/interp.hex", program)
    for line in [None, 1792, 896, 448, 299, 224]:
        total, tasks, late, _ = run("build/interp.hex", program, line)
        emu = 100 * tasks.get(0, 0) / total
        print(f"{name:<12} {line or 'none':>6} {total:>9} {emu:>8.1f}% "
              f"{100 - emu:>7.1f}% {total / base:>7.2f} {late:>5}")

print()
variants = [("as it is", "build/interp.hex"),
            ("no task in divu", variant("nodivu",
                r"(?<=dv_next: k <- k - 1; if NZ goto dv_loop); task")),
            ("no task at fetch", variant("nofetch",
                r"(?<=if C goto t_runoff); task"))]
print(f"{'emulator':<18} {'program':<15} {'late':>5} {'longest wait':>13}")
for label, hexfile in variants:
    for name in ["basal-extremes", "fib"]:
        _, _, late, wait = run(hexfile, vm(name), 224)
        print(f"{label:<18} {name:<15} {late:>5} {wait:>13}")
