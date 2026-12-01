#!/usr/bin/env python3
"""
Run cases of the conformance suite of Growing a Machine (macro/suite,
copied from grow/ch24-metal) on the microcoded machine, and compare what
happens with the case's .expect file: standard output, then 'status N',
then standard error.

This chapter's microcode makes no checks, so it runs only the cases of
specification versions 1 and 2 in which no trap is expected. Chapter 5
runs them all.

    python3 tests/suite.py [NAME ...]      (from the chapter folder, after make)
"""
import os
import subprocess
import sys

CASES = ["arith", "bitwise", "calls", "compare", "division", "emit", "jumps",
         "limit-frames", "limit-stack", "memory", "nolocals", "stackops", "wrap"]

def main(names):
    os.makedirs("build/suite", exist_ok=True)
    failed = []
    for name in names:
        program = f"build/suite/{name}.vm"
        subprocess.run([sys.executable, "asm.py", f"suite/{name}.asm",
                        os.path.join("..", program)], cwd="macro", check=True)
        p = subprocess.run(["./micro", "build/interp.hex", program],
                           capture_output=True)
        got = (p.stdout.decode("latin-1") + f"status {p.returncode}\n"
               + p.stderr.decode("latin-1"))
        with open(f"macro/suite/{name}.expect", encoding="latin-1") as f:
            expected = f.read()
        if got != expected:
            failed.append(name)
            print(f"FAIL {name}")
            print("  expected: " + ascii(expected[:300]))
            print("  got:      " + ascii(got[:300]))
    print(f"suite: {len(names) - len(failed)} of {len(names)} passed")
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or CASES))
