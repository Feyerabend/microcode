#!/usr/bin/env python3
"""
The microcoded Lantern must give what Lantern gives: each test of
lisp/programs.lisp, run from lisp/image.lm, must print the value Lantern
printed for it (lisp/expected.txt, written by lisp/dump.py from Lantern
itself), and stop with status 0. The three error tests must stop with
status 1 and the right message.

    python3 tests/lisp.py      (from the chapter folder, after make)
"""
import subprocess
import sys

ERRORS = {"test-not-a-list": "error: not a list",
          "test-not-a-number": "error: not a number",
          "test-overflow": "error: fixnum overflow"}

def run(test):
    p = subprocess.run(["./micro", "build/lisp.hex", "lisp/image.lm", test],
                       capture_output=True, text=True)
    return p.stdout.strip(), p.stderr.strip(), p.returncode

bad = n = 0
for line in open("lisp/expected.txt"):
    test, want = line.rstrip("\n").split(" ", 1)
    out, err, status = run(test)
    n += 1
    if (out, err, status) != (want, "", 0):
        print(f"FAIL {test}: {out!r} {err!r} status {status}, want {want!r}")
        bad += 1
for test, message in ERRORS.items():
    out, err, status = run(test)
    n += 1
    if (out, err, status) != ("", message, 1):
        print(f"FAIL {test}: {out!r} {err!r} status {status}, want {message!r}")
        bad += 1
print(f"lisp: {n - bad} of {n} tests as Lantern gives them")
sys.exit(1 if bad else 0)
