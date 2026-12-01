#!/usr/bin/env python3
"""
The tables in the book (chapter 9): how much of Smalltalk-80 the microcode does
itself, for the tests of st/Bench.st, from micro -s.

Two microprograms: blue.ma as it is, and a variant that leaves the
extended bytecodes 128-130 to the host (made from blue.ma here, by sending
those three entries to the escape). An escape is counted, not timed: the
host's work is not in the micro-cycles.

    python3 measure/blue.py      (from the chapter folder, after make)
"""
import re
import subprocess
import sys

KINDS = [("sends", lambda b: b >= 208 or 131 <= b <= 134),
         ("returns", lambda b: 120 <= b <= 125),
         ("special sends", lambda b: 192 <= b <= 207),
         ("arithmetic", lambda b: 176 <= b <= 191),
         ("extended", lambda b: 128 <= b <= 130),
         ("other", lambda b: True)]

def host_variant():
    src = open("samples/blue.ma").read()
    src, n = re.subn(r"\.entry group8 [012] extended\n", "", src)
    assert n == 3
    open("build/blue-host.ma", "w").write(src)
    subprocess.run([sys.executable, "masm.py", "build/blue-host.ma", "build/blue-host.hex"],
                   check=True)
    return "build/blue-host.hex"

def run(hexfile, test):
    p = subprocess.run(["./micro", "-s", hexfile, "build/bench.bm", test],
                       capture_output=True, text=True)
    cycles, n = map(int, re.search(r"^(\d+) cycles, (\d+) instructions", p.stderr, re.M).groups())
    kinds = {int(b): int(k) for b, k in re.findall(r"^escape +(\d+) +(\d+)", p.stderr, re.M)}
    return cycles, n, kinds

tests = [l.split()[1] for l in open("st/eval.txt") if l.startswith("Bench ")]
for label, hexfile in [("variant: 128-130 in the host", host_variant()),
                       ("blue.ma: 128-130 in microcode", "build/blue.hex")]:
    print(label)
    print(f"  {'test':<14} {'bytecodes':>9} {'escapes':>8} {'in microcode':>13} {'cycles':>8}")
    total = [0, 0, 0]
    kinds = {}
    for t in tests:
        cycles, n, k = run(hexfile, t)
        e = sum(k.values())
        total = [total[0] + n, total[1] + e, total[2] + cycles]
        for b, c in k.items():
            kinds[b] = kinds.get(b, 0) + c
        print(f"  {t:<14} {n:>9} {e:>8} {100 * (n - e) / n:>12.1f}% {cycles:>8}")
    n, e, cycles = total
    print(f"  {'all':<14} {n:>9} {e:>8} {100 * (n - e) / n:>12.1f}% {cycles:>8}")
    print("  escapes:", ", ".join(
        f"{name} {sum(c for b, c in kinds.items() if test(b) and not any(t2(b) for _, t2 in KINDS[:i]))}"
        for i, (name, test) in enumerate(KINDS)))
    print()
