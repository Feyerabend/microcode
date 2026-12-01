#!/usr/bin/env python3
"""
The microcoded Smalltalk must give what Balloon gives: for each line
'Bench test ==> value' of st/eval.txt (values that Balloon's own
TestRunner has checked, see `make balloon`), micro with blue.ma must print
that value, as printString would, and stop with status 0.

    python3 tests/blue.py [microprogram.hex]      (from the chapter folder, after make)
"""
import subprocess
import sys

hexfile = sys.argv[1] if len(sys.argv) > 1 else "build/blue.hex"
bad = n = 0
for line in open("st/eval.txt"):
    if not line.startswith("Bench "):
        continue
    expr, want = line.rstrip("\n").split(" ==> ")
    test = expr.split()[1]
    p = subprocess.run(["./micro", hexfile, "build/bench.bm", test],
                       capture_output=True, text=True)
    n += 1
    if (p.stdout.strip(), p.stderr, p.returncode) != (want, "", 0):
        print(f"FAIL {test}: {p.stdout.strip()!r} {p.stderr.strip()!r} status {p.returncode}, want {want!r}")
        bad += 1
print(f"blue: {n - bad} of {n} tests as Balloon gives them ({hexfile})")
sys.exit(1 if bad else 0)
