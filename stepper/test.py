#!/usr/bin/env python3
"""
The machine in WebAssembly (node run.mjs) against the native one
(chapter 10's micro): for every example of the stepper, with and without
-t, and with -s, the same standard output, standard error and status;
then grow's conformance suite through Node.js, with the display under
rounds.

    python3 test.py      (from stepper/, after make)
"""
import os
import subprocess
import sys

sys.path.insert(0, ".")
from build import DEMOS                                  # noqa: E402

NATIVE = os.path.abspath("../ch10-dandelion/micro")
bad = n = 0
for d in DEMOS:
    for extra in [[], ["-t"], ["-s"]]:
        args = extra + d["args"]
        w = subprocess.run(["node", "run.mjs", *args], capture_output=True)
        c = subprocess.run([NATIVE, *args], capture_output=True)
        n += 1
        if (w.stdout, w.stderr, w.returncode) != (c.stdout, c.stderr, c.returncode):
            print(f"FAIL {d['name']} {extra}")
            bad += 1
print(f"stepper: {n - bad} of {n} runs the same in WebAssembly and natively")
ch = "../ch10-dandelion/macro"
later = subprocess.run("grep -l -E '^\\s*[A-Za-z_]*:?\\s*(NEW|GETF|SETF|LEN|CALLI)\\b|\\.word (2[7-9]|3[01])' "
                       "suite/*.asm | xargs -n1 basename | sed 's/\\.asm$//' | paste -sd, -",
                       shell=True, cwd=ch, capture_output=True, text=True).stdout.strip()
r = subprocess.run([sys.executable, "conform.py", "--known", later, "node",
                    os.path.abspath("run.mjs"), "-R", "-H", "-P", "5", "-L", "224",
                    "../../stepper/build/interp.hex"], cwd=ch, capture_output=True, text=True)
# (relative: WebAssembly's files are under a preopened directory, ".")
print(next(l for l in r.stdout.splitlines() if " passed" in l))
sys.exit(1 if bad or r.returncode else 0)
