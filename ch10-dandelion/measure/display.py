#!/usr/bin/env python3
"""
The tables in the book (chapter 10): the Alto's way and the Dandelion's way of
sharing the processor with a display, on the samples fib and enkel-sieve,
with the display at the Alto's timing (-P 5 -L 224).

  scheduler   priority: chapter 7, tasks give up the processor ('; task')
              rounds (-R): clicks of 3 cycles, click 4 of 5 the display's
  display     microcode: tasks 1 and 2 move every word (chapter 7)
              hardware (-H): the controller reads M; task 3 gives it each
              line's address

Then the emulator without its task switch at the fetch, under each
scheduler, with the hardware display.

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

def run(hexfile, program, opts):
    p = subprocess.run(["./micro", "-s", *opts, "-P", "5", "-L", "224", hexfile, program],
                       capture_output=True, text=True)
    total = int(re.search(r"^(\d+) cycles", p.stderr, re.M)[1])
    emu = int(re.search(r"^task 0\s+(\d+)", p.stderr, re.M)[1])
    late, wait = re.search(r"(\d+) late.*longest wait (\d+)", p.stderr).groups()
    return 100 * emu / total, int(late), int(wait)

def variant():
    src = open("samples/interp.ma").read()
    src, n = re.subn(r"(?<=if C goto t_runoff); task", "", src)
    assert n == 1
    open("build/nofetch.ma", "w").write(src)
    subprocess.run([sys.executable, "masm.py", "build/nofetch.ma", "build/nofetch.hex"], check=True)
    return "build/nofetch.hex"

configs = [("priority", "microcode", []), ("rounds", "microcode", ["-R"]),
           ("priority", "hardware", ["-H"]), ("rounds", "hardware", ["-R", "-H"])]
print(f"{'program':<12} {'scheduler':<9} {'display':<10} {'emulator':>9} {'late':>7} {'longest wait':>13}")
for name in ["fib", "enkel-sieve"]:
    program = vm(name)
    for sched, disp, opts in configs:
        emu, late, wait = run("build/interp.hex", program, opts)
        print(f"{name:<12} {sched:<9} {disp:<10} {emu:>8.1f}% {late:>7} {wait:>13}")
print()
nofetch = variant()
print("the emulator without '; task' at the fetch, hardware display:")
print(f"{'program':<12} {'scheduler':<9} {'emulator':>9} {'late':>7} {'longest wait':>13}")
for name in ["fib", "enkel-sieve"]:
    program = vm(name)
    for sched, opts in [("priority", ["-H"]), ("rounds", ["-R", "-H"])]:
        emu, late, wait = run(nofetch, program, opts)
        print(f"{name:<12} {sched:<9} {emu:>8.1f}% {late:>7} {wait:>13}")
