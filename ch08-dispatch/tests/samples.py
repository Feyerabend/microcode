#!/usr/bin/env python3
"""
The sample programs of Growing a Machine (macro/samples, copied from
grow/ch24-metal, compiled there from its languages enkel and basal) must
print what they print on every other implementation of the machine.

    python3 tests/samples.py [micro's options]      (from the chapter folder, after make)

With '-P 5 -L 224' they run with the display on, as the emulator task.
"""
import os
import subprocess
import sys

names = sorted(f[:-4] for f in os.listdir("macro/samples") if f.endswith(".asm"))
bad = 0
for name in names:
    program = f"build/{name}.vm"
    subprocess.run([sys.executable, "asm.py", f"samples/{name}.asm",
                    os.path.join("..", program)], cwd="macro", check=True)
    p = subprocess.run(["./micro", *sys.argv[1:], "build/interp.hex", program],
                       capture_output=True, stdin=subprocess.DEVNULL)
    with open(f"macro/samples/{name}.out", "rb") as f:
        want = f.read()
    if p.returncode != 0 or p.stdout != want:
        print(f"FAIL {name}: status {p.returncode}")
        bad += 1
print(f"samples: {len(names) - bad} of {len(names)} print what they should")
sys.exit(1 if bad else 0)
